(function (root) {
    'use strict';

    const pageSize = 12;
    const collator = new Intl.Collator('zh-CN', {numeric: true, sensitivity: 'base'});

    async function loadScores() {
        const config = await fetch('../site-config.json', {cache: 'no-store'});
        if (!config.ok) throw new Error('无法读取网站配置');
        const published = await root.WebsiteCatalog.load(await config.json(), {parts: ['scores']});
        if (published) return published.scores;

        const local = await fetch('../data.json', {cache: 'no-cache'});
        if (!local.ok) throw new Error('无法读取乐谱目录');
        const scores = await local.json();
        if (!Array.isArray(scores)) throw new Error('乐谱目录格式无效');
        return scores;
    }

    function buildIndex(scores) {
        const records = scores.filter(row => row.public_id && row.title);
        const index = root.ComposerIndex.build(records);
        const byComposer = new Map();
        const nameKey = root.ComposerIndex.normalizeName;

        for (const row of records) {
            for (const id of new Set(index.idsFor(row.composer))) {
                if (!byComposer.has(id)) byComposer.set(id, []);
                byComposer.get(id).push(row);
            }
        }
        const composers = [...index.directory.values()]
            .sort((a, b) => collator.compare(a.name, b.name) || a.id.localeCompare(b.id))
            .map(person => ({person, keys: [person.id, ...person.aliases].map(nameKey)}));
        return {composers, byComposer, exactComposer: index.exactComposer};
    }

    function scoreResults(scores) {
        return scores.map(row => {
            const title = row.bilingual_title || {};
            const fields = [row.title, row.work, title.original_title, title.title_zh,
                title.catalog_number, title.source_title, ...(title.aliases_original || []), ...(title.aliases_zh || [])];
            return {row, keys: fields.filter(Boolean).map(root.ComposerIndex.normalizeName)};
        }).sort((a, b) => collator.compare(a.row.title, b.row.title) || a.row.public_id.localeCompare(b.row.public_id));
    }

    function libraryUrl(parameter, id, hash = '') {
        return `../index.html?${new URLSearchParams({[parameter]: id})}${hash}`;
    }

    function appendResult(list, title, href, detail) {
        const item = document.createElement('li');
        const link = document.createElement('a');
        link.className = 'encyclopedia-directory-card';
        link.href = href;
        link.textContent = title;
        if (detail) {
            const metadata = document.createElement('span');
            metadata.textContent = detail;
            link.append(metadata);
        }
        item.append(link);
        list.append(item);
        return item;
    }

    async function mount(panel, {
        isIndex, composerId, composerUrl, directoryUrl, directoryTitle,
        initialFilter, initialPage, updateView, updateMap, entries = [],
    }) {
        const part = name => panel.querySelector(`[data-catalog-${name}]`);
        const status = part('status');
        const back = part('back');
        const input = part('filter');
        const list = part('list');
        const pages = part('pages');
        const previous = part('previous');
        const next = part('next');
        const pageSelect = part('page-select');
        panel.hidden = false;
        if (composerId !== null) {
            back.href = directoryUrl;
            back.textContent = `返回${directoryTitle}`;
        } else if (isIndex) {
            part('title').textContent = directoryTitle;
            part('title').hidden = document.documentElement.classList.contains('encyclopedia-category-view');
            part('note').hidden = true;
            back.href = 'index.html?category=composers';
            back.textContent = '返回作曲家';
            panel.append(back.parentElement);
        }

        try {
            const [scores, articles] = await Promise.all([loadScores(), entries]);
            const {composers, byComposer, exactComposer} = buildIndex(scores);
            const profiles = new Map(articles.filter(item => item.status === 'published' && item.composer)
                .map(item => [item.composer.key, item]));
            for (const {person, keys} of composers) {
                const article = profiles.get(person.id);
                if (article) keys.push(...[article.title_zh, article.title_en, article.title_original,
                    ...article.aliases].filter(Boolean).map(root.ComposerIndex.normalizeName));
            }
            const selected = composerId ? exactComposer(composerId) : null;
            if (composerId !== null && !selected) {
                status.textContent = '当前馆藏中没有这个作曲家的索引。';
                return;
            }
            const isScoreView = Boolean(selected);
            const rows = isScoreView ? scoreResults(byComposer.get(selected.id)) : composers;
            if (isScoreView) {
                part('title').textContent = selected.name;
                part('filter-label').textContent = '搜索作品或乐谱';
                const library = part('library');
                library.href = libraryUrl('composer', selected.id, '#mainContentArea');
                library.hidden = false;
            } else {
                input.placeholder = '中文名、原文名或别名';
                list.classList.add('encyclopedia-composer-list');
            }
            part('controls').hidden = false;

            input.value = initialFilter;
            let page = Number.isSafeInteger(initialPage) && initialPage > 0 ? initialPage - 1 : 0;
            let matches;
            function filterRows() {
                const filter = input.value.trim();
                const query = root.ComposerIndex.normalizeName(filter);
                const exact = !isScoreView && query ? exactComposer(filter) : null;
                matches = query ? rows.filter(({person, keys}) =>
                    exact ? person.id === exact.id : keys.some(key => key.includes(query))) : rows;
                part('page-picker').hidden = isScoreView || matches.length <= pageSize;
                if (!isScoreView) {
                    pageSelect.replaceChildren();
                    for (let start = 0; start < matches.length; start += pageSize) {
                        const number = start / pageSize + 1;
                        const label = `第 ${number} 页 · ${matches[start].person.name}`;
                        pageSelect.add(new Option(label, String(number)));
                    }
                }
                render();
            }

            function render() {
                page = Math.min(page, Math.max(0, Math.ceil(matches.length / pageSize) - 1));
                const start = page * pageSize;
                const visible = matches.slice(start, start + pageSize);
                pageSelect.value = String(page + 1);
                updateView(input.value.trim(), page + 1, selected?.id);
                list.replaceChildren();
                for (const {row, person} of visible) {
                    if (isScoreView) {
                        const detail = [row.work !== row.title ? row.work : null,
                            row.bilingual_title?.version_label, row.tonality].filter(Boolean).join(' · ');
                        appendResult(list, row.title, libraryUrl('score', row.public_id), detail);
                    } else {
                        const li = appendResult(list, person.name, composerUrl(person.id), `${byComposer.get(person.id).length} 份乐谱`);
                        const article = profiles.get(person.id);
                        if (article) {
                            const link = document.createElement('a');
                            link.href = 'index.html?' + new URLSearchParams({entry: article.id});
                            link.textContent = '阅读词条 · ' + article.title_zh;
                            li.append(link);
                        }
                    }
                }
                status.textContent = matches.length ?
                    `${matches.length} ${isScoreView ? '份乐谱' : '个馆藏署名'}，显示 ${start + 1}–${start + visible.length}` :
                    (isScoreView ? '未找到符合条件的乐谱。' : '未找到符合条件的作曲家。');
                pages.hidden = matches.length <= pageSize;
                previous.disabled = page === 0;
                next.disabled = start + pageSize >= matches.length;
                updateMap?.(isScoreView ? [selected] : visible.map(({person}) => person), selected?.id);
            }

            input.addEventListener('input', () => { page = 0; filterRows(); });
            pageSelect.addEventListener('change', () => {
                page = Number(pageSelect.value) - 1;
                render();
            });
            function turnPage(direction, event) {
                page += direction;
                render();
                if (previous.disabled) next.focus();
                if (next.disabled) previous.focus();
                if (event.detail) status.scrollIntoView({block: 'start'});
            }
            previous.addEventListener('click', event => turnPage(-1, event));
            next.addEventListener('click', event => turnPage(1, event));
            filterRows();
        } catch (error) {
            status.textContent = '暂时无法加载馆藏索引，请刷新页面重试。';
            console.error(error);
        }
    }

    root.EncyclopediaComposerWorks = {mount, loadScores};
})(window);
