/* Vocal repertoire V0.1: page controller. Logic lives in repertoire-core.js. */
(function (root) {
    'use strict';
    const Core = root.RepertoireCore;
    const doc = root.document;
    const $ = (sel, scope) => (scope || doc).querySelector(sel);
    const $$ = (sel, scope) => [...(scope || doc).querySelectorAll(sel)];

    const state = {data: null, index: null, options: null, catalogRows: null, catalogState: 'loading'};

    /* ---------- theme (same storage key as the rest of the site) ---------- */
    function initTheme() {
        const button = $('#repertoire-theme');
        let saved = null;
        try { saved = localStorage.getItem('theme'); } catch (e) { /* storage blocked */ }
        const prefersDark = root.matchMedia && root.matchMedia('(prefers-color-scheme: dark)').matches;
        apply(saved === 'dark' || (!saved && prefersDark) ? 'dark' : 'light');
        function apply(theme) {
            if (theme === 'dark') doc.documentElement.setAttribute('data-theme', 'dark');
            else doc.documentElement.removeAttribute('data-theme');
            button.title = theme === 'dark' ? '切换浅色模式' : '切换深色模式';
            button.setAttribute('aria-label', button.title);
            button.textContent = theme === 'dark' ? '☀️' : '🌙';
        }
        button.addEventListener('click', () => {
            const next = doc.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
            apply(next);
            try { localStorage.setItem('theme', next); } catch (e) { /* ignore */ }
        });
    }

    /* ---------- DOM helpers ---------- */
    function el(tag, text, className) {
        const node = doc.createElement(tag);
        if (text != null && text !== '') node.textContent = text;
        if (className) node.className = className;
        return node;
    }
    function link(text, href, className) {
        const a = el('a', text, className);
        a.href = href;
        if (/^index\.html/.test(href)) a.dataset.internal = '';
        return a;
    }
    const url = params => 'index.html' + (params && String(params) ? '?' + params : '');
    const workUrl = id => url(new URLSearchParams({work: id}));
    const tagUrl = id => url(new URLSearchParams({tag: id}));
    const listUrl = criteria => url('view=list' + (criteria ? '&' + criteria : ''));
    const returnUrl = () => listUrl(root.history.state?.filters);
    const filterUrl = (key, value) => listUrl(new URLSearchParams({[key]: value}));

    function joinNodes(parent, nodes, separator) {
        nodes.forEach((node, i) => { if (i) parent.append(separator ? separator.cloneNode(true) : '、'); parent.append(node); });
        return parent;
    }
    function voiceList(values) { return [...values].map(v => Core.VOICES[v] || v).join('、'); }
    function langList(codes) { return codes.map(c => Core.LANGUAGES[c] || c).join('、'); }
    function difficultyText(d) { return d == null ? '' : d + ' · ' + Core.DIFFICULTY[d]; }
    function workDifficulty(work) {
        if (!work.difficulties.length) return '';
        const [lo, hi] = [work.difficulties[0], work.difficulties[work.difficulties.length - 1]];
        return lo === hi ? difficultyText(lo) : difficultyText(lo) + ' 至 ' + difficultyText(hi);
    }
    // The Chinese title is shown once only when it differs from the original title.
    function zhTitle(work) {
        if (!work.title_zh || work.title_zh === work.title_original) return '';
        return work.title_zh + (work.title_zh_status === 'provisional' ? '（暂译）' : '');
    }
    function composerName(work) {
        const c = work.composer;
        return c ? (c.name_zh || c.name) : '';
    }

    function tagChips(work, limit) {
        const ul = el('ul', '', 'repertoire-tags');
        const links = work.tagLinks.slice().sort((a, b) => (a.weight === 'core' ? 0 : 1) - (b.weight === 'core' ? 0 : 1));
        for (const l of links.slice(0, limit || links.length)) {
            const tag = state.index.tags.get(l.tag_id);
            const li = el('li');
            const a = link(tag.name_zh, tagUrl(tag.id), 'repertoire-tag' + (l.weight === 'core' ? '' : ' secondary'));
            a.title = tag.name_en + ' · ' + Core.TAG_WEIGHTS[l.weight] + '标签' + (l.context ? ' · ' + l.context : '');
            li.append(a);
            ul.append(li);
        }
        return ul;
    }

    /* ---------- loading ---------- */
    async function loadJson(path) {
        const response = await fetch(path, {cache: 'no-cache'});
        if (!response.ok) throw new Error('无法读取 ' + path);
        return response.json();
    }
    async function loadData() {
        const [works, versions, composers, tags, directory] = await Promise.all([
            ...['works', 'versions', 'composers', 'tags'].map(name => loadJson('data/' + name + '.json')),
            loadJson('../encyclopedia/categories.json').catch(() => null),
        ]);
        if ([works, versions, composers, tags].some(d => d.schema_version !== 1)) throw new Error('曲目库数据版本不兼容');
        const encyclopedia = directory?.schema_version === 1 ? directory.categories : [];
        return {works: works.works, versions: versions.versions, composers: composers.composers, tags, encyclopedia};
    }
    // Only an explicitly local catalogue may read data.json. Never revive withdrawn records on failure.
    async function loadCatalog() {
        const config = await fetch('../site-config.json', {cache: 'no-store'});
        if (!config.ok) throw new Error('无法读取网站配置');
        const published = await root.WebsiteCatalog.load(await config.json(), {parts: ['scores']});
        if (published) return published.scores;
        const local = await fetch('../data.json', {cache: 'no-cache'});
        if (!local.ok) throw new Error('无法读取乐谱目录');
        const rows = await local.json();
        if (!Array.isArray(rows)) throw new Error('乐谱目录格式无效');
        return rows;
    }
    function rebuild() {
        let catalog = null;
        if (state.catalogRows) {
            const people = root.ComposerIndex.build(state.catalogRows);
            catalog = Core.makeCatalog(state.catalogRows, raw => people.idsFor(raw));
        }
        state.index = Core.buildIndex(state.data, {catalog});
        state.options = Core.facetOptions(state.index);
    }

    /* ---------- routing ---------- */
    const filterKeys = new Set(['q', 'composer', 'author', 'lang', 'period', 'genre', 'voice', 'voice_source',
        'difficulty', 'tags', 'tag_mode', 'year_from', 'year_to', 'sort', 'topic']);
    function route() {
        const params = new URLSearchParams(root.location.search);
        if (params.get('work')) return {view: 'work', id: params.get('work')};
        if (params.get('tag')) return {view: 'tag', id: params.get('tag')};
        if (params.get('view') === 'tags') return {view: 'tags'};
        if (params.get('view') === 'topics') return {view: 'topics'};
        if (!params.has('view') && ![...params.keys()].some(key => filterKeys.has(key))) return {view: 'home'};
        return {view: 'list', criteria: Core.parseCriteria(root.location.search)};
    }
    function navigate(href, editing) {
        const previous = route();
        const filters = previous.view === 'list' ? Core.serializeCriteria(previous.criteria) : root.history.state?.filters;
        root.history[editing ? 'replaceState' : 'pushState']({filters}, '', href);
        const next = route();
        render(previous.view !== next.view || previous.id !== next.id, editing);
    }

    function setHeader(title, subtitle, intro, crumb) {
        $('[data-page-title]').textContent = title;
        const sub = $('[data-page-subtitle]');
        $('[data-page-title]').lang = 'zh-CN';
        sub.lang = 'en';
        sub.textContent = subtitle || '';
        sub.hidden = !subtitle;
        $('[data-page-intro]').textContent = intro || '';
        $('[data-page-intro]').hidden = !intro;
        $('[data-breadcrumb]').hidden = !crumb;
        $('[data-breadcrumb-current]').textContent = crumb || '';
        doc.title = (crumb ? title + ' | ' : '') + '声乐曲目库 | 征集网站名字中';
    }

    function render(scroll, editing) {
        const r = route();
        $$('[data-view]').forEach(section => { section.hidden = section.dataset.view !== r.view; });
        $$('[data-mode]').forEach(a => {
            const current = a.dataset.mode === (r.view === 'tag' ? 'tags' : r.view);
            if (a.dataset.mode === 'list') a.href = r.view === 'list' ? listUrl(Core.serializeCriteria(r.criteria)) : returnUrl();
            if (current) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
        });
        $('[data-status]').hidden = true;
        $('[data-home-search]').hidden = r.view !== 'home';
        if (r.view === 'home') renderHome();
        else if (r.view === 'work') {
            renderWork(r.id);
            if (state.index.works.has(r.id) && state.catalogState === 'loading') verifyScores();
        }
        else if (r.view === 'tag') renderTag(r.id);
        else if (r.view === 'tags') renderCategories();
        else if (r.view === 'topics') renderTopics();
        else renderList(r.criteria, editing);
        if (scroll) {
            $('#repertoire-main').focus({preventScroll: true});
            root.scrollTo({top: 0, behavior: 'instant'});
        }
    }

    function renderHome() {
        const o = state.options;
        setHeader('声乐曲目库', 'Vocal Repertoire',
            state.index.works.size + ' 首作品 · ' + o.composer.length + ' 位作曲家 · ' + o.lang.length + ' 种演唱语言');
        const works = [...state.index.works.values()];
        const order = new Map(o.period.map((p, i) => [p.value, i]));
        works.sort((a, b) => (order.get(a.period) ?? Infinity) - (order.get(b.period) ?? Infinity));
        $('[data-selection]').replaceChildren(...works.slice(0, 6).map(work => {
            const card = resultCard(work);
            if (work.period) card.prepend(link(Core.PERIODS[work.period], filterUrl('period', work.period), 'repertoire-era'));
            return card;
        }));
    }

    /* ---------- list view ---------- */
    let formBuilt = false;
    const multiFields = ['composer', 'author', 'lang', 'period', 'genre', 'voice', 'difficulty', 'topic'];
    function buildForm() {
        const form = $('[data-filters]');
        const o = state.options;
        for (const key of multiFields) {
            const field = $('[data-field="' + key + '"]');
            const choices = el('div', '', 'repertoire-checks');
            for (const option of o[key]) {
                const label = el('label');
                const input = el('input');
                input.type = 'checkbox';
                input.name = key;
                input.value = option.value;
                label.append(input, option.label + '（' + option.count + '）');
                choices.append(label);
            }
            field.append(choices);
            field.hidden = !o[key].length;
        }
        const sort = $('#rep-sort');
        sort.replaceChildren(...Object.entries(Core.SORTS).map(([value, label]) => {
            const option = el('option', label); option.value = value; return option;
        }));
        sort.addEventListener('change', () => navigate(listUrl(Core.serializeCriteria(readForm()))));
        const groups = $('[data-checks="tags"]');
        const compact = o.tags.filter(g => !state.index.tagGroups.has(g.category.id))
            .reduce((n, group) => n + group.tags.length, 0) <= 12;
        const choices = el('div', '', 'repertoire-checks');
        for (const group of o.tags) {
            const details = el('details');
            details.append(el('summary', group.category.name_zh + ' ' + group.category.name_en));
            const subgroup = state.index.tagGroups.has(group.category.id);
            const box = compact && !subgroup ? choices : el('div', '', 'repertoire-checks');
            if (subgroup) details.open = group.tags.length <= 8;
            for (const t of group.tags) {
                const label = el('label', '', 'depth-' + Math.min(t.depth, 2));
                const input = el('input'); input.type = 'checkbox'; input.name = 'tags'; input.value = t.value;
                label.append(input, ' ' + t.label + '（' + t.count + '）');
                label.title = group.category.name_zh + ' · ' + t.label_en;
                box.append(label);
            }
            if (box !== choices) {
                details.append(box);
                groups.append(details);
            }
        }
        if (compact && choices.childElementCount) groups.prepend(choices);
        groups.closest('[data-field]').hidden = !o.tags.length;

        const toggle = $('[data-toggle-filters]');
        function toggleFilters(open) {
            toggle.setAttribute('aria-expanded', String(open));
            toggle.textContent = open ? '收起筛选' : '展开筛选';
        }
        toggle.addEventListener('click', () => toggleFilters(toggle.getAttribute('aria-expanded') !== 'true'));
        function showResults() {
            toggleFilters(false);
            $('.repertoire-results').scrollIntoView({block: 'start'});
            $('#rep-sort').focus({preventScroll: true});
        }
        $('[data-show-results]').addEventListener('click', showResults);
        form.addEventListener('submit', event => { event.preventDefault(); showResults(); });
        function onInput(event) {
            if (event.isComposing) return;
            const typing = event.target.name === 'q' || event.target.type === 'number';
            navigate(listUrl(Core.serializeCriteria(readForm())), typing ? event.target : null);
        }
        form.addEventListener('input', onInput);
        form.addEventListener('compositionend', onInput);
        form.addEventListener('reset', event => {
            event.preventDefault();
            navigate(listUrl());
        });
        formBuilt = true;
    }
    function readForm() {
        const values = new URLSearchParams(new FormData($('[data-filters]')));
        values.set('sort', $('#rep-sort').value);
        return Core.parseCriteria(values);
    }
    function writeForm(c, editing) {
        const form = $('[data-filters]');
        for (const input of $$('input[type="checkbox"]', form)) {
            input.checked = c[input.name].includes(input.value);
            const details = input.closest('details');
            if (input.checked && details) details.open = true;
        }
        form.elements.voice_source.value = c.voiceSource;
        form.elements.tag_mode.value = c.tagMode;
        $('#rep-sort').value = c.sort;
        for (const [name, value] of [['q', c.q], ['year_from', c.yearFrom], ['year_to', c.yearTo]]) {
            const field = form.elements[name];
            // Keep partial years and spaces while typing, but reflect both ends
            // immediately when parseCriteria normalizes a reversed interval.
            if (field !== editing || (name !== 'q' && value != null)) field.value = value ?? '';
            if (value && name !== 'q') field.closest('details').open = true;
        }
    }

    function activeChips(c) {
        const box = $('[data-active]');
        box.replaceChildren();
        const labelFor = (key, value) => {
            const found = (state.options[key] || []).find(o => o.value === value);
            if (found) return found.label;
            if (key === 'tags') { const t = state.index.tags.get(value); return t ? t.name_zh : value; }
            if (key === 'difficulty' && value === Core.UNKNOWN) return '未定级';
            return value;
        };
        const names = {composer: '作曲家', author: '文本作者', lang: '语言', period: '时期', genre: '体裁', voice: '声部', difficulty: '难度', tags: '标签', topic: '百科专题'};
        const add = (text, next) => {
            const li = el('li');
            const button = el('button', text + ' ×');
            button.type = 'button';
            button.setAttribute('aria-label', '移除条件：' + text);
            button.addEventListener('click', () => navigate(listUrl(Core.serializeCriteria(next))));
            li.append(button);
            box.append(li);
        };
        if (c.q) add('关键词：' + c.q, {...c, q: ''});
        for (const key of Object.keys(names)) for (const value of c[key]) {
            add(names[key] + '：' + labelFor(key, value), {...c, [key]: c[key].filter(v => v !== value)});
        }
        if (c.yearFrom != null || c.yearTo != null) {
            add('创作年份：' + (c.yearFrom == null ? '' : c.yearFrom) + '–' + (c.yearTo == null ? '' : c.yearTo), {...c, yearFrom: null, yearTo: null});
        }
        if (c.voiceSource !== 'any') add(c.voiceSource === 'designated' ? '仅作曲家指定' : '推荐或版本适用', {...c, voiceSource: 'any'});
        if (c.tags.length > 1) {
            const li = el('li', c.tagMode === 'any' ? '标签任意匹配' : '标签全部匹配', 'repertoire-note');
            box.append(li);
        }
    }

    function resultCard(work, sort) {
        const li = el('li', '', 'repertoire-card');
        const h2 = el('h3', '', 'font-serif');
        const a = link('', workUrl(work.id));
        const original = el('span', work.title_original);
        original.lang = work.languages.length === 1 ? work.languages[0] : '';
        a.replaceChildren(original);
        if (zhTitle(work)) a.append(' ', el('span', zhTitle(work), 'zh'));
        h2.append(a);
        if (work.review_status && work.review_status !== 'reviewed') h2.append(el('span', Core.REVIEW_STATUS[work.review_status], 'repertoire-badge'));
        li.append(h2);
        const parent = work.parent ? '《' + (work.parent.title_zh || work.parent.title_original) + '》' + (work.sequence ? '第 ' + work.sequence + ' 首' : '')
            : work.collection_title ? '《' + (work.collection_title_zh || work.collection_title) + '》' + (work.sequence ? '第 ' + work.sequence + ' 首' : '') : '';
        const birth = sort === 'composer-birth' ? (work.composer?.birth_year ? '（' + work.composer.birth_year + ' 年生）' : '（生年待核）') : '';
        const meta = [composerName(work) + birth, work.catalog_number, parent, Core.yearLabel(work),
            langList(work.languages), Core.GENRES[work.genre], workDifficulty(work) && '难度 ' + workDifficulty(work),
            work.versions.length > 1 && work.versions.length + ' 个版本'].filter(Boolean);
        li.append(el('p', meta.join(' · '), 'repertoire-meta'));
        if (work.tagLinks.length) li.append(tagChips(work, 6));
        return li;
    }

    function renderList(c, editing) {
        const topic = c.topic.length === 1 && state.index.topics.get(c.topic[0]);
        setHeader(topic ? topic.name_zh : '曲目检索', topic?.name_en, topic?.guide, '曲目检索');
        if (!formBuilt) buildForm();
        writeForm(c, editing);
        activeChips(c);
        const results = Core.filterWorks(state.index, c);
        const total = state.index.works.size;
        $('[data-show-results]').textContent = '查看结果（' + results.length + '）';
        $('[data-count]').textContent = Core.isEmptyCriteria(c)
            ? '共 ' + total + ' 首曲目' : '找到 ' + results.length + ' 首曲目（共 ' + total + ' 首）';
        $('[data-results]').replaceChildren(...results.map(work => resultCard(work, c.sort)));
        const empty = $('[data-empty]');
        empty.hidden = results.length > 0;
        empty.textContent = !total ? '曲目库尚未收录正式曲目。首批样本正在核对，确认后上线。'
            : '没有符合全部条件的曲目。可以减少条件，或把标签改为“任意匹配”。';
        if (c.topic.length && !state.index.topics.size) empty.textContent = '百科专题暂不可用，请移除专题条件或刷新页面。';
    }

    /* ---------- tag views ---------- */
    function readingLink(entry, text) {
        return link(text || entry.name_zh, '../encyclopedia/index.html?' + new URLSearchParams({category: entry.id}), 'repertoire-reading');
    }

    function renderTopics() {
        const box = $('[data-topics]');
        box.replaceChildren();
        const groups = new Map();
        for (const t of state.index.topics.values()) {
            if (!groups.has(t.group)) groups.set(t.group, []);
            groups.get(t.group).push(t);
        }
        setHeader('百科选曲', 'Explore by Topic', groups.size
            ? '从音乐百科的 ' + groups.size + ' 个分类、' + state.index.topics.size + ' 个专题出发，找一组可以放在一起唱的作品。'
            : '暂时无法读取百科专题，请稍后重试。', '百科选曲');
        for (const [group, topics] of groups) {
            const card = el('section', '', 'repertoire-category');
            const en = el('p', group.name_en, 'en');
            en.lang = 'en';
            card.append(el('h2', group.name_zh, 'font-serif'), en);
            for (const t of topics) {
                const row = el('div', '', 'repertoire-topic');
                const find = link(t.name_zh + ' · ' + t.count + ' 首', filterUrl('topic', t.id));
                const read = readingLink(t, '看百科 ↗');
                read.setAttribute('aria-label', '在音乐百科中查看' + t.name_zh);
                row.append(find, read, el('p', t.guide));
                card.append(row);
            }
            box.append(card);
        }
    }

    function renderCategories() {
        setHeader('标签分类', 'Tags by Category', '选择标签，浏览使用这一标签的曲目。', '标签分类');
        const box = $('[data-categories]');
        box.replaceChildren(...state.index.categories.map(cat => {
            const section = el('section', '', 'repertoire-category');
            section.append(el('h2', cat.name_zh, 'font-serif'));
            const en = el('p', cat.name_en, 'en'); en.lang = 'en';
            section.append(en);
            const used = [...state.index.tags.values()].filter(t => t.category === cat.id && !state.index.tags.has(t.parent_id));
            if (!used.length) section.append(el('p', '暂无标签。', 'none'));
            const addTag = (ul, tag, depth) => {
                const count = Core.worksForTag(state.index, tag.id);
                const li = el('li');
                const a = link((depth ? '└ ' : '') + tag.name_zh + '（' + (count.core.length + count.secondary.length) + '）', tagUrl(tag.id), 'repertoire-tag');
                a.title = tag.name_en;
                li.append(a);
                ul.append(li);
                tag.children.forEach(child => addTag(ul, child, depth + 1));
            };
            for (const group of [null, ...state.index.tagGroups.values()]) {
                const items = used.filter(t => t.group_id === group?.id);
                if (!items.length) continue;
                if (group) section.append(el('h3', group.name_zh, 'repertoire-group-heading'));
                const ul = el('ul', '', 'repertoire-tags');
                items.forEach(tag => addTag(ul, tag, 0));
                section.append(ul);
            }
            const reading = state.index.encyclopedia.get(cat.reading_id);
            if (reading) section.append(readingLink(reading, '音乐百科 · ' + reading.name_zh + ' ↗'));
            return section;
        }));
    }

    function renderTag(id) {
        const box = $('[data-tag-detail]');
        box.replaceChildren();
        const tag = state.index.tags.get(id);
        if (!tag) {
            setHeader('未找到标签', '', '', '未找到');
            box.append(el('p', '没有这个标签，可能已改名或合并。'), link('浏览全部标签', url('view=tags'), 'repertoire-back'));
            return;
        }
        const cat = state.index.categories.find(c => c.id === tag.category);
        setHeader(tag.name_zh, tag.name_en, tag.definition || '', tag.name_zh);
        const facts = el('dl', '', 'repertoire-facts');
        const fact = (term, value) => { if (value == null || value === '' ) return; facts.append(el('dt', term)); const dd = el('dd'); dd.append(value); facts.append(dd); };
        const group = state.index.tagGroups.get(tag.group_id);
        fact('分类', group ? cat.name_zh + ' / ' + group.name_zh : cat ? cat.name_zh + ' ' + cat.name_en : tag.category);
        const reading = state.index.encyclopedia.get(tag.reading_id || cat?.reading_id);
        if (reading) fact('音乐百科', readingLink(reading));
        const parent = state.index.tags.get(tag.parent_id);
        if (parent) fact('上级标签', link(parent.name_zh, tagUrl(parent.id)));
        if (tag.children.length) fact('下级标签', joinNodes(el('span'), tag.children.map(t => link(t.name_zh, tagUrl(t.id)))));
        const aliases = (tag.aliases || []).filter(a => a !== reading?.name_zh);
        if (aliases.length) fact('同义词与别名', aliases.join('、'));
        box.append(facts);
        const {core, secondary} = Core.worksForTag(state.index, tag.id);
        if (core.length || secondary.length) {
            const p = el('p');
            p.append(link('在检索中按此标签筛选', filterUrl('tags', tag.id)));
            box.append(p);
        }
        const section = (title, works) => {
            box.append(el('h2', title + ' · ' + works.length + ' 首', 'font-serif'));
            const ul = el('ul', '', 'repertoire-list');
            for (const work of works) {
                const card = resultCard(work);
                const context = work.tagLinks.find(l => l.tag_id === tag.id)?.context;
                if (context) card.append(el('p', context, 'repertoire-meta'));
                ul.append(card);
            }
            box.append(ul);
        };
        if (core.length) section('核心标签曲目', core);
        if (secondary.length) section(tag.children.length ? '次要标签或下级标签曲目' : '次要标签曲目', secondary);
        if (!core.length && !secondary.length) box.append(el('p', '暂无曲目使用此标签。', 'repertoire-note'));
        box.append(link('返回标签分类', url('view=tags'), 'repertoire-back'));
    }

    /* ---------- work detail ---------- */
    function renderWork(id) {
        const box = $('[data-work-detail]');
        box.replaceChildren();
        const work = state.index.works.get(id);
        if (!work) {
            setHeader('未找到曲目', '', '', '未找到');
            box.append(el('p', '没有这首曲目，可能尚未收录或编号有误。'), link('返回曲目检索', returnUrl(), 'repertoire-back'));
            return;
        }
        setHeader(work.title_original, zhTitle(work), '', work.title_zh || work.title_original);
        const subtitle = $('[data-page-subtitle]');
        subtitle.lang = 'zh-CN';
        $('[data-page-title]').lang = work.languages.length === 1 ? work.languages[0] : '';

        box.append(el('h2', '作品信息', 'font-serif'));
        const facts = el('dl', '', 'repertoire-facts');
        const fact = (term, value) => {
            if (value == null || value === '' || (value instanceof Node && !value.textContent)) return;
            facts.append(el('dt', term));
            const dd = el('dd');
            dd.append(value);
            facts.append(dd);
        };
        const c = work.composer;
        if (c) {
            const span = el('span');
            span.append(link(Core.composerLabel(c), filterUrl('composer', c.id)));
            if (c.birth_year != null) span.append('（' + c.birth_year + ' 年生）');
            if (c.birth_year_note) span.append(' · ' + c.birth_year_note);
            fact('作曲家', span);
        }
        if (work.textAuthors.length) {
            fact('文本作者', joinNodes(el('span'), work.textAuthors.map(a => {
                const span = el('span');
                const key = Core.authorKey(a);
                span.append(key ? link(Core.authorLabel(a), filterUrl('author', key)) : Core.authorLabel(a));
                if (a.role) span.append('（' + a.role + '）');
                return span;
            })));
        }
        if (work.aliases && work.aliases.length) fact('别名', work.aliases.join('；'));
        fact('创作年份', Core.yearLabel(work));
        fact('作品编号', work.catalog_number);
        if (work.parent) {
            const span = el('span');
            span.append(link(work.parent.title_original + (zhTitle(work.parent) ? ' / ' + zhTitle(work.parent) : ''), workUrl(work.parent.id)), work.sequence ? ' · 第 ' + work.sequence + ' 首' : '');
            fact('所属套曲或集子', span);
        } else if (work.collection_title) {
            fact('所属套曲或集子', [work.collection_title, work.collection_title_zh].filter(Boolean).join(' / ') + (work.sequence ? ' · 第 ' + work.sequence + ' 首' : ''));
        }
        fact('体裁', Core.GENRES[work.genre]);
        fact('音乐时期', Core.PERIODS[work.period]);
        if (work.languages.length) fact('原文演唱语言', joinNodes(el('span'), work.languages.map(l => link(Core.LANGUAGES[l] || l, filterUrl('lang', l)))));
        fact('原始编制', work.original_scoring);
        fact('参考时长', work.duration_minutes != null ? '约 ' + work.duration_minutes + ' 分钟' : '');
        fact('作曲家指定声部', voiceList(work.voicesDesignated));
        fact('推荐声部', voiceList(work.voices_recommended || []));
        fact('版本适用声部', voiceList(new Set(work.versions.flatMap(v => v.voices || []))));
        fact('教学难度', workDifficulty(work) ? workDifficulty(work) + '（仅供教学参考）' : '');
        fact('审核状态', Core.REVIEW_STATUS[work.review_status] || '');
        if (work.encyclopedia_work_id) {
            fact('音乐百科', link('在作品总索引中查看', '../encyclopedia/index.html?' + new URLSearchParams({category: 'work-index', work: work.encyclopedia_work_id})));
        }
        box.append(facts);

        if (work.summary) { box.append(el('h2', '简介', 'font-serif'), el('p', work.summary)); }

        if (work.children.length) {
            box.append(el('h2', '所含曲目 · ' + work.children.length + ' 首', 'font-serif'));
            // Number the list only when every song's place is known; otherwise say it where it is.
            const numbered = work.children.every(child => child.sequence);
            const list = el(numbered ? 'ol' : 'ul');
            for (const child of work.children) {
                const li = el('li');
                if (numbered) li.value = child.sequence;
                li.append(link(child.title_original + (zhTitle(child) ? ' / ' + zhTitle(child) : ''), workUrl(child.id)));
                if (!numbered && child.sequence) li.append(' · 第 ' + child.sequence + ' 首');
                list.append(li);
            }
            box.append(list);
        }

        if (work.tagLinks.length) { box.append(el('h2', '标签', 'font-serif'), tagChips(work)); box.append(el('p', '实心为核心标签，空心为次要标签。', 'repertoire-note')); }

        const readings = new Set(work.topicIds);
        for (const l of work.tagLinks) {
            const tag = state.index.tags.get(l.tag_id);
            if (l.context) box.append(el('p', tag.name_zh + ' · ' + l.context, 'repertoire-note'));
            if (state.index.encyclopedia.has(tag.reading_id)) readings.add(tag.reading_id);
        }
        if (readings.size) {
            const topics = el('div', '', 'repertoire-readings');
            for (const id of readings) topics.append(readingLink(state.index.encyclopedia.get(id)));
            box.append(el('h2', '音乐百科专题', 'font-serif'), topics);
        }

        if (work.versions.length) {
            box.append(el('h2', '版本 · ' + work.versions.length + ' 个', 'font-serif'));
            const wrap = el('div', '', 'repertoire-table-wrap');
            const table = el('table', '', 'repertoire-table versions');
            const head = el('tr');
            const columns = ['版本', '调性', '音域', '持续音区', '适用声部', '难度', '谱件'];
            columns.forEach(h => head.append(el('th', h)));
            const thead = el('thead'); thead.append(head); table.append(thead);
            const body = el('tbody');
            for (const v of work.versions) {
                const tr = el('tr');
                const range = (lo, hi) => lo || hi ? (lo || '?') + '–' + (hi || '?') : '';
                const scores = work.scoreLinks.filter(s => s.version_id === v.id);
                const scoreCell = el('td');
                joinNodes(scoreCell, scores.map(scoreNode), el('br'));
                [v.label || v.id, v.key, range(v.range_low, v.range_high), range(v.tessitura_low, v.tessitura_high),
                    voiceList(v.voices || []), difficultyText(v.difficulty)].forEach(text => tr.append(el('td', text || '—')));
                if (!scores.length) scoreCell.textContent = '—';
                tr.append(scoreCell);
                [...tr.cells].forEach((cell, i) => {
                    cell.dataset.label = columns[i];
                    if (cell.textContent === '—') cell.classList.add('empty');
                });
                body.append(tr);
            }
            table.append(body);
            wrap.append(table);
            box.append(wrap);
            const assessed = work.versions.filter(v => (v.assessments || []).length);
            if (assessed.length) {
                box.append(el('h2', '分项评价（仅供教学参考）', 'font-serif'));
                const wrap2 = el('div', '', 'repertoire-table-wrap');
                const t2 = el('table', '', 'repertoire-table');
                const h2 = el('tr');
                ['版本', '声部', ...Object.values(Core.ASSESSMENTS)].forEach(h => h2.append(el('th', h)));
                const thead2 = el('thead'); thead2.append(h2); t2.append(thead2);
                const b2 = el('tbody');
                for (const v of assessed) for (const a of v.assessments) {
                    const tr = el('tr');
                    [v.label || v.id, Core.VOICES[a.voice] || '通用', ...Object.keys(Core.ASSESSMENTS).map(k => a[k] == null ? '—' : String(a[k]))]
                        .forEach(text => tr.append(el('td', text)));
                    b2.append(tr);
                }
                t2.append(b2);
                wrap2.append(t2);
                box.append(wrap2, el('p', '各项 1–5 分依次对应入门至专业级，未评留空。', 'repertoire-note'));
            }
        }

        const workScores = work.scoreLinks.filter(s => !s.version_id);
        if (workScores.length) {
            box.append(el('h2', '作品乐谱', 'font-serif'));
            const ul = el('ul', '', 'repertoire-scores');
            workScores.forEach(s => { const li = el('li'); li.append(scoreNode(s)); ul.append(li); });
            box.append(ul);
        }
        if (work.scoreLinks.length) {
            const note = {loading: '正在核对乐谱在架状态…', checking: '正在核对乐谱在架状态…', failed: '乐谱目录暂时无法读取，谱件在架状态待核对。', ready: ''}[state.catalogState];
            if (note) box.append(el('p', note, 'repertoire-note'));
        }

        if ((work.sources || []).length) {
            box.append(el('h2', '参考来源', 'font-serif'));
            const ul = el('ul');
            const sources = work.sources.slice();
            if (c?.birth_year_source) sources.push({citation: composerName(work) + ' · 生年资料', url: c.birth_year_source});
            for (const s of sources) {
                const li = el('li');
                if (s.url && /^https:\/\//.test(s.url)) { const a = el('a', s.citation); a.href = s.url; a.rel = 'noopener'; li.append(a); }
                else li.append(s.citation);
                ul.append(li);
            }
            box.append(ul);
        }
        box.append(link('返回曲目检索', returnUrl(), 'repertoire-back'));
    }

    function scoreNode(s) {
        const role = Core.SCORE_ROLES[s.role] || '';
        if (s.status === 'available') {
            const span = el('span');
            const a = el('a', s.row.title);
            a.href = Core.scoreUrl(s.public_id);
            span.append(a);
            const extra = [role, Core.pageLabel(s), s.row.voice_types, s.row.tonality, s.note].filter(Boolean).join(' · ');
            if (extra) span.append(el('span', ' · ' + extra, 'repertoire-note'));
            return span;
        }
        const text = {
            unverified: '谱件待核对',
            missing: '谱件暂不在架',
            mismatch: '谱件身份待核对',
        }[s.status];
        return el('span', text + (s.note ? ' · ' + s.note : ''), 'repertoire-note');
    }

    /* ---------- boot ---------- */
    async function boot() {
        initTheme();
        doc.addEventListener('click', event => {
            const a = event.target.closest('a[data-internal], a[data-mode], a[data-home-link]');
            if (!a || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            navigate(a.getAttribute('href'));
        });
        $('[data-home-search]').addEventListener('submit', event => {
            event.preventDefault();
            navigate(listUrl(new URLSearchParams(new FormData(event.currentTarget))));
        });
        const status = $('[data-status]');
        try {
            state.data = await loadData();
            const problems = Core.validate(state.data);
            if (problems.length) throw new Error(problems.join('\n'));
            rebuild();
        } catch (error) {
            console.error(error);
            status.textContent = '暂时无法加载曲目库，请刷新页面重试。';
            return;
        }
        root.addEventListener('popstate', () => render(false));
        render(false);
    }
    // Lists and tags need only the small repertoire dataset.
    async function verifyScores() {
        state.catalogState = 'checking';
        try {
            state.catalogRows = await loadCatalog();
            rebuild();
            state.catalogState = 'ready';
        } catch (error) {
            console.warn(error);
            state.catalogState = 'failed';
        }
        if (route().view === 'work') render(false);
    }
    root.RepertoirePage = {state};
    boot();
})(window);
