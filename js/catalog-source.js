/* Public data only: credentials and publishing remain in the local admin tool. */
(function (root) {
    'use strict';
    const PARTS = ['scores', 'logs', 'literature', 'lyrics'];
    const HASH = /^[a-f0-9]{64}$/;

    // A connection that never answers must not leave the page waiting for ever: give up and ask once more.
    async function request(address, options) {
        for (let attempt = 0; ; attempt++) {
            const controller = new AbortController();
            const timer = setTimeout(() => controller.abort(), 15000);
            try {
                const response = await fetch(address, Object.assign({signal: controller.signal}, options));
                if (response.ok || response.status < 500 || attempt) return response;
            } catch (error) {
                if (attempt) throw new Error('暂时连不上乐谱目录，可能是网络不稳定');
            } finally {
                clearTimeout(timer);
            }
        }
    }

    async function readVerified(address, expected) {
        const url = new URL(address);
        for (let attempt=0;attempt<2;attempt++) {
            const response = await request(url.href, {cache:attempt?'no-store':'force-cache'});
            if (!response.ok) throw new Error('暂时无法读取云端资料，请稍后刷新重试');
            const bytes = await response.arrayBuffer();
            const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), b => b.toString(16).padStart(2,'0')).join('');
            if (hash === expected) return JSON.parse(new TextDecoder().decode(bytes));
            url.searchParams.set('verify',Date.now().toString());
        }
        throw new Error('云端资料完整性校验失败');
    }

    function publicId(value) {
        const hex = Array.from(atob(value.replace(/-/g,'+').replace(/_/g,'/')), c => c.charCodeAt(0).toString(16).padStart(2,'0')).join('');
        if (hex.length !== 32) throw new Error('云端目录内容无效');
        return hex.replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, '$1-$2-$3-$4-$5');
    }

    // The list arrives first. Searchable notes and each score's own details are separate, smaller reads.
    async function loadLite(pointer, address, parts) {
        const lite = pointer.lite;
        if (lite.version !== 1 || !Array.isArray(lite.scores)) throw new Error('精简目录版本不兼容');
        const read = hash => {
            if (!HASH.test(hash)) throw new Error('精简目录版本无效');
            return readVerified(address(`website/lite/${hash}.json`), hash);
        };
        const data = {schema_version: 1};
        const places = new WeakMap();
        const reads = parts.filter(name => name !== 'scores').map(async name => { data[name] = await read(lite[name]); });
        let pieces = [];
        if (parts.includes('scores')) {
            pieces = await Promise.all(lite.scores.map(piece => read(piece.h)));
            data.scores = pieces.flatMap((piece, index) => {
                if (!Array.isArray(piece.rows) || piece.rows.length !== lite.scores[index].n) throw new Error('云端目录内容无效');
                return piece.rows.map((row, position) => {
                    row.public_id = publicId(row.p);
                    delete row.p;
                    row.filename = row.filename || `${row.public_id}.pdf`;
                    places.set(row, {piece, position});
                    return row;
                });
            });
            if (data.scores.length !== pointer.score_count) throw new Error('云端目录内容无效');
        }
        await Promise.all(reads);
        if (data.literature && (!Array.isArray(data.literature.documents) || data.literature.documents.length !== pointer.document_count)) {
            throw new Error('云端目录内容无效');
        }
        const detailFiles = new Map();
        // Adds the full description and title notes to a list row. A failed read can be tried again.
        data.loadDetail = async row => {
            const place = places.get(row);
            if (!place) return row;
            const size = 100, hash = place.piece.details[Math.floor(place.position / size)];
            if (!detailFiles.has(hash)) detailFiles.set(hash, read(hash).catch(error => { detailFiles.delete(hash); throw error; }));
            Object.assign(row, (await detailFiles.get(hash))[place.position % size]);
            places.delete(row);
            return row;
        };
        data.needsDetail = row => places.has(row);
        data.loadSearchText = async () => {
            const texts = await Promise.all(pieces.map(piece => read(piece.text)));
            let start = 0;
            texts.forEach(list => { list.forEach((text, i) => { data.scores[start + i].search_text = text; }); start += list.length; });
        };
        data.loadLyrics = () => read(lite.lyrics);
        return data;
    }

    async function load(config, {parts = PARTS} = {}) {
        const source = config && config.catalogSource;
        if (!source || !source.manifestUrl) return null;
        const manifestUrl = new URL(source.manifestUrl, document.baseURI);
        if (manifestUrl.protocol !== 'https:') throw new Error('云端目录必须使用 HTTPS');
        manifestUrl.searchParams.set('v', Date.now().toString());
        const response = await request(manifestUrl.href, {cache:'no-store'});
        if (!response.ok) throw new Error('暂时无法读取云端目录，请稍后刷新重试');
        const pointer = await response.json();
        if (pointer.schema_version !== 1 || !HASH.test(pointer.revision) ||
            pointer.key !== `website/releases/${pointer.revision}.json`) throw new Error('云端目录版本无效');
        const address = key => {
            const url = new URL(key, manifestUrl.origin + manifestUrl.pathname.replace(/website\/current\.json$/, ''));
            if (url.origin !== manifestUrl.origin) throw new Error('云端目录地址无效');
            return url.href;
        };
        const commentScoreIds = Array.isArray(pointer.comment_score_ids) ? pointer.comment_score_ids : [];
        if (pointer.lite) {
            try {
                return Object.assign(await loadLite(pointer, address, parts), {commentScoreIds});
            } catch (error) {
                console.warn('精简目录暂时无法读取，改读完整目录。', error);
            }
        }
        const data = await readVerified(address(pointer.key), pointer.revision);
        if (data.schema_version !== 1 || !Array.isArray(data.scores) || !Array.isArray(data.logs) ||
            !data.literature || !Array.isArray(data.literature.documents) || !data.lyrics ||
            data.scores.length !== pointer.score_count || data.literature.documents.length !== pointer.document_count) {
            throw new Error('云端目录内容无效');
        }
        return Object.assign(data, {commentScoreIds});
    }

    // The copy beside the page, used only without a published catalogue. A large one is an index of smaller files.
    async function loadLocal(base = '') {
        const read = async name => {
            const response = await fetch(base + name, {cache: 'no-cache'});
            if (!response.ok) throw new Error('无法读取乐谱目录');
            return response.json();
        };
        const catalog = await read('data.json');
        if (Array.isArray(catalog)) return catalog;
        if (!catalog || catalog.schema_version !== 1 || !Array.isArray(catalog.parts) ||
            !catalog.parts.every(name => /^data\/scores-\d{3,}\.json$/.test(name))) throw new Error('乐谱目录格式无效');
        const parts = await Promise.all(catalog.parts.map(read));
        if (!parts.every(Array.isArray)) throw new Error('乐谱目录格式无效');
        const rows = parts.flat();
        if (rows.length !== catalog.score_count) throw new Error('乐谱目录不完整');
        return rows;
    }
    root.WebsiteCatalog = {load, loadLocal};
})(window);
