// 全局变量
let musicData = [];
let changeLog = [];
let filters = { category: 'all', composer: '', composerId: '', language: 'all', voice: '', search: '', favoritesOnly: false, submissionsOnly: false, tags: [], tagMode: 'all' };
let sortType = 'relevance';
let searchDocuments = new WeakMap();
let catalogState = 'loading'; // 'ready' once the list has arrived, 'failed' when it could not be read
let currentPage = 1;
const itemsPerPage = 15;
let currentLyricsId = null;
let currentPdfUrl = '';
let currentDetailId = null;
let currentDetailPublicId = null;
let publishedLyrics = null;
let publishedCatalog = null;
// Work tags from the vocal repertoire. The score list never waits for them.
let scoreRepertoire = null;
let scoreRepertoireState = 'idle';
let scoreTagOptions = [];
let currentTagMatches = null;

let favorites = loadStoredFavorites();
const BASE_PAGE_TITLE = document.title;
let detailHistoryChangeInProgress = false;
const DEFAULT_SCORE_STORAGE = Object.freeze({
    baseUrl: '',
    objectPrefix: 'scores',
    keyStrategy: 'catalog_filename'
});
let scoreStorage = { ...DEFAULT_SCORE_STORAGE };

function normalizeStoragePath(value) {
    const parts = String(value || '').replace(/\\/g, '/').split('/').filter(Boolean);
    if (!parts.length || parts.some(part => part === '.' || part === '..')) return '';
    return parts.join('/');
}

function configureScoreStorage(config) {
    const candidate = config && typeof config === 'object' ? config : {};
    const keyStrategy = ['catalog_filename', 'public_id_sharded'].includes(candidate.keyStrategy)
        ? candidate.keyStrategy
        : DEFAULT_SCORE_STORAGE.keyStrategy;
    const objectPrefix = normalizeStoragePath(candidate.objectPrefix) || DEFAULT_SCORE_STORAGE.objectPrefix;
    const baseUrl = String(candidate.baseUrl || '').trim().replace(/\/+$/, '');
    if (baseUrl && /^[a-z][a-z\d+.-]*:/i.test(baseUrl) && !/^https?:/i.test(baseUrl)) {
        throw new Error('乐谱存储 baseUrl 只允许 HTTP(S) 地址或相对路径');
    }
    scoreStorage = { baseUrl, objectPrefix, keyStrategy };
}

async function loadSiteConfig() {
    const response = await fetch('site-config.json', { cache: 'no-store' });
    if (!response.ok) throw new Error('暂时无法读取网站配置，请稍后刷新重试');
    const config = await response.json();
    configureScoreStorage(config.scoreStorage);
    return config;
}

function scoreStorageKeyFor(item) {
    const explicitKey = normalizeStoragePath(item.storage_key);
    if (explicitKey) return explicitKey;

    if (scoreStorage.keyStrategy === 'public_id_sharded') {
        const publicId = String(item.public_id || '').toLowerCase();
        if (/^[0-9a-f-]{36}$/.test(publicId)) {
            return `${scoreStorage.objectPrefix}/${publicId.slice(0, 2)}/${publicId}.pdf`;
        }
    }

    const filename = normalizeStoragePath(item.filename);
    return filename ? `${scoreStorage.objectPrefix}/${filename}` : '';
}

function buildScoreUrl(item) {
    const storageKey = scoreStorageKeyFor(item);
    if (!storageKey) return '';
    const encodedKey = storageKey.split('/').map(part => encodeURIComponent(part)).join('/');
    return scoreStorage.baseUrl ? `${scoreStorage.baseUrl}/${encodedKey}` : encodedKey;
}

function buildScorePreviewUrl(item) {
    const scoreUrl = buildScoreUrl(item);
    if (!scoreUrl) return '';
    const previewUrl = new URL(scoreUrl, document.baseURI);
    // Keep previews off immutable PDF responses cached before R2 CORS was enabled.
    previewUrl.searchParams.set('preview', 'cors-1');
    previewUrl.hash = 'view=FitH';
    return previewUrl.href;
}

function loadStoredFavorites() {
    try {
        const stored = JSON.parse(localStorage.getItem('favorites') || '[]');
        return new Set(Array.isArray(stored) ? stored.map(String) : []);
    } catch (error) {
        console.warn('收藏数据已损坏，已自动重置。', error);
        localStorage.removeItem('favorites');
        return new Set();
    }
}

function getStableId(item) {
    return String(item.public_id || item.id);
}

function persistFavorites() {
    localStorage.setItem('favorites', JSON.stringify([...favorites]));
}

function migrateLegacyFavorites() {
    const migrated = new Set();
    favorites.forEach(storedId => {
        const directMatch = musicData.find(item => getStableId(item) === storedId);
        const legacyMatch = musicData.find(item => String(item.id) === storedId);
        const match = directMatch || legacyMatch;
        if (match) migrated.add(getStableId(match));
    });
    favorites = migrated;
    persistFavorites();
}

