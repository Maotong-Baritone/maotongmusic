(function (root) {
    'use strict';

    const kinds = {opera: '歌剧', 'song-cycle': '声乐套曲', song: '歌曲'};
    const normalize = root.ComposerIndex.normalizeName;

    function scoreGroups(work) {
        const names = {complete: work.kind === 'song-cycle' ? '整套谱' : '全剧谱', standalone: '单曲谱', excerpt: '选段'};
        return Object.entries(names).map(([role, name]) => ({
            role, name, matches: work.links.filter(item => item.role === role),
        })).filter(group => group.matches.length);
    }

    function buildIndex(works, scores) {
        const composers = root.ComposerIndex.build(scores);
        const byScore = new Map();
        for (const row of scores) {
            // An ambiguous, withdrawn or reattributed score must not acquire a link.
            byScore.set(row.public_id, byScore.has(row.public_id) ? null : row);
        }
        const byId = new Map();
        for (const work of works) {
            const person = composers.directory.get(work.composer_id);
            const composer = person?.name || work.composer_id.replaceAll('-', ' ');
            const label = work.title_zh + ' · ' + (composer.split('/')[1] || composer);
            const identity = [kinds[work.kind], work.catalog_number,
                work.premiere_year && work.premiere_year + ' 年首演'].filter(Boolean).join(' · ');
            const keys = [work.title_zh, work.title_original, ...work.aliases, work.catalog_number,
                work.composer_id, ...(person?.aliases || [])].filter(Boolean).map(normalize);
            const links = work.scores.flatMap(({public_id, role}) => {
                const row = byScore.get(public_id);
                return row?.title && composers.idsFor(row.composer).includes(work.composer_id) ? [{row, role}] : [];
            });
            byId.set(work.id, {...work, person, label, identity, keys, links, children: []});
        }
        for (const work of byId.values()) {
            if (work.parent_id) byId.get(work.parent_id).children.push(work);
        }
        for (const work of byId.values()) work.children.sort((a, b) => a.sequence - b.sequence);
        return byId;
    }

    function element(tag, text, className) {
        const el = document.createElement(tag);
        if (text) el.textContent = text;
        if (className) el.className = className;
        return el;
    }

    function link(text, url) {
        const a = element('a', text);
        a.href = url;
        return a;
    }

    function card(list, url, title, ...lines) {
        const item = element('li');
        const a = link('', url);
        a.className = 'encyclopedia-directory-card';
        a.append(element('strong', title));
        for (const line of lines.filter(Boolean)) a.append(element('span', line));
        item.append(a);
        list.append(item);
    }

    function detail(panel, work, byId, workUrl) {
        const info = element('p');
        info.append(work.title_original + ' · ' + work.identity);
        if (work.person) {
            const query = new URLSearchParams({category: 'works-by-composer', composer: work.composer_id});
            info.append(' · ', link(work.person.name, 'index.html?' + query));
        }
        panel.append(info);
        const parent = byId.get(work.parent_id);
        if (parent) {
            const context = element('p', '所属套曲 · ', 'work-context');
            context.append(link('《' + parent.title_zh + '》第 ' + work.sequence + ' 曲 · 整套谱', workUrl(parent.id)));
            panel.append(context);
        }
        for (const song of work.children) {
            const context = element('p', '已索引曲目 · ', 'work-context');
            context.append(link('第 ' + song.sequence + ' 曲《' + song.title_zh + '》 · ' + song.title_original, workUrl(song.id)));
            panel.append(context);
        }
        for (const {role, name, matches} of scoreGroups(work)) {
            const list = element('ul', '', 'encyclopedia-directory-list encyclopedia-catalog-list');
            list.dataset.scoreRole = role;
            panel.append(element('h3', name + ' · ' + matches.length + ' 份'), list);
            for (const {row} of matches) {
                const metadata = [row.category, row.voice_types, row.bilingual_title?.version_label, row.tonality]
                    .filter(value => value && !row.title.includes(value));
                card(list, '../index.html?' + new URLSearchParams({score: row.public_id}), row.title,
                    [...new Set(metadata)].join(' · '));
            }
        }
        const sources = element('ul');
        for (const {citation, url} of work.sources) {
            const source = new URL(url);
            if (source.protocol !== 'https:' || source.username || source.password) continue;
            const item = element('li');
            item.append(link(citation, source.href));
            sources.append(item);
        }
        panel.append(element('h3', '作品识别依据'), sources);
        panel.hidden = false;
    }

    async function mount(panel, {route, map, catalogUrl, updateFilter}) {
        const part = name => panel.querySelector('[data-work-' + name + ']');
        const status = part('status');
        const heading = panel.querySelector('h2');
        const selected = route.get('work');
        const category = route.get('category');
        const nodeId = id => 'catalog-work:' + id;
        function workUrl(id) {
            const params = new URLSearchParams({category});
            if (id) params.set('work', id);
            if (route.get('q')) params.set('q', route.get('q'));
            return catalogUrl(params, Boolean(map));
        }
        function showMap(rows) {
            if (!map || panel.hidden) return;
            const visible = new Set(rows.map(work => work.id));
            const nodes = rows.map((work, index) => ({
                id: nodeId(work.id),
                parent_id: visible.has(work.parent_id) ? nodeId(work.parent_id) : category,
                sort_order: index,
                name_zh: work.label,
                name_en: work.title_original,
                browse_label: work.sequence ? '第 ' + work.sequence + ' 曲 · 单曲谱 ↗' : work.identity + ' ↗',
                browse_url: work.id === selected ? '#' + panel.id : workUrl(work.id) + '#' + panel.id,
            }));
            map.setBrowseChildren(category, nodes, selected && nodeId(selected), {fitResults: true});
        }

        panel.hidden = false;
        if (selected !== null) {
            part('back').href = workUrl();
            part('back').textContent = '返回音乐作品总索引';
            part('note').hidden = true;
        } else {
            heading.hidden = !map;
        }
        try {
            const [response, scores] = await Promise.all([
                fetch('works.json', {cache: 'no-cache'}),
                root.EncyclopediaComposerWorks.loadScores().catch(() => null),
            ]);
            if (!response.ok) throw Error('无法加载作品索引');
            const data = await response.json();
            if (data.schema_version !== 1 || !Array.isArray(data.works)) throw Error('作品索引格式无效');
            if (panel.hidden) return;
            const byId = buildIndex(data.works, scores || []);
            const works = [...byId.values()];
            const unavailable = scores ? '' : '乐谱目录暂时无法加载，已隐藏谱件链接。';
            if (selected !== null) {
                const work = byId.get(selected);
                if (!work) {
                    status.textContent = '未找到这个作品 ID。';
                    return;
                }
                heading.textContent = work.label;
                document.title = work.label + ' | 音乐作品总索引';
                status.textContent = unavailable || (work.links.length ? '' : '暂无可访问的关联乐谱。');
                status.hidden = !status.textContent;
                detail(part('detail'), work, byId, workUrl);
                showMap(works);
                if (location.hash === '#' + panel.id) panel.scrollIntoView({block: 'start'});
                return;
            }
            const input = panel.querySelector('input');
            const list = part('list');
            part('controls').hidden = false;
            input.value = route.get('q') || '';
            function render() {
                const query = normalize(input.value);
                const matches = works.filter(work => !query || work.keys.some(key => key.includes(query)));
                list.replaceChildren();
                for (const work of matches) {
                    const parent = byId.get(work.parent_id);
                    const position = parent ? '《' + parent.title_zh + '》第 ' + work.sequence + ' 曲' : '';
                    const counts = scoreGroups(work).map(({name, matches}) => name + ' ' + matches.length + ' 份').join(' · ');
                    card(list, workUrl(work.id), work.label, work.title_original, work.identity,
                        [position, counts].filter(Boolean).join(' · '));
                }
                list.hidden = !matches.length;
                status.textContent = (matches.length ? '共 ' + matches.length + ' 部作品' : '未找到符合条件的作品。')
                    + (unavailable ? '　' + unavailable : '');
                showMap(matches);
            }
            input.addEventListener('input', () => { updateFilter(input.value.trim()); render(); });
            render();
        } catch (error) {
            status.hidden = false;
            status.textContent = '暂时无法加载作品索引，请刷新页面重试。';
            console.error(error);
        }
    }

    root.EncyclopediaWorkIndex = {mount, buildIndex};
})(window);
