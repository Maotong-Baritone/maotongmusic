(function () {
    'use strict';

    const labels = {
        extant: '存世', partial: '部分失传', lost: '失传', uncertain: '归属存疑',
        misattributed: '历史误署', excluded: '排除', manuscript: '手稿线索',
        arrangement: '改编保存', example: '谱例',
    };
    const dates = {composition_year: '创作', imprint_year: '题年', publication_year: '出版', premiere_year: '首演'};
    const dateText = item => Object.entries(dates).filter(([key]) => item[key])
        .map(([key, label]) => label + ' ' + item[key]).join(' · ');
    const normalize = text => text.normalize('NFD').replace(/[\p{M}\p{P}\s]/gu, '').toLowerCase();
    const anchor = key => '#composer-' + key;
    const entryUrl = entry => 'index.html?' + new URLSearchParams({entry: entry.id});

    function append(parent, tag, text, url) {
        const node = document.createElement(tag);
        if (text) node.textContent = text;
        if (url) node.href = url;
        parent.append(node);
        return node;
    }

    function mapNodes(entries, scopedIndex) {
        const nodes = [];
        for (const entry of entries) {
            if (!entry.composer) continue;
            const prefix = 'article:' + entry.id + ':';
            function add(parent, key, zh, en, fragment = '', label = '阅读词条 ↗') {
                const id = prefix + key;
                nodes.push({id, parent_id: parent, name_zh: zh || en, name_en: zh ? en : '',
                    sort_order: 10000 + nodes.length, browse_label: label, browse_url: entryUrl(entry) + fragment});
                return id;
            }
            for (const category of entry.category_ids) {
                const index = category === 'composer-index';
                const parent = index && scopedIndex ? 'catalog-composer:' + entry.composer.key : category;
                const article = add(parent, 'in:' + category, entry.title_zh, entry.title_en);
                if (!index) continue;
                for (const book of entry.composer.collections) {
                    const group = add(article, book.id, book.title_zh, book.title_original, anchor(book.id));
                    for (const section of book.sections) {
                        const [zh, en = ''] = section.label.split(' · ', 2);
                        const genre = add(group, section.id, zh, en,
                            anchor(section.id), '查看关联 ↗');
                        for (const work of section.works) {
                            add(genre, work.id, work.title_zh, work.title_original, anchor(work.id),
                                [work.number, labels[work.status]].filter(Boolean).join(' · ') + ' ↗');
                        }
                    }
                }
            }
        }
        return nodes;
    }

    function render(body, entry, entries, categoryUrl, categories) {
        const profile = entry.composer;
        const blocks = new Map();
        for (const p of body.querySelectorAll('p')) blocks.set(p.textContent.trim(), p);
        function block(name) {
            const panel = document.createElement('div');
            panel.className = 'composer-' + name;
            const slot = blocks.get('{{' + name + '}}');
            if (slot) slot.replaceWith(panel);
            else body.append(panel);
            return panel;
        }
        for (const name of ['facts', 'timeline']) {
            const list = append(block(name), 'dl');
            for (const [term, text] of profile[name]) {
                append(list, 'dt', term);
                append(list, 'dd', text);
            }
            if (name === 'facts' && profile.repertoire_id) {
                append(list, 'dt', '站内索引');
                const dd = append(list, 'dd');
                append(dd, 'a', '声乐曲目库', '../repertoire/index.html?composer=' + profile.repertoire_id);
                dd.append('　');
                append(dd, 'a', '乐谱馆藏', 'index.html?category=works-by-composer&composer=' + profile.key);
            }
        }
        append(block('tags'), 'p', entry.tags.join('　·　'));
        const people = append(block('people'), 'ul');
        const published = entries.filter(item => item.status === 'published' && item.composer);
        const titles = new Map();
        for (const person of profile.people) {
            const other = published.find(item => item.composer.key === person.key);
            const url = other ? entryUrl(other) : person.catalog ?
                'index.html?' + new URLSearchParams({category: 'works-by-composer', composer: person.key}) : null;
            const li = append(people, 'li');
            li.id = 'composer-' + person.key;
            titles.set(person.key, person.name_zh);
            append(li, url ? 'a' : 'strong', person.name_zh + ' · ' + person.name_original, url);
            li.append('　' + person.relationship + (url && !other ? '（链接至馆藏）' : ''));
        }
        for (const other of published) {
            if (!other.composer.people.some(p => p.key === profile.key) || titles.has(other.composer.key)) continue;
            append(append(people, 'li'), 'a', '提及此人的词条 · ' + other.title_zh, entryUrl(other));
        }

        const panel = block('catalogue');
        const input = append(panel, 'input');
        input.type = 'search';
        input.placeholder = '检索曲名、译名、异名或藏号';
        input.setAttribute('aria-label', input.placeholder);
        const result = append(panel, 'small');
        result.setAttribute('role', 'status');
        const rows = [];
        const groups = [];
        for (const book of profile.collections) {
            for (const section of book.sections) {
                for (const work of section.works) {
                    titles.set(work.id, [work.title_original, work.number].filter(Boolean).join(' · '));
                }
            }
        }
        function crossLinks(parent, ids) {
            for (const id of ids || []) append(parent, 'a', '参见 ' + titles.get(id), anchor(id));
        }
        for (const book of profile.collections) {
            const details = append(panel, 'details');
            details.id = 'composer-' + book.id;
            details.open = groups.length === 0;
            const summary = append(details, 'summary', book.title_zh + ' · ' + book.title_original);
            if (dateText(book)) append(summary, 'small', dateText(book));
            append(details, 'p', book.note);
            if (/^rep-\d+$/.test(book.repertoire_id)) {
                append(details, 'a', '曲目库查看整册 ↗', '../repertoire/index.html?work=' + book.repertoire_id);
            }
            const sections = [];
            groups.push({details, sections});
            for (const section of book.sections) {
                const group = append(details, 'section');
                group.id = 'composer-' + section.id;
                sections.push(group);
                append(group, 'h4', section.label);
                crossLinks(group, section.links);
                const common = (section.works[0]?.category_ids || []).filter(id =>
                    section.works.every(work => work.category_ids?.includes(id)));
                for (const id of common) {
                    if (categories.has(id)) append(group, 'a', categories.get(id).name_zh, categoryUrl(id));
                }
                for (const work of section.works) {
                    const row = append(group, 'div');
                    row.id = 'composer-' + work.id;
                    const title = [work.number, work.title_original, work.title_zh].filter(Boolean).join(' · ');
                    append(row, 'strong', title);
                    const info = [work.translation_status === 'provisional' && '暂译', labels[work.status], dateText(work)];
                    append(row, 'small', info.filter(Boolean).join(' · '));
                    if (work.note) append(row, 'div', work.note);
                    crossLinks(row, work.related_ids);
                    const repertoireId = work.repertoire_id || work.id;
                    if (/^rep-\d+$/.test(repertoireId)) {
                        append(row, 'a', '声乐曲目库 ↗', '../repertoire/index.html?work=' + repertoireId);
                    }
                    for (const id of work.category_ids || []) {
                        if (!common.includes(id) && categories.has(id)) append(row, 'a', categories.get(id).name_zh, categoryUrl(id));
                    }
                    for (const id of work.score_ids || []) {
                        const url = '../index.html?score=' + id;
                        const resource = entry.resources.find(item => item.type === 'score' && item.url === url);
                        if (resource) {
                            const version = work.score_ids.length > 1 && resource.title?.match(/（([^（）]+)）$/)?.[1];
                            const label = resource.title?.startsWith(book.title_original + ' / ')
                                ? '《' + book.title_zh + '》整集'
                                : version || '查看乐谱';
                            append(row, 'a', label + ' ↗', url);
                        }
                    }
                    const terms = [title, work.note, labels[work.status], section.label, book.title_zh,
                        book.title_original, ...(work.aliases || []), ...(work.tags || [])];
                    rows.push({row, key: normalize(terms.join(' '))});
                }
            }
        }
        function filter() {
            const q = normalize(input.value);
            let count = 0;
            for (const {row, key} of rows) {
                row.hidden = !key.includes(q);
                if (!row.hidden) count++;
            }
            for (const {details, sections} of groups) {
                for (const section of sections) section.hidden = !!q && !section.querySelector('div[id]:not([hidden])');
                details.hidden = !!q && sections.every(s => s.hidden);
                details.open = q ? !details.hidden : details === groups[0].details;
            }
            result.textContent = q ? '匹配 ' + count + ' 条目录记录' : '';
        }
        input.addEventListener('input', filter);
        function reveal() {
            const target = document.getElementById(location.hash.slice(1));
            if (!target || !panel.contains(target)) return;
            if (input.value) {
                input.value = '';
                filter();
            }
            target.closest('details').open = true;
            target.scrollIntoView({block: 'center'});
        }
        window.addEventListener('hashchange', reveal);
        requestAnimationFrame(reveal);
    }

    window.EncyclopediaComposerView = {mapNodes, render};
})();