function escapeHtml(value) {
    return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

let composerIndex;
let composerDirectory = new Map();
let composerCredits = new Map();

function initComposerDirectory(data) {
    searchDocuments = new WeakMap();
    composerIndex = window.ComposerIndex.build(data);
    composerDirectory = composerIndex.directory;
    composerCredits = composerIndex.credits;
}

function exactComposer(value) {
    return composerIndex?.exactComposer(value) ?? null;
}

function composerIdsFor(raw) {
    return composerIndex?.idsFor(raw) ?? [];
}

function composerDisplayName(raw) {
    return (composerCredits.get(String(raw || '')) || [{ text: raw }]).map(c => c.person?.name || c.text).join('');
}

function composerSearchText(composer) {
    return [composer, ...composerIdsFor(composer).map(id => composerDirectory.get(id).searchText), window.SearchAliases?.composerNames?.(composer) || ''].join(' ');
}

function composerUrlFor(id) {
    const url = new URL(window.location.href);
    url.searchParams.delete('score');
    url.searchParams.delete('view');
    url.searchParams.set('composer', id);
    url.hash = 'mainContentArea';
    return url;
}

function renderComposerLinks(raw) {
    return (composerCredits.get(String(raw || '')) || [{ text: raw }]).map(credit => {
        if (!credit.person) return escapeHtml(credit.text);
        const { id, name } = credit.person;
        return `<a class="composer-link" href="${escapeHtml(composerUrlFor(id).href)}" data-composer-id="${escapeHtml(id)}" aria-label="查看 ${escapeHtml(name)} 的所有作品" title="查看该作曲家的所有作品">${escapeHtml(name)}</a>`;
    }).join('');
}

function libraryPageTitle() {
    if (filters.submissionsOnly) return `用户投稿 | ${BASE_PAGE_TITLE}`;
    const composer = composerDirectory.get(filters.composerId);
    return composer ? `${composer.name} 的作品 | ${BASE_PAGE_TITLE}` : BASE_PAGE_TITLE;
}

function libraryViewSnapshot() {
    return { filters: { ...filters, tags: [...filters.tags] }, currentPage, sortType };
}

function saveLibraryViewToHistory(url = window.location.href) {
    window.history.replaceState({ ...window.history.state, libraryView: libraryViewSnapshot() }, '', url);
}

function parseTagParams(search) {
    if (window.ScoreRepertoire) return window.ScoreRepertoire.parseTagState(search);
    // A missing optional script must not turn a filtered deep link into the full catalogue.
    const params = new URLSearchParams(search || '');
    const tags = [...new Set(params.getAll('tags').flatMap(value => value.split(',')).map(value => value.trim()).filter(Boolean))];
    return { tags, tagMode: params.get('tag_mode') === 'any' ? 'any' : 'all' };
}

function writeTagParams(url) {
    if (window.ScoreRepertoire) return window.ScoreRepertoire.writeTagState(url, filters.tags, filters.tagMode);
    if (filters.tags.length) url.searchParams.set('tags', filters.tags.join(','));
    else url.searchParams.delete('tags');
    if (filters.tags.length && filters.tagMode === 'any') url.searchParams.set('tag_mode', 'any');
    else url.searchParams.delete('tag_mode');
    return url;
}

function restoreLibraryView(view, chosen = {}) {
    clearNonSearchFilters();
    filters.submissionsOnly = new URL(window.location.href).searchParams.get('view') === 'submissions';
    filters.search = '';
    document.getElementById('searchInput').value = '';
    if (view?.filters) {
        filters = { ...filters, ...view.filters };
        filters.tags = Array.isArray(filters.tags) ? filters.tags.map(String) : [];
        filters.tagMode = filters.tagMode === 'any' ? 'any' : 'all';
        currentPage = Math.max(1, Number(view.currentPage) || 1);
        sortType = view.sortType || 'relevance';
    } else {
        const route = new URL(window.location.href).searchParams.get('composer');
        if (route) {
            const composer = exactComposer(route);
            filters.composerId = composer?.id || route;
            filters.composer = composer?.name || route;
        }
        Object.assign(filters, parseTagParams(window.location.search));
    }
    if (Object.keys(chosen).length) {
        Object.assign(filters, chosen);
        currentPage = 1;
    }
    syncTagPicker();
    document.getElementById('searchInput').value = filters.search;
    document.getElementById('composerInput').value = filters.composer;
    document.getElementById('voiceInput').value = filters.voice;
    document.getElementById('languageSelect').value = filters.language;
    document.getElementById('sortSelect').value = sortType;
    document.querySelectorAll('.category-group button').forEach(button => button.classList.toggle('active-cat', button.querySelector('.count-badge')?.dataset.cat === filters.category));
}

function navigateToComposer(id) {
    const composer = composerDirectory.get(id);
    if (!composer) return;
    saveLibraryViewToHistory();
    const target = composerUrlFor(id);
    window.history.pushState({}, '', target);
    restoreLibraryView();
    ['readerModal', 'detailModal'].forEach(modalId => {
        const element = document.getElementById(modalId);
        if (element) bootstrap.Modal.getInstance(element)?.hide();
    });
    applyFilters();
    document.getElementById('mainContentArea').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

window.navigateLibraryView = function(view, event) {
    if (event) {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button > 0) return;
        event.preventDefault();
    }
    saveLibraryViewToHistory();
    const target = new URL(window.location.href);
    target.searchParams.delete('score');
    target.searchParams.delete('composer');
    target.searchParams.delete('tags');
    target.searchParams.delete('tag_mode');
    if (view === 'submissions') target.searchParams.set('view', 'submissions');
    else target.searchParams.delete('view');
    target.hash = 'mainContentArea';
    window.history.pushState({}, '', target);
    restoreLibraryView();
    ['readerModal', 'detailModal'].forEach(id => bootstrap.Modal.getInstance(document.getElementById(id))?.hide());
    applyFilters();
    const scrollToList = () => document.getElementById('mainContentArea').scrollIntoView({ behavior: 'smooth', block: 'start' });
    const navbar = document.getElementById('navbarContent');
    const collapse = bootstrap.Collapse?.getInstance(navbar);
    if (collapse && navbar.classList.contains('show')) {
        navbar.addEventListener('hidden.bs.collapse', scrollToList, { once: true });
        collapse.hide();
    } else scrollToList();
}

const categoryMap = { 
    '歌剧咏叹调': 'bg-opera', 
    '歌剧重唱': 'bg-opera-ens',
    '宗教声乐作品': 'bg-oratorio', 
    '音乐会咏叹调/世俗康塔塔': 'bg-solo',
    '艺术歌曲': 'bg-artsong', 
    '艺术歌曲重唱': 'bg-artsong-ens',
    '音乐剧选段': 'bg-musical',
    '音乐剧重唱': 'bg-musical-ens',
    '独唱片段/选段': 'bg-solo',
    '合唱作品': 'bg-choral', 
    '声乐套曲': 'bg-cycle', 
    '乐谱书': 'bg-book', 
    '乐谱书/曲集': 'bg-book',
    '器乐独奏': 'bg-inst-solo', 
    '器乐分谱': 'bg-inst-parts',
    '室内乐': 'bg-chamber', 
    '歌剧总谱': 'bg-score-opera', 
    '管弦乐/交响曲': 'bg-score-orch', 
    '协奏曲总谱': 'bg-score-con', 
    '宗教声乐作品总谱': 'bg-score-sac',
    '其他': 'bg-other'
};

// 初始化
window.addEventListener('load', () => {
    initTheme(); // 初始化主题
    initDetailNavigation();
    loadData();
    document.getElementById('searchInput').addEventListener('keydown', (e) => { if(e.key === 'Enter') performSearch(); });
    document.addEventListener('click', event => {
        const link = event.target.closest('a[data-composer-id]');
        if (!link || event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        navigateToComposer(link.dataset.composerId);
    });
    document.addEventListener('click', event => {
        const tag = event.target.closest('button[data-score-tag]');
        if (tag) { addTagFilter(tag.dataset.scoreTag); return; }
        const chip = event.target.closest('button[data-filter-key]');
        if (chip) { removeActiveFilter(chip.dataset.filterKey); return; }
        const suggested = event.target.closest('button[data-suggested-search]');
        if (suggested) {
            document.getElementById('searchInput').value = suggested.dataset.suggestedSearch;
            performSearch();
            return;
        }
        const more = event.target.closest('button[data-open-score]');
        if (more) openDetail(more.dataset.openScore);
    });
    initTagPicker();
});

function initTheme() {
    const savedTheme = localStorage.getItem('theme');
    const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    
    if (savedTheme === 'dark' || (!savedTheme && prefersDark)) {
        document.documentElement.setAttribute('data-theme', 'dark');
        updateThemeIcon(true);
    }
}

window.toggleTheme = function() {
    const currentTheme = document.documentElement.getAttribute('data-theme');
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
    
    document.documentElement.setAttribute('data-theme', newTheme);
    localStorage.setItem('theme', newTheme);
    updateThemeIcon(newTheme === 'dark');
}

function updateThemeIcon(isDark) {
    const btn = document.getElementById('themeToggleBtn');
    if (btn) {
        btn.innerHTML = isDark ? '☀️' : '🌙';
        const label = isDark ? '切换到浅色模式' : '切换到深色模式';
        btn.setAttribute('aria-label', label);
        btn.title = label;
    }
}

function updateFavoriteButtons(id) {
    const isFavorite = favorites.has(id);
    document.querySelectorAll('[data-favorite-id]').forEach(button => {
        if (button.dataset.favoriteId !== id) return;
        const icon = button.querySelector('[data-favorite-icon]');
        const copy = button.querySelector('[data-favorite-copy]');
        if (icon) icon.textContent = isFavorite ? '❤️' : '🤍';
        if (copy) copy.textContent = isFavorite ? '已收藏' : '收藏';
        button.classList.toggle('text-danger', isFavorite);
        button.classList.toggle('text-muted', !isFavorite);
        button.setAttribute('aria-pressed', String(isFavorite));
        const title = button.dataset.favoriteTitle || '这份乐谱';
        button.setAttribute('aria-label', `${isFavorite ? '取消收藏' : '收藏'} ${title}`);
        button.title = isFavorite ? '取消收藏' : '收藏';
    });
}

window.toggleFavorite = function(id, event) {
    if (event) event.stopPropagation();
    id = String(id);
    
    if (favorites.has(id)) {
        favorites.delete(id);
    } else {
        favorites.add(id);
    }
    persistFavorites();
    
    // 如果当前正在查看收藏夹，移除后需要刷新列表
    if (filters.favoritesOnly) {
        applyFilters();
    } else {
        // 否则只更新同一乐谱的所有按钮状态（避免整页重绘）
        updateFavoriteButtons(id);
    }
}

window.showFavorites = function() {
    navigateLibraryView('all');
    filters.favoritesOnly = true;
    document.getElementById('listTitle').innerText = '❤️ 我的收藏';
    document.getElementById('mainContentArea').scrollIntoView({ behavior: 'smooth' });
    applyFilters();
}

// The list has not arrived, so an empty result says nothing about what the library holds.
function isCatalogMissing() { return catalogState !== 'ready' && !musicData.length; }

// What the visitor already asked for while the list was still on its way.
function choicesMadeWhileWaiting() {
    return Object.fromEntries(['search', 'category', 'composer', 'voice', 'favoritesOnly']
        .filter(key => filters[key] && filters[key] !== 'all').map(key => [key, filters[key]]));
}

function renderCatalogMissing() {
    const failed = catalogState === 'failed';
    const wanted = filters.search ? `“${escapeHtml(filters.search)}”` : '';
    document.getElementById('mainTableBody').innerHTML = '';
    document.getElementById('mobileScoreList').innerHTML = '';
    document.getElementById('paginationNav').style.display = 'none';
    document.getElementById('filteredCount').innerText = failed ? '未加载' : '正在加载…';
    const noResult = document.getElementById('noResult');
    noResult.style.display = 'block';
    noResult.innerHTML = failed
        ? `<div class="fs-1 mb-3">📡</div><h4 class="font-serif">乐谱目录没有加载成功</h4><p>${wanted ? `所以还不能搜索${wanted}，这不代表没有收录。` : '可能是网络不稳定。'}</p><button type="button" class="btn btn-warning rounded-pill px-4 fw-bold" onclick="loadData()">${wanted ? '重新加载并搜索' : '重新加载'}</button>`
        : `<div class="fs-1 mb-3">⏳</div><h4 class="font-serif">正在加载乐谱目录…</h4><p>${wanted ? `加载完成后会自动搜索${wanted}，无需再次输入。` : '加载完成后会自动显示结果。'}</p>`;
}

async function loadData() {
    const listSection = document.getElementById('recentList');
    const retrying = catalogState === 'failed';
    catalogState = 'loading';
    if (retrying && isCatalogMissing()) renderCatalogMissing();
    listSection.innerHTML = '<div class="alert alert-light w-100 text-center font-serif">正在加载数据...</div>';

    try {
        const config = await loadSiteConfig();
        const published = await WebsiteCatalog.load(config, { parts: ['scores', 'logs'] });
        publishedCatalog = published;
        window.ScoreComments?.configure(config.scoreComments, published?.commentScoreIds);
        if (published) {
            musicData = published.scores;
            changeLog = published.logs;
            publishedLyrics = published.lyrics || published.loadLyrics;
        } else {
            const [dataRes, logRes] = await Promise.all([
                fetch('data.json', { cache: 'no-cache' }),
                fetch('logs.json', { cache: 'no-cache' })
            ]);
            if (!dataRes.ok) throw new Error('无法加载乐谱数据');
            musicData = await dataRes.json();
            if (logRes.ok) changeLog = await logRes.json();
            publishedLyrics = null;
        }

        // Requested after the list, so a slow connection reaches search first.
        const repertoireRequest = requestScoreRepertoire();
        initComposerDirectory(musicData);
        catalogState = 'ready';
        migrateLegacyFavorites();
        initStatsAndDropdowns(); 
        renderRecent(); 
        const searchBox = document.getElementById('searchInput');
        const typing = searchBox === document.activeElement ? searchBox.value : '';
        restoreLibraryView(window.history.state?.libraryView, choicesMadeWhileWaiting());
        if (typing) searchBox.value = typing;
        applyFilters();
        openDetailFromUrl();
        connectScoreRepertoire(repertoireRequest);
        connectSearchText(published);

    } catch (error) {
        console.error(error);
        listSection.innerHTML = `<div class="alert alert-danger w-100 text-center">数据加载失败: ${escapeHtml(error.message)}<br><button type="button" class="btn btn-sm btn-outline-danger mt-2" onclick="loadData()">重新加载</button></div>`;
        document.querySelectorAll('.count-badge').forEach(badge => { badge.innerText = '–'; });
        document.getElementById('filteredCount').innerText = '未加载';
        if (catalogState !== 'ready') {
            catalogState = 'failed';
            if (isCatalogMissing()) renderCatalogMissing();
        }
    }
}

// Poets, roles and editions become searchable a moment after the list itself.
async function connectSearchText(published) {
    if (!published?.loadSearchText) return;
    try {
        await published.loadSearchText();
    } catch (error) {
        console.warn('乐谱说明暂时无法参与搜索，曲名和作曲家搜索不受影响。', error);
        return;
    }
    searchDocuments = new WeakMap();
    if (filters.search) applyFilters();
}

/* ---------- work tags (vocal repertoire) ---------- */

function requestScoreRepertoire() {
    let request;
    if (!window.ScoreRepertoire || !window.RepertoireCore) {
        scoreRepertoireState = 'failed';
        request = Promise.reject(new Error('曲目库脚本未加载'));
    } else {
        scoreRepertoireState = 'loading';
        request = window.ScoreRepertoire.loadData('repertoire/data/');
    }
    // Awaited later; if the score catalogue fails first, nobody awaits it.
    request.catch(() => {});
    return request;
}

// Uses the catalogue this page already loaded; a failure leaves the score library as it was.
async function connectScoreRepertoire(request) {
    try {
        const data = await request;
        scoreRepertoire = window.ScoreRepertoire.build(data, musicData, composerIdsFor);
        scoreRepertoireState = 'ready';
    } catch (error) {
        console.warn('作品标签暂时无法加载，乐谱检索不受影响。', error);
        scoreRepertoire = null;
        scoreRepertoireState = 'failed';
    }
    renderTagPicker();
    applyFilters();
    if (currentDetailId) renderDetailRepertoire(currentDetailPublicId);
}

function scoreLinksFor(id) {
    return scoreRepertoireState === 'ready' ? window.ScoreRepertoire.linksFor(scoreRepertoire, id) : [];
}

function workTitleText(work) {
    const zh = work.title_zh && work.title_zh !== work.title_original ? `（${work.title_zh}）` : '';
    return work.title_original + zh;
}

function workDetailUrl(work) {
    return `repertoire/index.html?${new URLSearchParams({ work: work.id })}`;
}

function tagLabelFor(id) {
    return scoreRepertoire ? window.ScoreRepertoire.tagLabel(scoreRepertoire, id) : '';
}

// Tags of one or more works, core first; each tag once.
function mergedTagLinks(works) {
    const merged = new Map();
    for (const work of works) for (const link of work.tagLinks) {
        const known = merged.get(link.tag_id);
        if (!known || (known.weight !== 'core' && link.weight === 'core')) merged.set(link.tag_id, link);
    }
    return [...merged.values()].sort((a, b) => (a.weight === 'core' ? 0 : 1) - (b.weight === 'core' ? 0 : 1));
}

function renderTagButton(link) {
    const tag = scoreRepertoire.index.tags.get(link.tag_id);
    const selected = filters.tags.includes(tag.id);
    const weight = link.weight === 'core' ? '核心' : '次要';
    const title = `${tag.name_zh} · ${tag.name_en} · ${weight}标签${link.context ? ` · ${link.context}` : ''} · ${selected ? '移除此筛选' : '筛选带此标签的乐谱'}`;
    return `<li><button type="button" class="score-tag${link.weight === 'core' ? '' : ' secondary'}${selected ? ' is-selected' : ''}" data-score-tag="${escapeHtml(tag.id)}" aria-pressed="${selected}" title="${escapeHtml(title)}">${escapeHtml(tag.name_zh)}</button></li>`;
}

function renderWorkLinks(links) {
    return links.map(link => `<a href="${escapeHtml(workDetailUrl(link.work))}">${escapeHtml(workTitleText(link.work))}</a>`).join('、');
}

function renderListTags(item) {
    const id = item.public_id;
    const links = scoreLinksFor(id);
    if (!links.length) return '';
    const own = links.filter(link => link.role !== 'contained');
    const contained = links.filter(link => link.role === 'contained');
    let html = '';
    if (own.length) {
        const tagLinks = mergedTagLinks(own.map(link => link.work));
        const shown = tagLinks.slice(0, 4);
        const more = tagLinks.length - shown.length;
        const work = own[0].work;
        html += `<ul class="score-tags" aria-label="作品标签">${shown.map(renderTagButton).join('')}${more > 0 ? `<li><button type="button" class="score-tag-more" data-open-score="${escapeHtml(id)}" aria-label="另有 ${more} 个标签，查看详情">另有 ${more} 个</button></li>` : ''}
            <li><a class="score-work-link" href="${escapeHtml(workDetailUrl(work))}" aria-label="曲目详情 · ${escapeHtml(workTitleText(work))}">曲目详情 →</a></li></ul>`;
    }
    if (contained.length) {
        const matched = (currentTagMatches?.get(id) || []).filter(link => link.role === 'contained');
        const visible = filters.tags.length ? matched : contained;
        if (visible.length) html += `<p class="score-contained">${matched.length ? '收录的匹配曲目' : '收录曲目'}：${renderWorkLinks(visible)}</p>`;
    }
    return `<div class="score-work-tags">${html}</div>`;
}

function renderWorkBlock(link, showTitle) {
    const work = link.work;
    const tagLinks = mergedTagLinks([work]);
    const notes = tagLinks.filter(tagLink => tagLink.context).map(tagLink =>
        `<li><strong>${escapeHtml(tagLabelFor(tagLink.tag_id))}</strong>：${escapeHtml(tagLink.context)}</li>`).join('');
    const details = [link.version?.label ? `本谱：${link.version.label}` : '', window.RepertoireCore.pageLabel(link)].filter(Boolean).join(' · ');
    return `<div class="score-work-block">
        ${showTitle ? `<p class="score-work-title">${escapeHtml(workTitleText(work))}</p>` : ''}
        ${details ? `<p class="score-work-meta">${escapeHtml(details)}</p>` : ''}
        ${tagLinks.length ? `<ul class="score-tags">${tagLinks.map(renderTagButton).join('')}</ul>` : ''}
        ${notes ? `<ul class="score-tag-notes">${notes}</ul>` : ''}
        <a class="score-work-link" href="${escapeHtml(workDetailUrl(work))}">曲目详情 →</a>
    </div>`;
}

function renderDetailRepertoire(id) {
    const box = document.getElementById('mRepertoire');
    if (!box) return;
    const links = scoreLinksFor(id);
    if (!links.length) {
        box.innerHTML = '';
        box.hidden = true;
        return;
    }
    const own = links.filter(link => link.role !== 'contained');
    const contained = links.filter(link => link.role === 'contained');
    box.innerHTML = `${own.length ? `<h6 class="score-repertoire-heading">作品标签</h6>${own.map(link => renderWorkBlock(link, own.length > 1)).join('')}` : ''}
        ${contained.length ? `<h6 class="score-repertoire-heading">收录曲目</h6>${contained.map(link => renderWorkBlock(link, true)).join('')}` : ''}`;
    box.hidden = false;
}

function tagFilterLabel(id) {
    const name = tagLabelFor(id);
    if (name) return name;
    return scoreRepertoireState === 'ready' ? `未知标签 ${id}` : id;
}

function addTagFilter(id) {
    if (!id) return;
    const tags = filters.tags.includes(id) ? filters.tags.filter(tag => tag !== id) : [...filters.tags, id];
    changeTagSelection(tags, filters.tagMode, true);
}

function changeTagSelection(tags, mode, scroll = false) {
    const modalElement = document.getElementById('detailModal');
    const fromDetail = Boolean(currentDetailId) && modalElement?.classList.contains('show');
    // Save the view being left before changing it, so Back restores it exactly.
    if (!fromDetail) saveLibraryViewToHistory();
    filters.tags = tags;
    filters.tagMode = mode;
    currentPage = 1;
    const target = writeTagParams(new URL(window.location.href));
    target.searchParams.delete('score');
    if (scroll) target.hash = 'mainContentArea';
    const state = { libraryView: libraryViewSnapshot() };
    if (fromDetail) {
        // Replace the detail entry, so Back returns to the list it was opened from rather than reopening it.
        window.history.replaceState(state, '', target);
        detailHistoryChangeInProgress = true;
        bootstrap.Modal.getOrCreateInstance(modalElement).hide();
    } else {
        window.history.pushState(state, '', target);
    }
    syncTagPicker();
    applyFilters();
    if (scroll) document.getElementById('mainContentArea').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function initTagPicker() {
    const groups = document.getElementById('scoreTagGroups');
    if (!groups) return;
    groups.addEventListener('change', event => {
        const box = event.target.closest('input[data-tag-option]');
        if (!box) return;
        const tags = box.checked ? [...new Set([...filters.tags, box.value])] : filters.tags.filter(id => id !== box.value);
        changeTagSelection(tags, filters.tagMode);
    });
    document.querySelectorAll('input[name="scoreTagMode"]').forEach(input => input.addEventListener('change', () => {
        const mode = input.value === 'any' ? 'any' : 'all';
        if (filters.tags.length) changeTagSelection(filters.tags, mode);
        else filters.tagMode = mode;
    }));
    document.getElementById('scoreTagSearch')?.addEventListener('input', filterTagPicker);
}

function renderTagPicker() {
    const groups = document.getElementById('scoreTagGroups');
    const note = document.getElementById('scoreTagNote');
    const tools = document.getElementById('scoreTagTools');
    if (!groups || !note) return;
    if (scoreRepertoireState !== 'ready') {
        scoreTagOptions = [];
        note.textContent = scoreRepertoireState === 'failed'
            ? '作品标签暂时无法加载，乐谱检索和打开不受影响。请稍后刷新重试。' : '正在加载作品标签…';
        if (tools) tools.hidden = true;
        groups.innerHTML = '';
        syncTagPicker();
        return;
    }
    note.textContent = `目前已关联 ${scoreRepertoire.workCount} 首作品、${scoreRepertoire.scoreCount} 份乐谱。标签旁的数字为全库关联谱件数。`;
    if (tools) tools.hidden = false;
    scoreTagOptions = window.ScoreRepertoire.tagOptions(scoreRepertoire);
    groups.innerHTML = scoreTagOptions.map(group => `
        <fieldset class="score-tag-group" data-tag-group="${escapeHtml(group.category.id)}">
            <legend>${escapeHtml(group.category.name_zh)}</legend>
            ${group.tags.map(tag => `<label class="score-tag-option${tag.depth ? ` depth-${Math.min(tag.depth, 2)}` : ''}" data-tag-search="${escapeHtml(tag.id)}">
                <input type="checkbox" class="form-check-input" value="${escapeHtml(tag.id)}" data-tag-option aria-label="${escapeHtml(tag.label)} · ${escapeHtml(tag.label_en)} · ${tag.count} 份乐谱">
                <span class="score-tag-option-name">${escapeHtml(tag.label)}</span> <span class="score-tag-option-en">${escapeHtml(tag.label_en)}</span>
                <span class="score-tag-count" aria-label="${tag.count} 份乐谱">${tag.count}</span>
            </label>`).join('')}
        </fieldset>`).join('') + '<p class="score-tag-empty small text-muted" hidden>没有匹配的标签。</p>';
    syncTagPicker();
    filterTagPicker();
}

// Searching the picker only hides options; ticked tags stay ticked.
function filterTagPicker() {
    const query = document.getElementById('scoreTagSearch')?.value || '';
    const matching = new Set();
    for (const {category, tags} of scoreTagOptions) {
        for (const tag of tags) {
            if (!query || window.ScoreRepertoire.tagMatchesQuery(tag, category, query)) matching.add(tag.id);
        }
    }
    let visible = 0;
    document.querySelectorAll('.score-tag-group').forEach(group => {
        let shown = 0;
        group.querySelectorAll('[data-tag-search]').forEach(option => {
            const hit = matching.has(option.dataset.tagSearch);
            option.hidden = !hit;
            if (hit) shown += 1;
        });
        group.hidden = !shown;
        visible += shown;
    });
    const empty = document.querySelector('.score-tag-empty');
    if (empty) empty.hidden = visible > 0;
}

function syncTagPicker() {
    document.querySelectorAll('input[data-tag-option]').forEach(box => { box.checked = filters.tags.includes(box.value); });
    document.querySelectorAll('input[name="scoreTagMode"]').forEach(input => { input.checked = input.value === filters.tagMode; });
    const summary = document.getElementById('scoreTagSummary');
    if (summary) summary.textContent = filters.tags.length ? `已选 ${filters.tags.length} 个 · ${filters.tagMode === 'any' ? '任意匹配' : '全部匹配'}` : '';
}

function clearTagSearch() {
    const field = document.getElementById('scoreTagSearch');
    if (field?.value) {
        field.value = '';
        filterTagPicker();
    }
}

function syncTagUrl() {
    const url = new URL(window.location.href);
    const before = url.href;
    writeTagParams(url);
    if (url.href !== before || filters.tags.length || window.history.state?.libraryView) saveLibraryViewToHistory(url);
}

// 繁体字按简体检索，只影响匹配，不改变显示。
function normalizeStr(str) {
    if (!str) return "";
    const plain = str.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    return window.SearchAliases?.simplify?.(plain) ?? plain;
}
// 折叠复制粘贴带来的空白、全角字符和标点，保留重音不敏感匹配。
function normalizeSearch(value) {
    return normalizeStr(String(value || '').normalize('NFKC'))
        .replace(/[\u200b-\u200d\ufeff]/g, '')
        .replace(/[’‘'\x22“”]/g, '')
        .replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
}

function withinOneEdit(a, b) {
    if (Math.abs(a.length - b.length) > 1) return false;
    let i = 0, j = 0, edits = 0;
    while (i < a.length && j < b.length) {
        if (a[i] === b[j]) { i++; j++; continue; }
        if (++edits > 1) return false;
        if (a.length >= b.length) i++;
        if (b.length >= a.length) j++;
    }
    return edits + (i < a.length || j < b.length ? 1 : 0) <= 1;
}

// 同义声部只影响检索和显示，保留目录中的原始著录。
function normalizeVoiceType(value) {
    return String(value || '').normalize('NFKC').trim()
        .replace(/\bcoloratura\s*\/\s*花腔女高音/gi, '花腔女高音')
        .replace(/\blyric coloratura\b/gi, '抒情花腔女高音')
        .replace(/\bbass[\s-]*baritone\b(?:\s*\/\s*低男中音)?/gi, '低男中音')
        .replace(/\bmezzo[\s-]*soprano\b(?:\s*\/\s*次女高音)?|\bmezzo\b|次女高音/gi, '女中音')
        .replace(/\bsoprano\b(?:\s*\/\s*女高音)?/gi, '女高音')
        .replace(/\bcontralto\b(?:\s*\/\s*女低音)?/gi, '女低音')
        .replace(/\btenor\b(?:\s*\/\s*男高音)?/gi, '男高音')
        .replace(/\bbaritone\b(?:\s*\/\s*男中音)?/gi, '男中音')
        .replace(/\bbass\b(?:\s*\/\s*男低音)?/gi, '男低音')
        .replace(/\blyric\s+(?=[男女])/gi, '抒情')
        .replace(/\bbuffo\s+(?=[男女])/gi, '喜剧')
        .replace(/\s*\/\s*/g, '／').replace(/\s+/g, ' ');
}

function matchesVoiceType(value, query) {
    const voice = normalizeStr(normalizeVoiceType(value));
    const needle = normalizeStr(normalizeVoiceType(query));
    if (!needle) return true;
    // 高/中/低声部不能互相替代；低男中音也保留独立入口。
    if (needle === '男中音') return /(^|[^低])男中音/.test(voice);
    return voice.includes(needle);
}

function catalogReferences(value) {
    const references = [];
    const pattern = /\b(op(?:us)?|bwv|kv|hwv|woo|anh|rv|k|d|s)\s*\.?\s*(\d+[a-z]?)(?![\p{L}\p{N}])/gu;
    const text = normalizeStr(String(value || '').normalize('NFKC'));
    for (const match of text.matchAll(pattern)) {
        const scheme = match[1] === 'opus' ? 'op' : match[1] === 'kv' ? 'k' : match[1];
        references.push({ key: `${scheme}:${match[2].replace(/^0+(?=\d)/, '')}`, text: match[0] });
    }
    return references;
}

function compileSearchQuery(query) {
    let remainder = normalizeStr(String(query || '').normalize('NFKC'));
    const references = catalogReferences(remainder);
    references.forEach(reference => { remainder = remainder.replace(reference.text, ' '); });
    const text = normalizeSearch(normalizeVoiceType(remainder).replace(/\b(no|nr)\.?\s*(\d+)/g, 'no $2'));
    return { references, text, tokens: text.split(' ').filter(Boolean) };
}

// “德语”与“德文”、“汉语”与“中文”都能找到。
function languageSearchText(language) {
    const name = String(language || '');
    return [name, name.replace(/语/g, '文'), /汉语/.test(name) ? '中文' : ''].join(' ');
}

let commonNamesFor;
function searchDocumentFor(item) {
    if (searchDocuments.has(item)) return searchDocuments.get(item);
    if (!commonNamesFor) commonNamesFor = window.SearchAliases?.create(normalizeSearch) || (() => '');
    const titleMetadata = item.bilingual_title || {};
    const titleAliases = [titleMetadata.source_title, ...(titleMetadata.aliases_original || []), ...(titleMetadata.aliases_zh || []), commonNamesFor(item)].filter(Boolean).join(' ');
    const fields = [item.title, item.work, composerSearchText(item.composer), normalizeVoiceType(item.voice_types), item.search_text ?? item.description, titleAliases, languageSearchText(item.language), item.category, window.SearchAliases?.workNames?.(item)]
        .map(value => normalizeSearch(normalizeVoiceType(String(value || '').replace(/https?:\/\/[^\s；;，。<>]+/g, ''))));
    const document = {
        fields,
        words: fields.map(field => field.split(' ')),
        compact: fields.map(field => field.replace(/ /g, '')),
        pinyin: window.SearchAliases?.pinyinFor(composerSearchText(item.composer)) || new Set(),
        references: new Set(catalogReferences(`${item.title || ''} ${item.work || ''}`).map(reference => reference.key))
    };
    searchDocuments.set(item, document);
    return document;
}

// 作曲家中文名与作品名连写，例如“舒伯特冬之旅”“舒伯特的冬之旅”“冬之旅舒伯特”。
function composerRunOnScore(document, token, weights) {
    if (token.length < 4 || /\d/.test(token)) return 0;
    let best = 0;
    for (const name of document.words[2]) {
        if (name.length < 2 || !/^\p{Script=Han}+$/u.test(name)) continue;
        const rests = [];
        if (token.startsWith(name)) rests.push(token.slice(name.length).replace(/^的/, ''));
        if (token.endsWith(name)) rests.push(token.slice(0, -name.length));
        for (const rest of rests) {
            if (rest.length < 2) continue;
            document.fields.forEach((field, index) => {
                if (index !== 2 && field.includes(rest)) best = Math.max(best, weights[index]);
            });
        }
    }
    return best;
}

let composerNameWords = { source: null, words: new Set() };
function getComposerNameWords() {
    if (composerNameWords.source !== musicData) {
        const names = [...new Set(musicData.map(item => item.composer))].flatMap(name => normalizeSearch(composerSearchText(name)).split(' '));
        composerNameWords = { source: musicData, words: new Set(names.filter(word => /^\p{Script=Han}{2,}$/u.test(word))) };
    }
    return composerNameWords.words;
}

// “巴赫”本身是一位作曲家，名字里碰巧含这两个字的奥芬巴赫不算；不成名字的片段照旧。
function composerNameMatches(document, text) {
    if (!document.fields[2].includes(text)) return false;
    return !getComposerNameWords().has(text) || document.words[2].some(word => word.startsWith(text));
}

const SEARCH_WEIGHTS = [80, 60, 50, 30, 8, 55, 10, 10, 55]; // 与 searchDocumentFor 的 fields 一一对应
const NOTES_FIELD = 4;

// 只在全站没有正常结果时使用：把连写的词切成同一份乐谱上都有的几段，或按拼音找作品名。
function looseTokenScore(document, token) {
    const names = document.fields.filter((field, index) => index !== NOTES_FIELD);
    if (/^[a-z]{4,}$/.test(token)) {
        if (!document.chineseNames) document.chineseNames = names.flatMap(field => field.split(/[^\p{Script=Han}]+/u)).filter(name => name.length > 1);
        return document.chineseNames.some(name => window.SearchAliases?.pinyinStarts?.(name, token)) ? 40 : 0;
    }
    if (token.length < 4 || token.length > 24 || !/^\p{Script=Han}+$/u.test(token)) return 0;
    const reachable = [true];
    for (let end = 1; end <= token.length; end++) {
        reachable[end] = token[end - 1] === '的' && reachable[end - 1];
        for (let start = 0; !reachable[end] && start <= end - 2; start++) {
            reachable[end] = reachable[start] && names.some(field => field.includes(token.slice(start, end)));
        }
    }
    return reachable[token.length] ? 40 : 0;
}

function searchScore(item, query, loose = false) {
    const compiled = typeof query === 'string' ? compileSearchQuery(query) : query;
    if (!compiled.tokens.length && !compiled.references.length) return 0;
    const document = searchDocumentFor(item);
    // 作品号只从标题及所属作品读取，页码、来源编号和出版说明不能命中。
    if (!compiled.references.every(reference => document.references.has(reference.key))) return 0;
    if (!compiled.tokens.length) return 600;
    const weights = SEARCH_WEIGHTS;
    let score = compiled.references.length ? 600 : 0;
    for (const token of compiled.tokens) {
        let tokenScore = 0;
        document.fields.forEach((field, index) => {
            const exact = /\d/.test(token) ? document.words[index].includes(token)
                : index === 2 ? composerNameMatches(document, token) : field.includes(token);
            if (exact) tokenScore = Math.max(tokenScore, weights[index]);
        });
        if (!tokenScore && document.pinyin.has(token)) tokenScore = weights[2];
        if (!tokenScore) tokenScore = composerRunOnScore(document, token, weights);
        if (!tokenScore && loose) tokenScore = looseTokenScore(document, token);
        if (!tokenScore && token.length >= 5 && !/\d/.test(token)) {
            document.words.forEach((words, index) => {
                if (words.some(word => withinOneEdit(token, word))) tokenScore = Math.max(tokenScore, weights[index] / 4);
            });
        }
        if (!tokenScore) {
            // 保留省音与连写检索，例如 Dagl'immortali / Dagli immortali。
            const joined = compiled.text.replace(/ /g, '');
            if (document.pinyin.has(joined)) return score + weights[2];
            if (loose && joined !== token && looseTokenScore(document, joined)) return score + 40;
            const index = document.compact.findIndex(field => field.includes(joined));
            if (joined.length >= 5 && !/\d/.test(joined) && index >= 0) return score + weights[index];
            // 放宽那一遍不必重做：全站正常查找已经试过。
            if (!loose && joined.length >= 8 && !/\d/.test(joined)) {
                for (let fieldIndex = 0; fieldIndex < 2; fieldIndex++) {
                    const field = document.compact[fieldIndex];
                    for (let start = 0; start < field.length; start++) {
                        if (field[start] !== joined[0] && field[start] !== joined[1] && field[start + 1] !== joined[0]) continue;
                        for (const size of [joined.length - 1, joined.length, joined.length + 1]) {
                            if (start + size <= field.length && withinOneEdit(joined, field.slice(start, start + size))) return score + weights[fieldIndex] / 4;
                        }
                    }
                }
            }
            return 0;
        }
        score += tokenScore;
    }
    if (!/\d/.test(compiled.text)) {
        const phraseBonuses = [400, 250, 200, 80, 20, 160, 0, 0, 160];
        document.fields.forEach((field, index) => {
            if (field === compiled.text) score += phraseBonuses[index] * 2;
            else if (index === 2 ? composerNameMatches(document, compiled.text) : field.includes(compiled.text)) score += phraseBonuses[index];
        });
    }
    return score;
}

function matchesSearch(item, query) { return searchScore(item, query) > 0; }

// 先按正常规则查整个目录，一份都没有时才放宽。outcome 为 'exact'、'near' 或 'none'，不受其他筛选影响。
let lastSearch = { outcome: 'exact' };
function searchCatalog(text) {
    if (lastSearch.text === text && lastSearch.source === musicData && lastSearch.documents === searchDocuments) return lastSearch;
    const query = compileSearchQuery(text);
    const scoresFor = loose => {
        const scores = new Map();
        musicData.forEach(item => {
            const score = searchScore(item, query, loose);
            if (score > 0) scores.set(item, score);
        });
        return scores;
    };
    let scores = scoresFor(false);
    let outcome = 'exact';
    if (!scores.size) {
        scores = scoresFor(true);
        outcome = scores.size ? 'near' : 'none';
    }
    lastSearch = { text, source: musicData, documents: searchDocuments, scores, outcome };
    return lastSearch;
}

// 目录里出现过的中文人名、作品名和曲名，及其份数。
let searchVocabulary = { source: null, words: new Map() };
function getSearchVocabulary() {
    if (searchVocabulary.source === musicData) return searchVocabulary.words;
    const words = new Map();
    for (const item of musicData) {
        const document = searchDocumentFor(item);
        const shown = [...document.words[0], ...document.words[1], ...normalizeSearch(item.composer).split(' ')];
        const own = new Set(shown.filter(word => word.length >= 2 && word.length <= 12 && /^\p{Script=Han}+$/u.test(word)));
        own.forEach(word => words.set(word, (words.get(word) || 0) + 1));
    }
    searchVocabulary = { source: musicData, words };
    return words;
}

// 搜不到时，找读音相同或只差一个字的名字；每个建议都确实能搜到乐谱。
function suggestSearches(query) {
    const closest = token => {
        const found = [];
        getSearchVocabulary().forEach((count, word) => {
            const sameSound = Boolean(window.SearchAliases?.soundsAlike?.(token, word));
            const oneWrong = token.length >= 3 && withinOneEdit(token, word) && (token.length >= 4 || word.length === token.length);
            // “费加洛”读音与“费加罗的婚礼”开头相同。
            const sameStart = token.length >= 3 && word.length > token.length && Boolean(window.SearchAliases?.soundsAlike?.(token, word.slice(0, token.length)));
            if (sameSound || oneWrong || sameStart) found.push({ word, count, sameSound, whole: sameSound || oneWrong });
        });
        const whole = found.filter(entry => entry.whole);
        return (whole.length ? whole : found).sort((a, b) => b.sameSound - a.sameSound || b.count - a.count).slice(0, 3).map(entry => entry.word);
    };
    const options = query.tokens.map(token => {
        if (!/^\p{Script=Han}{2,12}$/u.test(token)) return [token];
        const alone = compileSearchQuery(token);
        if (musicData.some(item => searchScore(item, alone) > 0)) return [token];
        const words = closest(token);
        return words.length ? words : [token];
    });
    const changed = options.reduce((lists, words) => lists.flatMap(list => words.map(word => [...list, word])), [[]]).slice(0, 9);
    const original = query.tokens.join(' ');
    return changed.map(list => list.join(' ')).filter(text => text !== original)
        .map(text => [...query.references.map(reference => reference.text.trim()), text].join(' '))
        .filter(text => { const compiled = compileSearchQuery(text); return musicData.some(item => searchScore(item, compiled) > 0); }).slice(0, 3);
}

function renderSearchSuggestions() {
    if (lastSearch.outcome !== 'none') return '';
    const suggestions = suggestSearches(compileSearchQuery(filters.search));
    if (!suggestions.length) return '';
    return `<p class="mb-2">您是不是想找：</p><div class="d-flex justify-content-center flex-wrap gap-2 mb-4">${suggestions.map(text => `<button type="button" class="btn btn-warning rounded-pill px-4 fw-bold" data-suggested-search="${escapeHtml(text)}">${escapeHtml(text)}</button>`).join('')}</div>`;
}

function renderTranslationBadge(item) {
    return item.bilingual_title?.translation_status === 'provisional'
        ? '<span class="badge translation-badge" title="中文标题为暂译，可在详情中查看原文参考">暂译</span>' : '';
}

function scoreSubmitterName(item) {
    return typeof item.submitter_name === 'string' ? item.submitter_name.trim() : '';
}

function renderSubmitterCredit(item) {
    const name = scoreSubmitterName(item);
    return name ? `<div class="score-submitter small text-muted text-break mt-1">投稿：${escapeHtml(name)}</div>` : '';
}

function renderTitleMetadata(item) {
    const metadata = item.bilingual_title;
    if (!metadata) return '';
    const provisional = metadata.translation_status === 'provisional';
    const status = provisional ? '中文标题为暂译，欢迎提出更合适的译法。'
        : metadata.translation_status === 'legacy' ? '沿用本站已有中文译名。' : '采用可查证的中文译名用例；译法可能不止一种。';
    const sources = (metadata.translation_sources || []).map(source => {
        try {
            const url = new URL(source.url);
            if (!['https:', 'http:'].includes(url.protocol)) return '';
            return `<li><a href="${escapeHtml(url.href)}" target="_blank" rel="noopener noreferrer">${escapeHtml(source.label)}</a>${source.access_note ? `<p class="mb-0 text-muted">${escapeHtml(source.access_note)}</p>` : ''}</li>`;
        } catch { return ''; }
    }).filter(Boolean).join('');
    const aliases = [...(metadata.aliases_original || []), ...(metadata.aliases_zh || [])].map(escapeHtml).join('、');
    return `<details class="title-metadata mb-3 small"><summary>标题与译名依据</summary>
        <p class="mt-2 mb-2">${status}</p>
        ${aliases ? `<p class="mb-2">其他检索写法：${aliases}</p>` : ''}
        ${sources ? `<p class="mb-1 fw-bold">${provisional ? '原文语义参考' : '译名参考'}</p><ul class="ps-3 mb-2">${sources}</ul>` : ''}
        <p class="mb-0 text-muted">整理前标题：${escapeHtml(metadata.source_title || '')}</p></details>`;
}

function compareByDateDesc(a, b) {
    const dateCompare = String(b.date || '').localeCompare(String(a.date || ''));
    return dateCompare || Number(b.id) - Number(a.id);
}
function compareByDateAsc(a, b) {
    const dateCompare = String(a.date || '').localeCompare(String(b.date || ''));
    return dateCompare || Number(a.id) - Number(b.id);
}
function performSearch() {
    filters.search = document.getElementById('searchInput').value.trim();
    currentPage = 1;
    if (filters.search) document.getElementById('mainContentArea').scrollIntoView({ behavior: 'smooth' });
    applyFilters();
}

function initStatsAndDropdowns() {
    document.getElementById('statTotal').innerText = musicData.length;
    const composers = [...composerDirectory.values()].map(c => c.name).sort((a, b) => a.localeCompare(b));
    const languages = [...new Set(musicData.map(m => m.language).filter(l => l && l !== '无歌词'))].sort();
    const voiceTypes = [...new Set(musicData.map(m => normalizeVoiceType(m.voice_types)).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'zh-CN'));
    document.getElementById('statComposer').innerText = composers.length;
    
    const composerDataList = document.getElementById('composerOptions');
    composerDataList.replaceChildren(...composers.map(value => new Option('', value)));
    
    const langSelect = document.getElementById('languageSelect'); 
    // 保留第一个option
    langSelect.replaceChildren(new Option('演唱语言', 'all'));
    languages.forEach(value => langSelect.add(new Option(value, value)));
    
    const voiceDataList = document.getElementById('voiceOptions'); 
    const commonVoices = ['女高音', '女中音', '女低音', '男高音', '男中音', '低男中音', '男低音'];
    const voiceOptions = [...new Set([...commonVoices.filter(voice => musicData.some(item => matchesVoiceType(item.voice_types, voice))), ...voiceTypes])];
    voiceDataList.replaceChildren(...voiceOptions.map(value => new Option('', value)));
    
    document.querySelectorAll('.count-badge').forEach(badge => { const cat = badge.getAttribute('data-cat'); const count = musicData.filter(m => m.category === cat).length; badge.innerText = count; if(count === 0) badge.classList.add('opacity-25'); });
}

function renderRecent() {
    const recentContainer = document.getElementById('recentList');
    if (!recentContainer) return;

    const recentItems = [...musicData].sort(compareByDateDesc).slice(0, 6);

    let html = '';
    recentItems.forEach(item => {
        let badgeClass = getCategoryClass(item.category);
        const stableId = getStableId(item);
        const isFav = favorites.has(stableId);
        const favIcon = isFav ? '❤️' : '🤍';
        const favClass = isFav ? 'text-danger' : 'text-muted';

        html += `
        <div class="col">
            <article class="card h-100 shadow-sm hover-card border-0">
                <div class="card-body">
                    <div class="d-flex justify-content-between align-items-start mb-2">
                        <span class="badge ${badgeClass}">${escapeHtml(item.category)}</span>
                        <small class="text-muted" style="font-size: 0.75rem;">${escapeHtml(item.date || '')}</small>
                    </div>
                    <h6 class="card-title mb-1${item.bilingual_title ? '' : ' text-truncate'}" title="${escapeHtml(item.title)}"><button type="button" class="score-title score-title-button fw-bold text-dark" onclick="openDetail('${stableId}')">${escapeHtml(item.title)}</button> ${renderTranslationBadge(item)}</h6>
                    <div class="text-secondary small mb-2 text-truncate" title="${escapeHtml(composerDisplayName(item.composer))}">${renderComposerLinks(item.composer)}</div>
                    ${item.work ? `<div class="small text-muted fst-italic text-truncate" title="${escapeHtml(item.work)}">选自: ${escapeHtml(item.work)}</div>` : ''}
                    ${renderSubmitterCredit(item)}
                </div>
                <div class="card-footer bg-white border-0 d-flex justify-content-between align-items-center">
                    <button class="btn btn-sm btn-link text-decoration-none p-0 ${favClass}" data-favorite-id="${stableId}" data-favorite-title="${escapeHtml(item.title)}" onclick="toggleFavorite('${stableId}', event)" title="${isFav ? '取消收藏' : '收藏'}" aria-label="${isFav ? '取消收藏' : '收藏'} ${escapeHtml(item.title)}" aria-pressed="${isFav}"><span data-favorite-icon aria-hidden="true">${favIcon}</span></button>
                    <div class="d-flex align-items-center gap-2"><span class="badge bg-light text-secondary border">${escapeHtml(item.language || '-')}</span><button type="button" class="btn btn-sm btn-outline-primary rounded-pill px-3" onclick="openDetail('${stableId}')">查看详情</button></div>
                </div>
            </article>
        </div>
        `;
    });

    recentContainer.innerHTML = html;
}

function getActiveFilterDescriptors() {
    const activeFilters = [];
    if (filters.favoritesOnly) activeFilters.push({ key: 'favorites', label: '仅看收藏' });
    if (filters.category !== 'all') activeFilters.push({ key: 'category', label: `分类：${filters.category}` });
    if (filters.composer.trim()) activeFilters.push({ key: 'composer', label: `作曲家：${filters.composer.trim()}` });
    if (filters.language !== 'all') activeFilters.push({ key: 'language', label: `语言：${filters.language}` });
    if (filters.voice.trim()) activeFilters.push({ key: 'voice', label: `编制：${filters.voice.trim()}` });
    const tagPrefix = filters.tags.length > 1 && filters.tagMode === 'any' ? '作品标签（任一）' : '作品标签';
    filters.tags.forEach(id => activeFilters.push({ key: `tag:${id}`, label: `${tagPrefix}：${tagFilterLabel(id)}` }));
    return activeFilters;
}

function renderActiveFilters() {
    const activeFilters = getActiveFilterDescriptors();
    const bar = document.getElementById('activeFiltersBar');
    const list = document.getElementById('activeFiltersList');
    const resetButton = document.getElementById('filterResetBtn');

    bar.hidden = activeFilters.length === 0;
    list.innerHTML = activeFilters.map(filter => `
        <button type="button" class="active-filter-chip" data-filter-key="${escapeHtml(filter.key)}" aria-label="移除${escapeHtml(filter.label)}筛选">
            <span>${escapeHtml(filter.label)}</span><span class="filter-chip-remove" aria-hidden="true">×</span>
        </button>
    `).join('');

    if (activeFilters.length > 0) {
        resetButton.disabled = false;
        resetButton.classList.add('is-active');
        resetButton.innerText = `清除筛选（${activeFilters.length}）`;
    } else if (filters.search) {
        resetButton.disabled = false;
        resetButton.classList.remove('is-active');
        resetButton.innerText = '清除搜索';
    } else {
        resetButton.disabled = true;
        resetButton.classList.remove('is-active');
        resetButton.innerText = '暂无筛选';
    }
}

function updateListTitle() {
    const listTitle = document.getElementById('listTitle');
    const viewLinks = document.getElementById('composerViewLinks');
    if (viewLinks) {
        viewLinks.hidden = !filters.composerId;
        document.getElementById('composerLiteratureLink').href = `literature.html?composer=${encodeURIComponent(filters.composerId)}#literatureResults`;
    }
    const submissionNotice = document.getElementById('submissionViewNotice');
    if (submissionNotice) submissionNotice.hidden = !filters.submissionsOnly;
    for (const [id, active] of [['libraryNav', !filters.submissionsOnly && !filters.favoritesOnly], ['submissionsNav', filters.submissionsOnly]]) {
        const link = document.getElementById(id);
        if (link) {
            link.classList.toggle('active', active);
            if (active) link.setAttribute('aria-current', 'page');
            else link.removeAttribute('aria-current');
        }
    }
    if (filters.submissionsOnly) {
        listTitle.innerText = filters.search ? `用户投稿 · “${filters.search}” 的搜索结果` : '🤝 用户投稿';
    } else if (filters.favoritesOnly) {
        listTitle.innerText = '❤️ 我的收藏';
    } else if (filters.search) {
        listTitle.innerText = lastSearch.outcome === 'near' ? `🔍 “${filters.search}” 的相近结果` : `🔍 “${filters.search}” 的搜索结果`;
    } else if (filters.composerId) {
        listTitle.innerText = `👤 ${composerDirectory.get(filters.composerId)?.name || filters.composer} 的作品`;
    } else if (filters.category !== 'all') {
        listTitle.innerText = `📂 ${filters.category}`;
    } else {
        listTitle.innerText = '📚 乐谱目录';
    }
}

function clearNonSearchFilters() {
    filters.category = 'all';
    filters.composer = '';
    filters.composerId = '';
    filters.language = 'all';
    filters.voice = '';
    filters.favoritesOnly = false;
    filters.tags = [];
    filters.tagMode = 'all';
    currentPage = 1;

    document.getElementById('composerInput').value = '';
    document.getElementById('languageSelect').value = 'all';
    document.getElementById('voiceInput').value = '';
    document.querySelectorAll('.category-group button').forEach(button => button.classList.remove('active-cat'));
    syncTagPicker();
}

window.clearFiltersAndRetry = function() {
    clearNonSearchFilters();
    clearTagSearch();
    applyFilters();
    document.getElementById('mainContentArea').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

window.handleFilterReset = function() {
    if (getActiveFilterDescriptors().length > 0) {
        clearFiltersAndRetry();
    } else {
        resetFilters();
    }
}

window.removeActiveFilter = function(key) {
    if (key === 'favorites') filters.favoritesOnly = false;
    if (key === 'category') {
        filters.category = 'all';
        document.querySelectorAll('.category-group button').forEach(button => button.classList.remove('active-cat'));
    }
    if (key === 'composer') document.getElementById('composerInput').value = '';
    if (key === 'language') document.getElementById('languageSelect').value = 'all';
    if (key === 'voice') document.getElementById('voiceInput').value = '';
    if (key === 'tags:all') return changeTagSelection([], 'all');
    if (String(key).startsWith('tag:')) {
        const id = String(key).slice(4);
        return changeTagSelection(filters.tags.filter(tag => tag !== id), filters.tagMode);
    }
    currentPage = 1;
    applyFilters();
}

function applyFilters() {
    if (isCatalogMissing()) {
        // Keep the choice and leave the address alone; loadData applies both when the list arrives.
        filters.composer = document.getElementById('composerInput').value;
        filters.voice = document.getElementById('voiceInput').value;
        renderCatalogMissing();
        return;
    }
    const previousInputs = [filters.composer, filters.language, filters.voice, sortType];
    filters.composer = document.getElementById('composerInput').value; 
    const selectedComposer = exactComposer(filters.composer);
    const currentName = composerDirectory.get(filters.composerId)?.name || filters.composerId;
    if (selectedComposer) filters.composerId = selectedComposer.id;
    else if (filters.composer !== currentName) filters.composerId = '';
    const url = new URL(window.location.href);
    if (url.searchParams.has('composer') && url.searchParams.get('composer') !== filters.composerId) {
        if (filters.composerId) url.searchParams.set('composer', filters.composerId);
        else url.searchParams.delete('composer');
        window.history.replaceState(window.history.state, '', url);
    }
    filters.language = document.getElementById('languageSelect').value;
    filters.voice = document.getElementById('voiceInput').value; 
    sortType = document.getElementById('sortSelect').value;
    if ([filters.composer, filters.language, filters.voice, sortType].some((value, index) => value !== previousInputs[index])) currentPage = 1;
    
    let result = filters.submissionsOnly ? musicData.filter(item => scoreSubmitterName(item)) : musicData;
    let relevance = new Map();
    
    // 0. 收藏夹过滤
    if (filters.favoritesOnly) {
        result = result.filter(item => favorites.has(getStableId(item)));
    }

    // 搜索规则随网站发布，不依赖外部组件是否加载成功。
    if (filters.search) {
        relevance = searchCatalog(filters.search).scores;
        result = result.filter(item => relevance.has(item));
    }

    // 2. 应用其他过滤器 (精确匹配)
    const searchComposer = normalizeStr(filters.composer);
    
    result = result.filter(item => {
        let composerKeywords = normalizeStr(composerSearchText(item.composer));

        return (filters.category === 'all' || item.category === filters.category) && 
               (filters.language === 'all' || item.language === filters.language) && 
               (filters.composerId ? composerIdsFor(item.composer).includes(filters.composerId) : (filters.composer === '' || (composerKeywords.includes(searchComposer) &&
                   (!getComposerNameWords().has(searchComposer) || composerNameMatches(searchDocumentFor(item), searchComposer))))) &&
               matchesVoiceType(item.voice_types, filters.voice);
    });

    // Work tags: judged per work, then one result per score. While tags are loading or failed, nothing matches.
    currentTagMatches = null;
    if (filters.tags.length) {
        if (scoreRepertoireState === 'ready') {
            const tagged = window.ScoreRepertoire.filterScores(scoreRepertoire, result, filters.tags, filters.tagMode);
            result = tagged.items;
            currentTagMatches = tagged.matches;
        } else {
            result = [];
        }
    }
    result.sort((a, b) => {
        if (sortType === 'relevance') return (relevance.get(b) || 0) - (relevance.get(a) || 0) || compareByDateDesc(a, b);
        if (sortType === 'date_desc') return compareByDateDesc(a, b);
        if (sortType === 'date_asc') return compareByDateAsc(a, b);
        if (sortType === 'title_asc') return a.title.localeCompare(b.title); 
        if (sortType === 'composer_asc') return composerDisplayName(a.composer).localeCompare(composerDisplayName(b.composer));
        return 0;
    });

    renderActiveFilters();
    updateListTitle();
    if (!currentDetailId) document.title = libraryPageTitle();
    renderPaginationTable(result);
    syncTagUrl();
    document.getElementById('recentSection').style.display = (filters.submissionsOnly || filters.search || filters.favoritesOnly || filters.composer || filters.language !== 'all' || filters.voice || filters.category !== 'all' || filters.tags.length) ? 'none' : 'block';
}

function getCategoryClass(cat) { for (const key in categoryMap) { if (cat.includes(key)) return categoryMap[key]; } return 'bg-other'; }

function renderPaginationTable(data) {
    const total = data.length; const pages = Math.ceil(total / itemsPerPage);
    if (currentPage > pages && !(filters.tags.length && scoreRepertoireState === 'loading')) currentPage = pages || 1;
    if (currentPage < 1) currentPage = 1;
    const start = (currentPage - 1) * itemsPerPage; const pageData = data.slice(start, start + itemsPerPage);
    const tbody = document.getElementById('mainTableBody'); document.getElementById('filteredCount').innerText = total + ' 份乐谱资料';
    const mobileList = document.getElementById('mobileScoreList');
    
    const noResult = document.getElementById('noResult');
    const nav = document.getElementById('paginationNav');
    
    if (total === 0) { 
        tbody.innerHTML = '';
        mobileList.innerHTML = '';
        nav.style.display = 'none'; 
        noResult.style.display = 'block'; 
        
        const searchVal = document.getElementById('searchInput').value.trim();
        const activeFilters = getActiveFilterDescriptors();
        if (filters.tags.length && scoreRepertoireState !== 'ready') {
            noResult.innerHTML = scoreRepertoireState === 'failed'
                ? '<div class="fs-1 mb-3">🏷️</div><h4 class="font-serif">作品标签暂时无法加载</h4><p>当前链接带有作品标签条件，暂时无法判断哪些乐谱符合。其他检索不受影响。</p><button type="button" class="btn btn-warning rounded-pill px-4 fw-bold" data-filter-key="tags:all">移除作品标签条件</button>'
                : '<div class="fs-1 mb-3">🏷️</div><h4 class="font-serif">正在加载作品标签…</h4><p>加载完成后会显示符合标签条件的乐谱。</p>';
            return;
        }
        const activeFilterChips = activeFilters.map(filter => `<span class="active-filter-chip is-static">${escapeHtml(filter.label)}</span>`).join('');
        if (searchVal) {
            noResult.innerHTML = `
                <div class="fs-1 mb-3">🧐</div>
                <h4 class="font-serif mb-3">${activeFilters.length > 0 ? `当前筛选下没有找到“${escapeHtml(searchVal)}”` : (filters.submissionsOnly ? '用户投稿中暂无相关乐谱' : '本地暂无相关乐谱')}</h4>
                ${renderSearchSuggestions()}
                ${activeFilters.length > 0 ? `
                    <div class="no-result-filter-alert">
                        <p class="fw-bold mb-2">搜索仍受到以下 ${activeFilters.length} 个条件限制：</p>
                        <div class="active-filters-list mb-3">${activeFilterChips}</div>
                        <p class="small mb-3">清除这些条件后会保留当前关键词并立即重新搜索，无需再次输入。</p>
                        <button type="button" class="btn btn-warning rounded-pill px-4 fw-bold" onclick="clearFiltersAndRetry()">清除筛选并重新搜索</button>
                    </div>
                    <div class="no-result-divider"><span>清除后仍未找到？</span></div>
                ` : '<p class="text-muted mb-4">当前没有其他筛选条件，可以尝试前往以下数据库继续查找：</p>'}
                <p class="text-muted mb-4">您也可以去国际数据库搜索 "<strong>${escapeHtml(searchVal)}</strong>"：</p>
                <div class="d-flex justify-content-center flex-wrap gap-3" style="max-width: 800px; margin: 0 auto;">
                    <a href="https://imslp.org/index.php?title=Special:Search&fulltext=Search&search=${encodeURIComponent(searchVal)}" target="_blank" rel="noopener noreferrer" class="btn btn-outline-dark rounded-pill px-4 shadow-sm">🎼 搜 IMSLP</a>
                    <a href="https://www.google.com/search?q=site:kassiadatabase.com+${encodeURIComponent(searchVal)}" target="_blank" rel="noopener noreferrer" class="btn btn-outline-secondary rounded-pill px-4 shadow-sm">👩‍🎤 搜 Kassia</a>
                    <a href="https://www.google.com/search?q=site:songhelix.chpc.utah.edu+${encodeURIComponent(searchVal)}" target="_blank" rel="noopener noreferrer" class="btn btn-outline-warning rounded-pill px-4 shadow-sm">🧬 搜 SongHelix</a>
                    <a href="https://www.google.com/search?q=site:opera-arias.com+${encodeURIComponent(searchVal)}" target="_blank" rel="noopener noreferrer" class="btn btn-outline-danger rounded-pill px-4 shadow-sm">🎭 搜 Opera-Arias</a>
                    <a href="https://www.google.com/search?q=site:theoperadatabase.com+${encodeURIComponent(searchVal)}+filetype:pdf" target="_blank" rel="noopener noreferrer" class="btn btn-outline-info rounded-pill px-4 shadow-sm">📂 搜 Opera Database</a>
                    <a href="https://www.oxfordsong.org/search?q=${encodeURIComponent(searchVal)}" target="_blank" rel="noopener noreferrer" class="btn btn-outline-success rounded-pill px-4 shadow-sm">📜 搜 Oxford Song</a>
                    <a href="https://www.google.com/search?q=${encodeURIComponent(searchVal)}+filetype:pdf" target="_blank" rel="noopener noreferrer" class="btn btn-outline-primary rounded-pill px-4 shadow-sm">🔍 搜 Google (PDF)</a>
                </div>
                <p class="mt-4 small text-muted mb-3">💡 提示：使用作品原名搜索成功率更高</p>
                <div class="border-top pt-4 mt-4">
                    <p class="mb-3">站内暂未收录的乐谱，可能尚未整理上传，也可能暂不具备公开分享条件。</p>
                    <div class="d-flex justify-content-center flex-wrap gap-2">
                        <a href="contact.html" class="btn btn-primary rounded-pill px-4">💬 联系我求谱</a>
                        <button type="button" class="btn btn-link text-secondary" onclick="showUsageNotice()">了解收录与版权说明</button>
                    </div>
                </div>
            `;
        } else {
             if (filters.favoritesOnly) {
                 noResult.innerHTML = '<div class="fs-1 mb-3">❤️</div><h4 class="font-serif">您的收藏夹为空</h4><p>当前启用了“仅看收藏”。在列表中点击心形图标即可收藏，或返回查看完整乐谱目录。</p><button type="button" class="btn btn-primary rounded-pill px-4" onclick="clearFiltersAndRetry()">查看完整乐谱目录</button>';
             } else if (activeFilters.length > 0) {
                 noResult.innerHTML = `<div class="fs-1 mb-3">🧐</div><h4 class="font-serif">当前筛选下没有找到乐谱</h4><div class="no-result-filter-alert"><p class="fw-bold mb-2">仍在生效：</p><div class="active-filters-list mb-3">${activeFilterChips}</div><button type="button" class="btn btn-warning rounded-pill px-4 fw-bold" onclick="clearFiltersAndRetry()">清除全部筛选</button></div>`;
             } else if (filters.submissionsOnly) {
                 noResult.innerHTML = '<div class="fs-1 mb-3">🤝</div><h4 class="font-serif">暂无已收录的用户投稿</h4><p>投稿通过审核并收录后，会出现在这里。</p><a href="https://upload.maotong.me/" class="btn btn-primary rounded-pill px-4">分享你的乐谱</a>';
             } else {
                 noResult.innerHTML = '<div class="fs-1 mb-3">🧐</div><h4 class="font-serif">未找到相关乐谱</h4><p>它可能尚未收录，也可能暂不具备公开分享条件。</p><a href="contact.html" class="btn btn-primary rounded-pill px-4">💬 联系我求谱</a>';
             }
        }
        return; 
    }
    noResult.style.display = 'none'; nav.style.display = 'block';

    let html = '';
    let mobileHtml = '';
    pageData.forEach(item => {
        let badgeClass = getCategoryClass(item.category);
        let tonalityBadge = item.tonality ? `<span class="badge bg-light text-dark border ms-2" style="font-size:0.7rem; opacity: 0.7;">${escapeHtml(item.tonality)}</span>` : '';
        let voiceBadge = item.voice_types ? `<span class="badge bg-secondary ms-1" style="font-size:0.7rem; opacity: 0.8;">${escapeHtml(normalizeVoiceType(item.voice_types))}</span>` : '';
        let lyricIcon = item.has_lyrics ? `<span class="badge bg-info text-dark ms-1" style="font-size:0.6rem" title="包含歌词/剧本">📖</span>` : '';
        const redundantSubcategory = item.sub_category === item.category
            || (item.category === '艺术歌曲' && item.sub_category === '香颂');
        let subBadge = item.sub_category && !redundantSubcategory ? `<span class="badge bg-light text-secondary border ms-1" style="font-size:0.7rem;">${escapeHtml(item.sub_category)}</span>` : '';
        
        // Favorite Button Logic
        const stableId = getStableId(item);
        const isFav = favorites.has(stableId);
        const favIcon = isFav ? '❤️' : '🤍';
        const favClass = isFav ? 'text-danger' : 'text-muted';
        const tagsHtml = renderListTags(item);

        html += `<tr class="hover-row">
            <td class="ps-4">
                <div class="d-flex align-items-center">
                    <button class="btn btn-link p-0 me-3 fs-5 text-decoration-none ${favClass}" data-favorite-id="${stableId}" data-favorite-title="${escapeHtml(item.title)}" style="line-height:1;" onclick="toggleFavorite('${stableId}', event)" title="${isFav ? '取消收藏' : '收藏'}" aria-label="${isFav ? '取消收藏' : '收藏'} ${escapeHtml(item.title)}" aria-pressed="${isFav}"><span data-favorite-icon aria-hidden="true">${favIcon}</span></button>
                    <div>
                        <div><button type="button" class="score-title score-title-button fw-bold text-dark" onclick="openDetail('${stableId}')">${escapeHtml(item.title)}</button> ${renderTranslationBadge(item)} ${tonalityBadge} ${voiceBadge} ${lyricIcon}</div>
                        ${tagsHtml}
                        ${item.work ? `<small class="text-muted fst-italic">选自: ${escapeHtml(item.work)}</small>` : ''}
                        ${renderSubmitterCredit(item)}
                    </div>
                </div>
            </td>
            <td><span class="fw-medium text-secondary">${renderComposerLinks(item.composer)}</span></td>
            <td>${item.language ? `<span class="text-muted small">${escapeHtml(item.language)}</span>` : '-'}</td>
            <td><span class="badge badge-custom ${badgeClass}">${escapeHtml(item.category)}</span>${subBadge}</td>
            <td class="text-end pe-4"><button type="button" class="btn btn-sm btn-outline-primary rounded-pill px-3 shadow-sm" onclick="openDetail('${stableId}')" aria-label="查看 ${escapeHtml(item.title)} 的详情">查看</button></td>
        </tr>`;

        mobileHtml += `
            <article class="mobile-score-card">
                <div class="d-flex justify-content-between align-items-start gap-3 mb-2">
                    <span class="badge badge-custom ${badgeClass}">${escapeHtml(item.category)}</span>
                    <small class="text-muted text-nowrap">${escapeHtml(item.date || '')}</small>
                </div>
                <h3 class="h6 mb-2"><button type="button" class="score-title score-title-button fw-bold text-dark text-start" onclick="openDetail('${stableId}')">${escapeHtml(item.title)}</button></h3>
                ${tagsHtml}
                <p class="small text-secondary fw-medium mb-1">${renderComposerLinks(item.composer)}</p>
                ${item.work ? `<p class="small text-muted fst-italic mb-2">选自: ${escapeHtml(item.work)}</p>` : ''}
                ${renderSubmitterCredit(item)}
                <div class="d-flex flex-wrap gap-1 mb-3">${renderTranslationBadge(item)}${tonalityBadge}${voiceBadge}${lyricIcon}${subBadge}${item.language ? `<span class="badge bg-light text-secondary border">${escapeHtml(item.language)}</span>` : ''}</div>
                <div class="d-flex justify-content-between align-items-center border-top pt-3">
                    <button class="btn btn-sm btn-link text-decoration-none p-0 ${favClass}" data-favorite-id="${stableId}" data-favorite-title="${escapeHtml(item.title)}" onclick="toggleFavorite('${stableId}', event)" title="${isFav ? '取消收藏' : '收藏'}" aria-label="${isFav ? '取消收藏' : '收藏'} ${escapeHtml(item.title)}" aria-pressed="${isFav}"><span data-favorite-icon aria-hidden="true">${favIcon}</span><span class="ms-1" data-favorite-copy>${isFav ? '已收藏' : '收藏'}</span></button>
                    <button type="button" class="btn btn-sm btn-primary rounded-pill px-3" onclick="openDetail('${stableId}')">查看详情</button>
                </div>
            </article>`;
    });
    tbody.innerHTML = html;
    mobileList.innerHTML = mobileHtml;
    renderPaginationControls(pages);
}

window.resetFilters = () => {
    clearTagSearch();
    currentPage = 1; filters = { category: 'all', composer: '', composerId: '', language: 'all', voice: '', search: '', favoritesOnly: false, submissionsOnly: filters.submissionsOnly, tags: [], tagMode: 'all' };
    syncTagPicker();
    sortType = 'relevance'; document.getElementById('sortSelect').value = sortType;
    document.getElementById('searchInput').value = ''; document.getElementById('composerInput').value = ''; 
    document.getElementById('languageSelect').value = 'all'; document.getElementById('voiceInput').value = ''; 
    document.querySelectorAll('.category-group button').forEach(b => b.classList.remove('active-cat')); 
    document.getElementById('mainContentArea').scrollIntoView({ behavior: 'smooth' }); applyFilters(); 
};

function renderPaginationControls(pages) {
    const ul = document.getElementById('paginationUl');
    let html = '';
    
    // Previous Button
    html += `<li class="page-item ${currentPage === 1 ? 'disabled' : ''}">
        <button type="button" class="page-link border-0" onclick="changePage(${currentPage - 1})" aria-label="上一页" ${currentPage === 1 ? 'disabled' : ''}>&laquo;</button>
    </li>`;

    // Page Numbers (Smart display)
    const maxVisible = 5;
    let startPage = Math.max(1, currentPage - Math.floor(maxVisible / 2));
    let endPage = Math.min(pages, startPage + maxVisible - 1);

    if (endPage - startPage + 1 < maxVisible) {
        startPage = Math.max(1, endPage - maxVisible + 1);
    }

    if (startPage > 1) {
        html += `<li class="page-item"><button type="button" class="page-link border-0" onclick="changePage(1)" aria-label="第 1 页">1</button></li>`;
        if (startPage > 2) html += `<li class="page-item disabled"><span class="page-link border-0">...</span></li>`;
    }

    for (let i = startPage; i <= endPage; i++) {
        html += `<li class="page-item ${i === currentPage ? 'active' : ''}">
            <button type="button" class="page-link border-0 ${i === currentPage ? 'fw-bold shadow-sm' : ''}" onclick="changePage(${i})" aria-label="第 ${i} 页" ${i === currentPage ? 'aria-current="page"' : ''}>${i}</button>
        </li>`;
    }

    if (endPage < pages) {
        if (endPage < pages - 1) html += `<li class="page-item disabled"><span class="page-link border-0">...</span></li>`;
        html += `<li class="page-item"><button type="button" class="page-link border-0" onclick="changePage(${pages})" aria-label="第 ${pages} 页">${pages}</button></li>`;
    }

    // Next Button
    html += `<li class="page-item ${currentPage === pages ? 'disabled' : ''}">
        <button type="button" class="page-link border-0" onclick="changePage(${currentPage + 1})" aria-label="下一页" ${currentPage === pages ? 'disabled' : ''}>&raquo;</button>
    </li>`;

    ul.innerHTML = html;
}

window.changePage = function(page) {
    if (page < 1) return;
    currentPage = page;
    applyFilters();
    document.getElementById('mainContentArea').scrollIntoView({ behavior: 'smooth' });
}

function detailUrlFor(id) {
    const url = new URL(window.location.href);
    url.searchParams.set('score', id);
    return url;
}

let pdfPreviewGeneration = 0;

function clearPdfPreview() {
    pdfPreviewGeneration += 1;
    const preview = document.getElementById('mPreview');
    const mobilePreview = document.getElementById('mobilePdfPreview');
    const placeholder = document.getElementById('previewPlaceholder');
    try {
        preview.contentWindow.location.replace('about:blank');
    } catch (error) {
        preview.src = 'about:blank';
    }
    delete preview.dataset.loadedUrl;
    preview.style.display = 'none';
    mobilePreview.replaceChildren();
    mobilePreview.hidden = true;
    placeholder.style.display = 'flex';
}

const PDFJS_VERSION = '4.10.38';
let pdfJsPromise;

function shouldUseTouchPdfPreview() {
    return window.matchMedia('(pointer: coarse)').matches || window.innerWidth < 992;
}

async function getPdfJs() {
    if (!pdfJsPromise) {
        // Self-hosted: jsDelivr is unreliable from mainland China.
        const base = new URL(`js/vendor/pdfjs-${PDFJS_VERSION}/`, document.baseURI);
        pdfJsPromise = import(new URL('pdf.min.mjs', base).href)
            .then(pdfjs => {
                pdfjs.GlobalWorkerOptions.workerSrc = new URL('pdf.worker.min.mjs', base).href;
                return pdfjs;
            });
    }
    return pdfJsPromise;
}

async function loadTouchPdfPreview(url) {
    const generation = ++pdfPreviewGeneration;
    const viewer = document.getElementById('mobilePdfPreview');
    viewer.hidden = false;
    viewer.innerHTML = '<div class="mobile-pdf-loading">正在载入可滑动预览…</div>';

    try {
        const pdfjs = await getPdfJs();
        const pdf = await pdfjs.getDocument({ url }).promise;
        if (generation !== pdfPreviewGeneration) return;
        const pages = document.createDocumentFragment();
        const pageShells = [];

        for (let pageNumber = 1; pageNumber <= pdf.numPages; pageNumber += 1) {
            const page = await pdf.getPage(pageNumber);
            const naturalViewport = page.getViewport({ scale: 1 });
            const cssWidth = Math.max(280, viewer.clientWidth - 24);
            const cssScale = cssWidth / naturalViewport.width;
            const pixelRatio = Math.min(window.devicePixelRatio || 1, 1.5);
            const renderViewport = page.getViewport({ scale: cssScale * pixelRatio });
            const shell = document.createElement('div');
            shell.className = 'mobile-pdf-page-shell';
            shell.style.aspectRatio = `${renderViewport.width} / ${renderViewport.height}`;
            shell.setAttribute('aria-label', `第 ${pageNumber} 页，共 ${pdf.numPages} 页`);
            pages.appendChild(shell);
            pageShells.push({ shell, page, renderViewport });
        }

        viewer.replaceChildren(pages);
        if (generation !== pdfPreviewGeneration) return;
        const observer = new IntersectionObserver(entries => {
            if (generation !== pdfPreviewGeneration) {
                observer.disconnect();
                return;
            }
            entries.filter(entry => entry.isIntersecting).forEach(entry => {
                const record = pageShells.find(item => item.shell === entry.target);
                if (!record || record.shell.dataset.rendering) return;
                record.shell.dataset.rendering = 'true';
                const canvas = document.createElement('canvas');
                canvas.className = 'mobile-pdf-page';
                canvas.width = Math.ceil(record.renderViewport.width);
                canvas.height = Math.ceil(record.renderViewport.height);
                record.shell.appendChild(canvas);
                record.page.render({
                    canvasContext: canvas.getContext('2d'),
                    viewport: record.renderViewport
                }).promise.then(() => observer.unobserve(record.shell));
            });
        }, { root: viewer, rootMargin: '150% 0px' });
        pageShells.forEach(({ shell }) => observer.observe(shell));
        viewer.scrollTop = 0;
    } catch (error) {
        if (generation !== pdfPreviewGeneration) return;
        console.warn('可滑动 PDF 预览载入失败，改用浏览器内置预览。', error);
        viewer.hidden = true;
        const preview = document.getElementById('mPreview');
        preview.src = url;
        preview.style.display = 'block';
    }
}

function initDetailNavigation() {
    const modalElement = document.getElementById('detailModal');
    modalElement.addEventListener('hidden.bs.modal', () => {
        window.ScoreComments?.select(null);
        clearPdfPreview();
        currentPdfUrl = '';
        currentDetailId = null;
        currentDetailPublicId = null;
        currentLyricsId = null;
        document.title = libraryPageTitle();

        if (detailHistoryChangeInProgress) {
            detailHistoryChangeInProgress = false;
            return;
        }

        const url = new URL(window.location.href);
        if (url.searchParams.has('score')) {
            url.searchParams.delete('score');
            window.history.replaceState({ libraryView: libraryViewSnapshot() }, '', url);
        }
    });

    window.addEventListener('popstate', event => {
        if (!musicData.length) return;
        restoreLibraryView(event.state?.libraryView);
        applyFilters();
        const scoreId = new URL(window.location.href).searchParams.get('score');
        const isOpen = modalElement.classList.contains('show');
        if (scoreId) {
            openDetail(scoreId, { syncUrl: false });
        } else if (isOpen) {
            detailHistoryChangeInProgress = true;
            bootstrap.Modal.getOrCreateInstance(modalElement).hide();
        }
    });
}

function openDetailFromUrl() {
    const scoreId = new URL(window.location.href).searchParams.get('score');
    if (scoreId) openDetail(scoreId, { syncUrl: false });
}

window.loadPdfPreview = async function() {
    if (!currentPdfUrl) return;
    const preview = document.getElementById('mPreview');
    document.getElementById('previewPlaceholder').style.display = 'none';
    if (shouldUseTouchPdfPreview()) {
        preview.style.display = 'none';
        await loadTouchPdfPreview(currentPdfUrl);
        return;
    }
    try {
        preview.contentWindow.location.replace(currentPdfUrl);
    } catch (error) {
        preview.src = currentPdfUrl;
    }
    preview.dataset.loadedUrl = currentPdfUrl;
    preview.style.display = 'block';
}

window.copyDetailLink = async function() {
    if (!currentDetailId) return;
    const button = document.getElementById('btnShareDetail');
    const detailUrl = detailUrlFor(currentDetailId).toString();
    try {
        await navigator.clipboard.writeText(detailUrl);
        button.textContent = '✅ 链接已复制';
    } catch (error) {
        console.warn('无法复制详情链接。', error);
        const field = document.getElementById('detailLinkFallback');
        field.hidden = false;
        field.value = detailUrl;
        field.focus();
        field.select();
        button.textContent = '请长按下方链接复制';
    }
    window.setTimeout(() => { button.textContent = '🔗 复制详情链接'; }, 1800);
}

function renderDetailDescription(item) {
    document.getElementById('mDescription').innerText = item.description || '';
    document.getElementById('descCard').style.display = item.description ? 'block' : 'none';
}

window.openDetail = function(id, { syncUrl = true } = {}) {
    const stableId = String(id);
    const item = musicData.find(m => getStableId(m) === stableId || String(m.id) === stableId);
    if (!item) return;

    currentDetailId = getStableId(item);
    currentDetailPublicId = item.public_id;
    window.ScoreComments?.select(item);
    if (syncUrl) {
        saveLibraryViewToHistory();
        window.history.pushState({ scoreId: currentDetailId, libraryView: libraryViewSnapshot() }, '', detailUrlFor(currentDetailId));
    }
    document.title = `${item.title} | ${BASE_PAGE_TITLE}`;

    document.getElementById('mTitle').innerText = item.title;
    document.getElementById('mTitleStatus').innerHTML = renderTranslationBadge(item);
    document.getElementById('mTitleMetadata').innerHTML = renderTitleMetadata(item);
    renderDetailRepertoire(currentDetailPublicId);
    document.getElementById('mComposer').innerHTML = renderComposerLinks(item.composer);
    document.getElementById('mWork').innerText = item.work || "";
    document.getElementById('mLanguage').innerText = item.language || "-";
    document.getElementById('mCategory').innerText = item.category;
    document.getElementById('mSubCat').innerText = item.sub_category || "-";
    document.getElementById('mVoice').innerText = normalizeVoiceType(item.voice_types) || item.voice_count || "-";
    document.getElementById('mTonality').innerText = item.tonality || "-";
    document.getElementById('mDate').innerText = item.date || "-";
    const submitterRow = document.getElementById('mSubmitterRow');
    const submitterName = document.getElementById('mSubmitter');
    if (submitterRow && submitterName) {
        const name = scoreSubmitterName(item);
        submitterName.textContent = name;
        submitterRow.hidden = !name;
    }

    renderDetailDescription(item);
    if (publishedCatalog?.needsDetail?.(item)) {
        renderDetailDescription({ description: '正在读取说明…' });
        const detailId = currentDetailId;
        publishedCatalog.loadDetail(item).then(() => {
            if (currentDetailId !== detailId) return;
            document.getElementById('mTitleMetadata').innerHTML = renderTitleMetadata(item);
            renderDetailDescription(item);
        }, () => {
            if (currentDetailId === detailId) renderDetailDescription({ description: '说明暂时无法读取，请稍后重新打开这份乐谱。预览和下载不受影响。' });
        });
    }

    const dlBtn = document.getElementById('mDownload');
    const filename = String(item.filename || '');
    const pdfUrl = buildScoreUrl(item);
    dlBtn.href = pdfUrl;
    document.getElementById('wechatDownloadHelp').hidden = !/MicroMessenger/i.test(navigator.userAgent);
    document.getElementById('detailLinkFallback').hidden = true;
    dlBtn.download = `${item.title || 'score'}.pdf`;
    document.getElementById('mOpenPdf').href = pdfUrl;
    document.getElementById('btnShareDetail').textContent = '🔗 复制详情链接';

    const previewStatus = document.getElementById('previewStatus');
    const previewHelp = document.getElementById('previewHelp');
    const previewActions = document.getElementById('previewActions');
    clearPdfPreview();
    if (filename.toLowerCase().endsWith('.pdf')) {
         currentPdfUrl = buildScorePreviewUrl(item);
         previewStatus.innerText = 'PDF 预览尚未加载';
         previewHelp.innerText = '为节省流量，只有点击按钮后才会载入乐谱。';
         previewActions.style.display = 'flex';
    } else {
         currentPdfUrl = '';
         previewStatus.innerText = '暂无可用预览';
         previewHelp.innerText = '这份资料目前不能在浏览器中预览。';
         previewActions.style.display = 'none';
    }

    currentLyricsId = item.id;
    const lyricBtn = document.getElementById('btnReadLyrics');
    if (item.has_lyrics) {
        lyricBtn.style.display = 'block';
    } else {
        lyricBtn.style.display = 'none';
    }

    const modal = bootstrap.Modal.getOrCreateInstance(document.getElementById('detailModal'));
    modal.show();
}

window.filterCategory = function(cat, btn) {
    filters.category = cat;
    currentPage = 1;
    document.querySelectorAll('.category-group button').forEach(b => b.classList.remove('active-cat'));
    if (btn) btn.classList.add('active-cat');
    document.getElementById('mainContentArea').scrollIntoView({ behavior: 'smooth' });
    applyFilters();
}

window.showLogModal = function() {
    const modalBody = document.getElementById('logBody');
    if (changeLog.length === 0) {
        modalBody.innerHTML = '<p class="text-muted text-center">暂无更新记录。</p>';
    } else {
        let html = '<div class="list-group list-group-flush">';
        changeLog.slice(0, 50).forEach(log => {
            let icon = '🔧';
            let color = 'text-muted';
            if (log.type === 'add') { icon = '✨'; color = 'text-success'; }
            else if (log.type === 'update') { icon = '📝'; color = 'text-primary'; }
            
            html += `
            <div class="list-group-item px-0">
                <div class="d-flex w-100 justify-content-between">
                    <small class="${color} fw-bold">${icon} ${escapeHtml(String(log.type || '').toUpperCase())}</small>
                    <small class="text-muted">${escapeHtml(log.date)}</small>
                </div>
                <p class="mb-1 small">${escapeHtml(log.msg)}</p>
            </div>`;
        });
        html += '</div>';
        modalBody.innerHTML = html;
    }
    const modal = new bootstrap.Modal(document.getElementById('logModal'));
    modal.show();
}

window.showSponsorModal = function() {
    const modal = new bootstrap.Modal(document.getElementById('sponsorModal'));
    modal.show();
}

window.showUsageNotice = function() {
    const modal = bootstrap.Modal.getOrCreateInstance(document.getElementById('usageNoticeModal'));
    modal.show();
}

window.openLyricsReader = async function() {
    if (!currentLyricsId) return;
    
    const transText = document.getElementById('readerTransText');
    const origText = document.getElementById('readerOriginalText');
    
    transText.innerHTML = '<div class="text-center mt-5"><div class="spinner-border text-secondary"></div></div>';
    origText.innerHTML = '<div class="text-center mt-5"><div class="spinner-border text-secondary"></div></div>';
    
    const modal = new bootstrap.Modal(document.getElementById('readerModal'));
    modal.show();
    
    try {
        let data;
        if (publishedLyrics !== null) {
            if (typeof publishedLyrics === 'function') publishedLyrics = await publishedLyrics();
            data = publishedLyrics[String(currentLyricsId)];
            if (!data) throw new Error('Lyrics not found');
        } else {
            const res = await fetch(`lyrics/${encodeURIComponent(currentLyricsId)}.json`, { cache: 'no-cache' });
            if (!res.ok) throw new Error('Lyrics not found');
            data = await res.json();
        }
        
        document.getElementById('readerTitle').innerText = data.title || "歌词/剧本";
        document.getElementById('readerComposer').innerHTML = renderComposerLinks(data.composer || "");
        
        const formatText = (text) => {
             if (!text) return "<span class='text-muted fst-italic'>（暂无内容）</span>";
             return escapeHtml(text).replace(/\r?\n/g, "<br>");
        };

        origText.innerHTML = `<div class="p-4" style="font-family: 'Times New Roman', serif; font-size: 1.1rem; line-height: 1.6;">${formatText(data.original)}</div>`;
        transText.innerHTML = `<div class="p-4" style="font-family: 'Noto Sans SC', sans-serif; font-size: 1.05rem; line-height: 1.8;">${formatText(data.translation)}</div>`;
        
    } catch (e) {
        origText.innerHTML = `<div class="alert alert-warning m-4">无法加载原文: ${escapeHtml(e.message)}</div>`;
        transText.innerHTML = `<div class="alert alert-warning m-4">无法加载译文</div>`;
    }
}
