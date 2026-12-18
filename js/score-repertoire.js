/* Score library × vocal repertoire (V0.2): score -> work reverse index and work-tag filtering. No DOM access. */
(function (root, factory) {
    'use strict';
    const api = factory(root);
    if (typeof module === 'object' && module.exports) module.exports = api;
    else root.ScoreRepertoire = api;
})(typeof window !== 'undefined' ? window : globalThis, function (root) {
    'use strict';

    const DATA_FILES = ['works', 'versions', 'composers', 'tags'];

    function core() {
        const Core = root.RepertoireCore || (typeof require === 'function' ? require('../repertoire/repertoire-core.js') : null);
        if (!Core) throw new Error('缺少曲目库核心模块');
        return Core;
    }

    // The four small repertoire tables, fetched in parallel. The score catalogue itself is never fetched here.
    async function loadData(base, fetchImpl) {
        const get = fetchImpl || root.fetch.bind(root);
        const tables = await Promise.all(DATA_FILES.map(async name => {
            const response = await get(base + name + '.json', {cache: 'no-cache'});
            if (!response.ok) throw new Error('无法读取曲目库 ' + name);
            return response.json();
        }));
        if (tables.some(t => !t || t.schema_version !== 1)) throw new Error('曲目库数据版本不兼容');
        const [works, versions, composers, tags] = tables;
        return {works: works.works, versions: versions.versions, composers: composers.composers, tags};
    }

    /*
     * rows: the score list the page already holds (musicData); composerIdsFor: the page's composer identity.
     * Only links whose score is present once and passes the identity check enter the index.
     */
    function build(data, rows, composerIdsFor) {
        const Core = core();
        const problems = Core.validate(data);
        if (problems.length) throw new Error('曲目库数据未通过校验：' + problems.slice(0, 3).join('；'));
        const catalog = Core.makeCatalog(rows, composerIdsFor);
        const index = Core.buildIndex(data, {catalog});
        const byScore = new Map();
        for (const work of index.works.values()) {
            for (const s of work.scoreLinks) {
                if (s.status !== 'available') continue;
                const version = s.version_id ? work.versions.find(v => v.id === s.version_id) || null : null;
                if (!byScore.has(s.public_id)) byScore.set(s.public_id, []);
                byScore.get(s.public_id).push({work, version, role: s.role, note: s.note,
                    page_start: s.page_start, page_end: s.page_end});
            }
        }
        const order = l => l.role === 'contained' ? 1 : 0;
        for (const links of byScore.values()) {
            links.sort((a, b) => order(a) - order(b) || (a.page_start ?? Infinity) - (b.page_start ?? Infinity) ||
                (a.work.sequence ?? Infinity) - (b.work.sequence ?? Infinity) || a.work.id.localeCompare(b.work.id));
        }
        // Counts are distinct scores, not works: a two-key song counts twice, a collection once.
        const tagScoreCounts = new Map();
        const linkedWorks = new Set();
        for (const links of byScore.values()) {
            const tags = new Set();
            for (const l of links) { linkedWorks.add(l.work.id); l.work.expandedTags.forEach(id => tags.add(id)); }
            tags.forEach(id => tagScoreCounts.set(id, (tagScoreCounts.get(id) || 0) + 1));
        }
        return {index, byScore, tagScoreCounts, scoreCount: byScore.size, workCount: linkedWorks.size};
    }

    function linksFor(lookup, publicId) {
        return (lookup && lookup.byScore.get(String(publicId))) || [];
    }

    // Each work is judged on its own tags: tags of different songs in one collection never add up.
    function matchingWorks(lookup, tags, mode) {
        const out = new Set();
        if (!lookup || !tags.length) return out;
        for (const work of lookup.index.works.values()) {
            const hit = id => work.expandedTags.has(id);
            if (mode === 'any' ? tags.some(hit) : tags.every(hit)) out.add(work.id);
        }
        return out;
    }

    // Returns the kept items and, per kept score, the works that matched.
    function filterScores(lookup, items, tags, mode) {
        const matches = new Map();
        if (!tags.length) return {items, matches};
        const works = matchingWorks(lookup, tags, mode);
        const kept = items.filter(item => {
            const id = item.public_id;
            const hits = linksFor(lookup, id).filter(l => works.has(l.work.id));
            if (!hits.length) return false;
            matches.set(id, hits);
            return true;
        });
        return {items: kept, matches};
    }

    function tagOptions(lookup) {
        if (!lookup) return [];
        const {index, tagScoreCounts} = lookup;
        return [...index.categories, ...index.tagGroups.values()].map(category => ({
            category,
            tags: [...index.tags.values()]
                .filter(t => (t.group_id || t.category) === category.id && tagScoreCounts.has(t.id))
                .map(t => ({id: t.id, label: t.name_zh, label_en: t.name_en, aliases: t.aliases || [],
                    count: tagScoreCounts.get(t.id), depth: index.ancestors(t.id).length}))
                .sort((a, b) => a.depth - b.depth || a.label.localeCompare(b.label, 'zh-CN')),
        })).filter(group => group.tags.length);
    }

    // Tag picker search looks at tag names, aliases and category names only, never at score text.
    function tagMatchesQuery(option, category, query) {
        const Core = core();
        const q = Core.normalize(query);
        if (!q) return true;
        return [option.label, option.label_en, ...option.aliases, category.name_zh, category.name_en]
            .some(name => Core.normalize(name).includes(q));
    }

    function tagLabel(lookup, id) {
        const tag = lookup && lookup.index.tags.get(id);
        return tag ? tag.name_zh : '';
    }

    function parseTagState(search) {
        const params = new URLSearchParams(search || '');
        const tags = [...new Set(params.getAll('tags').flatMap(v => v.split(',')).map(v => v.trim()).filter(Boolean))];
        return {tags, tagMode: params.get('tag_mode') === 'any' ? 'any' : 'all'};
    }

    function writeTagState(url, tags, mode) {
        if (tags.length) url.searchParams.set('tags', tags.join(','));
        else url.searchParams.delete('tags');
        if (tags.length && mode === 'any') url.searchParams.set('tag_mode', 'any');
        else url.searchParams.delete('tag_mode');
        return url;
    }

    return {DATA_FILES, loadData, build, linksFor, matchingWorks, filterScores, tagOptions, tagMatchesQuery,
        tagLabel, parseTagState, writeTagState};
});
