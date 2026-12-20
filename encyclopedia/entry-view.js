(function () {
    const byId = id => document.getElementById(id);
    const entryUrl = id => `index.html?${new URLSearchParams({entry: id})}`;
    const uuid = '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}';
    const scoreLink = new RegExp(`^\\.\\./index\\.html\\?score=${uuid}$`);
    const literatureLink = new RegExp(`^\\.\\./literature\\.html\\?document=${uuid}#literatureResults$`);
    const headingId = /^entry-heading-[1-9][0-9]*$/;
    const statusLabels = {planned: '计划中', researching: '研究中', draft: '撰写中', review: '审核中'};
    const bodyTags = new Set([
        'a', 'blockquote', 'br', 'code', 'em', 'h2', 'h3', 'h4', 'h5', 'h6',
        'hr', 'li', 'ol', 'p', 'pre', 'strong', 'table', 'tbody', 'td', 'th', 'thead', 'tr', 'ul'
    ]);

    function safeUrl(value) {
        if (typeof value !== 'string') return null;
        try {
            const url = new URL(value);
            if (['http:', 'https:'].includes(url.protocol) && !url.username && !url.password) return url.href;
        } catch {
            // Relative URLs must match a known site route or article anchor.
        }
        if (value.startsWith('#') && headingId.test(value.slice(1))) return value;
        if (scoreLink.test(value) || literatureLink.test(value)) return value;
        return null;
    }

    function labelOrLink(text, url) {
        const node = document.createElement(url ? 'a' : 'span');
        if (url) node.setAttribute('href', url);
        node.textContent = text;
        return node;
    }

    function appendBody(target, html) {
        const template = document.createElement('template');
        template.innerHTML = html;
        function appendAllowed(source, destination) {
            for (const child of source.childNodes) {
                if (child.nodeType === Node.TEXT_NODE) {
                    destination.append(document.createTextNode(child.textContent));
                    continue;
                }
                if (!bodyTags.has(child.localName)) continue;
                const node = document.createElement(child.localName);
                if (child.localName === 'a') {
                    const href = safeUrl(child.getAttribute('href'));
                    if (href) node.setAttribute('href', href);
                    if (child.title) node.title = child.title;
                }
                if (/^h[2-6]$/.test(child.localName) && headingId.test(child.id)) node.id = child.id;
                if (child.localName === 'ol' && /^\d+$/.test(child.getAttribute('start'))) node.start = child.start;
                appendAllowed(child, node);
                destination.append(node);
            }
        }
        appendAllowed(template.content, target);
    }

    function listSection(id, items, draw) {
        if (!items.length) return;
        const section = byId(id);
        const list = section.querySelector('ul, ol');
        for (const item of items) {
            const row = document.createElement('li');
            draw(row, item);
            list.append(row);
        }
        section.hidden = false;
    }

    function renderCategoryEntries(entries, id) {
        const visible = entries.filter(item => item.category_ids.includes(id));
        listSection('encyclopedia-category-entries', visible, (row, item) => {
            const published = item.status === 'published';
            row.append(labelOrLink(item.title_zh, published ? entryUrl(item.id) : null));
            if (item.title_en) {
                const name = document.createElement('span');
                name.lang = 'en';
                name.textContent = ` · ${item.title_en}`;
                row.append(name);
            }
            if (!published) row.append(` · ${statusLabels[item.status] || '内容建设中'}`);
        });
        return visible.length;
    }

    function renderCitation(row, item) {
        const names = people => (people || []).map(person => person.literal || [person.given, person.family].filter(Boolean).join(' ')).join('、');
        const authors = names(item.author);
        const editors = names(item.editor);
        const volume = [item.volume, item.issue].filter(Boolean).join(' / ');
        const dates = item.issued?.['date-parts']?.map(part => part.join('-')).join('–');
        const doiUrl = item.DOI ? `https://doi.org/${encodeURI(item.DOI)}` : null;
        if (authors) row.append(`${authors} · `);
        row.append(labelOrLink(item.title, safeUrl(item.catalog_url || item.URL || doiUrl)));
        for (const detail of [editors && `编者 ${editors}`, dates, item.publisher, item['container-title'],
            volume, item.page && `原文页码 ${item.page}`, item.locator && `引用页码 ${item.locator}`,
            item.DOI && `DOI ${item.DOI}`]) {
            if (detail) row.append(` · ${detail}`);
        }
    }

    function renderEntry(entry, categories, categoryUrl, breadcrumb, entries = []) {
        const title = entry?.title_zh || '词条暂未公开';
        byId('encyclopedia-title').textContent = title;
        byId('encyclopedia-nav-link').setAttribute('aria-current', 'location');
        document.title = `${title} | Maotong's Music Encyclopedia`;
        document.documentElement.classList.add('encyclopedia-category-view');
        breadcrumb(null, categories, title);
        const english = byId('encyclopedia-title-en');
        english.textContent = entry?.title_en || '';
        english.hidden = !entry?.title_en;
        const summary = byId('encyclopedia-intro');
        summary.textContent = entry?.summary || '';
        summary.hidden = !entry?.summary;
        if (!entry) {
            byId('encyclopedia-status-title').hidden = true;
            byId('encyclopedia-category').removeAttribute('aria-labelledby');
            byId('encyclopedia-category').hidden = false;
            return;
        }
        const original = byId('encyclopedia-entry-original');
        if (entry.title_original && entry.title_original !== entry.title_en) {
            original.textContent = entry.title_original;
            original.hidden = false;
        }
        listSection('encyclopedia-entry-aliases', entry.aliases, (row, item) => { row.textContent = item; });
        const byCategory = new Map(categories.map(category => [category.id, category]));
        const memberships = entry.category_ids.map(id => byCategory.get(id)).filter(Boolean);
        listSection('encyclopedia-entry-categories', memberships, (row, item) => {
            row.append(labelOrLink(item.name_zh, categoryUrl(item.id)));
        });
        listSection('encyclopedia-entry-toc', entry.toc, (row, item) => {
            row.dataset.level = item.level;
            row.append(labelOrLink(item.title, safeUrl(`#${item.id}`)));
        });
        appendBody(byId('encyclopedia-entry-body'), entry.body_html);
        if (entry.composer) {
            window.EncyclopediaComposerView.render(byId('encyclopedia-entry-body'), entry, entries, categoryUrl, byCategory);
        }
        function drawRelation(row, edge) {
            row.append(`${edge.label} · `, labelOrLink(edge.title_zh, entryUrl(edge.entry_id)));
            if (edge.description) row.append(` · ${edge.description}`);
            if (edge.reference_ids.length) {
                const ids = edge.reference_ids.join('、');
                row.append(' · ', labelOrLink(`参考文献 ${ids}`, '#encyclopedia-entry-references'));
            }
        }
        listSection('encyclopedia-entry-relations', entry.relations, drawRelation);
        listSection('encyclopedia-entry-reverse', entry.reverse_relations, drawRelation);
        listSection('encyclopedia-entry-references', entry.references, renderCitation);
        listSection('encyclopedia-entry-resources', entry.resources, (row, item) => {
            row.append(labelOrLink(item.title, safeUrl(item.url)));
        });
        const credits = byId('encyclopedia-entry-credits');
        credits.textContent = [
            entry.author && `作者 ${entry.author}`, entry.reviewer && `审核 ${entry.reviewer}`,
            entry.updated_at && `更新于 ${entry.updated_at.slice(0, 10)}`
        ].filter(Boolean).join(' · ');
        credits.hidden = !credits.textContent;
        byId('encyclopedia-entry').hidden = false;
    }

    async function load() {
        const response = await fetch('entries.json', {cache: 'no-cache'});
        if (!response.ok) throw new Error(`Entry request failed (${response.status})`);
        const {schema_version: version, entries} = await response.json();
        if (version !== 1 || !Array.isArray(entries)) throw new Error('Invalid entry data');
        return entries;
    }

    window.EncyclopediaEntries = {load, renderCategoryEntries, renderEntry};
})();
