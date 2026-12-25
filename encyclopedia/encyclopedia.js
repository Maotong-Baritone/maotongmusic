(function () {
    const root = document.documentElement;
    const themeButton = document.getElementById('encyclopedia-theme');
    const route = new URLSearchParams(window.location.search);
    const categoryId = route.get('category');
    const entryId = route.get('entry');
    const view = route.get('view');
    const composerIndexId = 'composer-index';
    const composerWorksId = 'works-by-composer';
    const workIndexId = 'work-index';
    const workPanel = document.getElementById('encyclopedia-work-index');
    const catalogPanel = document.getElementById('encyclopedia-composer-works');
    const catalogJump = document.getElementById('encyclopedia-catalog-jump');
    const grid = document.getElementById('encyclopedia-categories');
    const categoryPanel = document.getElementById('encyclopedia-category');
    const iconSprite = 'icons.svg?v=0.6';

    function applyTheme(theme) {
        const isDark = theme === 'dark';
        const label = isDark ? '切换浅色模式' : '切换深色模式';
        root.dataset.theme = theme;
        themeButton.textContent = isDark ? '☀️' : '🌙';
        themeButton.setAttribute('aria-label', label);
        themeButton.title = label;
    }

    const preferredTheme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    let savedTheme;
    try {
        savedTheme = localStorage.getItem('theme');
    } catch {
        // The system theme remains available when storage is blocked.
    }
    applyTheme(savedTheme === 'light' || savedTheme === 'dark' ? savedTheme : preferredTheme);
    themeButton.addEventListener('click', () => {
        const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
        applyTheme(next);
        try {
            localStorage.setItem('theme', next);
        } catch {
            // The theme can still be changed for this page.
        }
    });

    function categoryUrl(id, via) {
        const params = new URLSearchParams({category: id});
        if (via) params.set('via', via);
        return `index.html?${params}`;
    }

    function browseUrl(node) {
        return node.target_id ? categoryUrl(node.target_id, node.id) : categoryUrl(node.id);
    }

    function resolveBrowseNodes(rows) {
        const byId = new Map(rows.map(row => [row.id, row]));
        if (byId.size !== rows.length) throw new Error('Duplicate category ID');
        return rows.flatMap(row => {
            if (!Object.prototype.hasOwnProperty.call(row, 'target_id')) return [row];
            const target = byId.get(row.target_id);
            const parent = byId.get(row.parent_id);
            if (!target || !parent || Object.prototype.hasOwnProperty.call(target, 'target_id') || Object.prototype.hasOwnProperty.call(parent, 'target_id')) return [];
            const {name_zh, name_en, description, icon, date_label} = target;
            return [{name_zh, name_en, description, icon, date_label, ...row}];
        });
    }

    function mapUrl(id) {
        const params = new URLSearchParams({view: 'map'});
        if (id) params.set('category', id);
        return `index.html?${params}`;
    }

    function isCatalog(id) {
        return id === composerIndexId || id === composerWorksId || id === workIndexId;
    }

    function catalogUrl(params, useMap) {
        const query = new URLSearchParams(params);
        if (useMap) query.set('view', 'map');
        else query.delete('view');
        return `index.html?${query}`;
    }

    function showCatalogPanel(category, map, entries) {
        const useMap = Boolean(map);
        const modes = document.getElementById('encyclopedia-browse-modes');
        const alternateMode = useMap ? modes.querySelector('[data-directory-mode]') :
            document.querySelector('#encyclopedia-map-location a');
        alternateMode.href = catalogUrl(route, !useMap);
        if (category.id === workIndexId) {
            if (map) {
                const jump = catalogJump.querySelector('a');
                jump.href = '#' + workPanel.id;
                jump.textContent = '跳到音乐作品索引';
            }
            window.EncyclopediaWorkIndex.mount(workPanel, {
                route, map, catalogUrl,
                updateFilter(value) {
                    if (value) route.set('q', value);
                    else route.delete('q');
                    alternateMode.href = catalogUrl(route, !useMap);
                    const url = catalogUrl(route, useMap);
                    if (map) modes.querySelector('[data-map-mode]').href = url;
                    window.history.replaceState(window.history.state, '', url);
                },
            });
            return;
        }
        const isIndex = category.id === composerIndexId;
        const composer = route.get('composer');
        const fromIndex = isIndex || (composer !== null && route.get('via') === composerIndexId);
        const directory = new URLSearchParams({category: fromIndex ? composerIndexId : composerWorksId});
        if (route.get('index_q')) directory.set('q', route.get('index_q'));
        if (route.get('index_page')) directory.set('page', route.get('index_page'));

        // A score search has its own pagination, independent of the originating name search.
        function composerUrl(id) {
            const params = new URLSearchParams({category: composerWorksId, composer: id});
            if (isIndex) params.set('via', composerIndexId);
            if (route.has('q')) params.set('index_q', route.get('q'));
            if (route.has('page')) params.set('index_page', route.get('page'));
            return catalogUrl(params, useMap);
        }

        window.EncyclopediaComposerWorks.mount(catalogPanel, {
            entries,
            isIndex,
            composerId: composer,
            composerUrl,
            directoryUrl: catalogUrl(directory, useMap),
            directoryTitle: fromIndex ? '作曲家总索引' : '作曲家索引',
            initialFilter: route.get('q') || '',
            initialPage: Number(route.get('page')),
            updateView(filter, page, selectedId) {
                if (catalogPanel.hidden) return;
                if (selectedId) route.set('composer', selectedId);
                if (filter) route.set('q', filter);
                else route.delete('q');
                if (page > 1) route.set('page', page);
                else route.delete('page');
                alternateMode.href = catalogUrl(route, !useMap);
                const url = new URL(window.location.href);
                url.search = route.toString();
                if (useMap) modes.querySelector('[data-map-mode]').href = url.href;
                if (url.href !== window.location.href) window.history.replaceState(window.history.state, '', url);
            },
            updateMap(people, selected) {
                if (!map || catalogPanel.hidden) return;
                const nodes = people.map((person, index) => {
                    const [original, translation] = person.name.split('/');
                    return {
                        id: `catalog-composer:${person.id}`,
                        parent_id: category.id,
                        sort_order: index,
                        name_zh: translation || original,
                        name_en: translation ? original : '',
                        browse_label: '浏览馆藏 ↗',
                        browse_url: selected ? '#encyclopedia-composer-works' : composerUrl(person.id),
                    };
                });
                map.setBrowseChildren(category.id, nodes, selected && `catalog-composer:${selected}`);
            },
        });
    }

    function mapNodeUrl(item) {
        if (item.browse_url) return item.browse_url;
        return isCatalog(item.id) ? mapUrl(item.id) : browseUrl(item);
    }

    function renderBrowseHome(categories, useMap, entries) {
        const modes = document.getElementById('encyclopedia-browse-modes');
        const panel = document.getElementById('encyclopedia-mind-map');
        const directoryLink = modes.querySelector('[data-directory-mode]');
        if (useMap && window.EncyclopediaMindMap) {
            const category = categories.find(item => item.id === categoryId);
            const scopedCatalog = isCatalog(category?.id);
            if (category) directoryLink.href = browseUrl(category);
            const mapLink = modes.querySelector('[data-map-mode]');
            mapLink.href = mapUrl(category?.id);
            panel.hidden = false;
            root.classList.add('encyclopedia-map-view');
            try {
                const mapCategories = categories.map(item => isCatalog(item.id) ?
                    {...item, browse_label: item.id === workIndexId ? '作品索引 ↗' : '馆藏索引 ↗'} : item);
                const published = entries.filter(item => item.status === 'published');
                mapCategories.push(...window.EncyclopediaComposerView.mapNodes(published, categoryId === composerIndexId));
                const map = window.EncyclopediaMindMap(panel, mapCategories, {
                    categoryUrl: mapNodeUrl,
                    locate: category?.id,
                    resetLocation() {
                        window.history.replaceState(window.history.state, '', mapUrl());
                        mapLink.href = mapUrl();
                        directoryLink.href = 'index.html?view=directory';
                        catalogPanel.hidden = true;
                        workPanel.hidden = true;
                        catalogJump.hidden = true;
                    },
                });
                mapLink.setAttribute('aria-current', 'page');
                modes.hidden = false;
                if (scopedCatalog) {
                    catalogJump.hidden = false;
                    showCatalogPanel(category, map, entries);
                }
                return;
            } catch (error) {
                panel.hidden = true;
                root.classList.remove('encyclopedia-map-view');
                directoryLink.href = 'index.html?view=directory';
                console.error(error);
            }
        }
        directoryLink.setAttribute('aria-current', 'page');
        modes.hidden = false;
        renderHome(categories.filter(category => !category.parent_id));
    }

    function renderHome(categories) {
        const template = document.getElementById('encyclopedia-card-template');
        for (const category of categories) {
            const card = template.content.cloneNode(true);
            const link = card.querySelector('a');
            link.href = categoryUrl(category.id);
            card.querySelector('use').setAttribute('href', `${iconSprite}#${category.id}`);
            card.querySelector('[data-name-zh]').textContent = category.name_zh;
            card.querySelector('[data-name-en]').textContent = category.name_en;
            card.querySelector('[data-description]').textContent = category.description;
            grid.append(card);
        }
        grid.hidden = false;
    }

    function childrenOf(category, categories) {
        return categories.filter(item => item.parent_id === category.id)
            .sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0));
    }

    function renderDirectory(category, children, categories) {
        const list = document.getElementById('encyclopedia-subcategories');
        if (category.directory_label) list.setAttribute('aria-label', category.directory_label);
        if (category.directory_note) {
            const note = document.getElementById('encyclopedia-directory-note');
            note.textContent = category.directory_note;
            note.hidden = false;
        }
        renderCards(list, category, children, categories, new Set([category.id]));
        document.getElementById('encyclopedia-directory').hidden = false;
    }

    function addDisclosure(card, title, label, content) {
        const details = document.createElement('details');
        details.className = 'encyclopedia-directory-extra';
        const summary = document.createElement('summary');
        summary.textContent = label;
        summary.setAttribute('aria-label', `${title} · ${label}`);
        details.append(summary, content);
        card.querySelector('li').append(details);
        return details;
    }

    function renderCards(list, category, children, categories, ancestors) {
        const template = document.getElementById('encyclopedia-directory-template');
        for (const child of children) {
            if (ancestors.has(child.target_id || child.id)) continue;
            const card = template.content.cloneNode(true);
            const link = card.querySelector('a');
            link.href = browseUrl(child);
            if (child.target_id) {
                link.dataset.referenceTarget = child.target_id;
                card.querySelector('[data-category-reference]').hidden = false;
            }
            if (child.target_id || child.inline_directory) {
                const target = child.target_id ? categories.find(item => item.id === child.target_id) : child;
                const rows = childrenOf(target, categories);
                if (rows.length) {
                    const nested = document.createElement('ol');
                    nested.className = 'encyclopedia-directory-list';
                    nested.setAttribute('aria-label', target.directory_label || target.name_zh);
                    const details = addDisclosure(card, child.name_zh, `下级目录（${rows.length}）`, nested);
                    details.addEventListener('toggle', () => {
                        if (!details.open || nested.childElementCount) return;
                        renderCards(nested, target, rows, categories, new Set(ancestors).add(target.id));
                    });
                }
            }
            card.querySelector('[data-name-zh]').textContent = child.name_zh;
            card.querySelector('[data-name-en]').textContent = child.name_en;
            if (child.icon) {
                const icon = card.querySelector('[data-icon]');
                icon.querySelector('use').setAttribute('href', `${iconSprite}#${child.icon}`);
                icon.hidden = false;
            }
            if (child.description) {
                const description = card.querySelector('[data-description]');
                description.textContent = child.description;
                description.hidden = false;
            }
            if (child.date_label) {
                const date = card.querySelector('[data-date-label]');
                date.textContent = child.date_label;
                date.hidden = false;
            }
            if (category.show_child_sources && child.sources?.length) {
                const sources = document.createElement('ul');
                appendSources(sources, child.sources);
                if (sources.childElementCount) addDisclosure(card, child.name_zh, '分类依据', sources);
            }
            list.append(card);
        }
    }

    function renderBreadcrumb(category, categories, title) {
        const current = document.getElementById('encyclopedia-current');
        const ancestors = [];
        const visited = new Set([category?.id]);
        let parentId = category?.parent_id;
        while (parentId && !visited.has(parentId)) {
            const parent = categories.find(item => item.id === parentId);
            if (!parent) break;
            ancestors.push(parent);
            visited.add(parentId);
            parentId = parent.parent_id;
        }

        const directParent = ancestors[0];
        for (const ancestor of ancestors.reverse()) {
            const item = document.createElement('li');
            const link = document.createElement('a');
            link.href = categoryUrl(ancestor.id);
            link.textContent = ancestor.name_zh;
            item.append(link);
            current.before(item);
        }
        current.textContent = title;
        document.getElementById('encyclopedia-breadcrumb').hidden = false;
        return directParent;
    }

    function renderCategory(category, categories, showCatalog) {
        const title = document.getElementById('encyclopedia-title');
        const englishTitle = document.getElementById('encyclopedia-title-en');
        const intro = document.getElementById('encyclopedia-intro');
        const icon = document.getElementById('encyclopedia-category-icon');
        document.getElementById('encyclopedia-nav-link').setAttribute('aria-current', 'location');

        if (category) {
            title.textContent = category.name_zh;
            englishTitle.textContent = category.name_en;
            intro.textContent = category.description || '';
            intro.hidden = !category.description;
            const iconId = category.icon || (category.parent_id ? '' : category.id);
            if (iconId) {
                icon.querySelector('use').setAttribute('href', `${iconSprite}#${iconId}`);
                icon.removeAttribute('hidden');
            }
            if (category.date_label) {
                const date = document.getElementById('encyclopedia-period-date');
                date.textContent = category.date_label;
                date.hidden = false;
            }
        } else {
            title.textContent = '未找到该分类';
            englishTitle.hidden = true;
            intro.hidden = true;
            document.getElementById('encyclopedia-status-title').hidden = true;
            categoryPanel.removeAttribute('aria-labelledby');
        }

        document.title = `${title.textContent} | Maotong's Music Encyclopedia`;
        root.classList.add('encyclopedia-category-view');
        const parent = renderBreadcrumb(category, categories, title.textContent);
        const children = category ? childrenOf(category, categories) : [];
        const back = document.getElementById(children.length ? 'encyclopedia-directory-back' : 'encyclopedia-category-back');
        if (parent) {
            back.href = categoryUrl(parent.id);
            back.textContent = `返回${parent.name_zh}`;
        }
        if (children.length) {
            renderDirectory(category, children, categories);
        } else if (!showCatalog) {
            categoryPanel.hidden = false;
        }
    }

    function appendSources(list, sources) {
        for (const source of sources) {
            let url;
            try {
                url = new URL(source.url);
            } catch {
                continue;
            }
            if (url.protocol !== 'https:' || url.username || url.password) continue;

            const item = document.createElement('li');
            const link = document.createElement('a');
            link.href = url.href;
            link.textContent = source.citation;
            item.append(link);
            list.append(item);
        }
    }

    function renderCategorySources(category, reference) {
        const citedNode = reference?.sources ? reference : category;
        if (!citedNode.sources?.length) return;

        const panel = document.getElementById('encyclopedia-category-sources');
        const list = panel.querySelector('ul');
        appendSources(list, citedNode.sources);
        if (!list.childElementCount) return;
        if (citedNode === reference && reference.description) {
            const context = panel.querySelector('[data-source-context]');
            context.textContent = reference.description;
            context.hidden = false;
        }
        panel.hidden = false;
    }

    // Optional return route. A failed repertoire request must not interrupt the encyclopedia.
    async function showRepertoireLink(category, location) {
        try {
            const response = await fetch('../repertoire/data/tags.json', {cache: 'no-cache'});
            if (!response.ok) return;
            const data = await response.json();
            const addLink = (label, params) => {
                const link = document.createElement('a');
                link.className = 'encyclopedia-back-link ms-3 d-inline-block';
                link.textContent = label;
                link.href = '../repertoire/index.html?' + new URLSearchParams(params);
                location.append(link);
            };
            if (data.encyclopedia_topics?.some(t => t.category_id === category.id)) {
                addLink('查找相关声乐曲目 →', {view: 'list', topic: category.id});
            }
            const tag = data.tags?.find(t => t.reading_id === category.id);
            if (tag) addLink('声乐标签 · ' + tag.name_zh + ' →', {tag: tag.id});
        } catch {
            // The category, references and entries remain usable offline.
        }
    }

    async function loadCategories() {
        try {
            const response = await fetch('categories.json?v=7.9');
            if (!response.ok) throw new Error(`Category request failed (${response.status})`);
            const {schema_version: version, categories: rows} = await response.json();
            if (version !== 1 || !Array.isArray(rows)) throw new Error('Invalid category data');
            const categories = resolveBrowseNodes(rows);

            const entryView = window.EncyclopediaEntries;
            if (entryId !== null) {
                const entries = await entryView.load();
                const entry = entries.find(item => item.id === entryId && item.status === 'published');
                entryView.renderEntry(entry, categories, categoryUrl, renderBreadcrumb, entries);
            } else if (categoryId === null || view === 'map') {
                const entries = view === 'directory' ? [] : await entryView.load().catch(() => []);
                renderBrowseHome(categories, view !== 'directory', entries);
            } else {
                const requested = categories.find(item => item.id === categoryId);
                const via = categories.find(item => item.id === route.get('via'));
                const reference = requested?.target_id ? requested : via?.target_id === categoryId ? via : null;
                const category = reference ? categories.find(item => item.id === reference.target_id) : requested;
                const showCatalog = isCatalog(category?.id);
                renderCategory(category, categories, showCatalog);
                if (!category) return;
                renderCategorySources(category, reference);
                if (reference) {
                    if (reference === requested) window.history.replaceState(window.history.state, '', browseUrl(reference));
                    const origin = categories.find(item => item.id === reference.parent_id);
                    const notice = document.getElementById('encyclopedia-reference-origin');
                    const link = notice.querySelector('a');
                    link.href = categoryUrl(origin.id);
                    link.textContent = origin.name_zh;
                    notice.hidden = false;
                    const canonical = document.createElement('link');
                    canonical.rel = 'canonical';
                    canonical.href = categoryUrl(category.id);
                    document.head.append(canonical);
                }
                const mapLocation = document.getElementById('encyclopedia-map-location');
                mapLocation.querySelector('a').href = mapUrl(reference?.id ?? category.id);
                mapLocation.hidden = false;
                showRepertoireLink(category, mapLocation);
                const records = entryView.load();
                if (showCatalog) showCatalogPanel(category, null, records.catch(() => []));
                try {
                    const entries = await records;
                    if (entryView.renderCategoryEntries(entries, category.id)) {
                        document.getElementById('encyclopedia-status-title').hidden = true;
                        categoryPanel.removeAttribute('aria-labelledby');
                    }
                } catch (error) {
                    console.error(error);
                }
            }
        } catch (error) {
            const message = document.getElementById('encyclopedia-load-error');
            if (entryId !== null) message.textContent = '暂时无法加载词条，请刷新页面重试。';
            message.hidden = false;
            console.error(error);
        }
    }

    loadCategories();
})();
