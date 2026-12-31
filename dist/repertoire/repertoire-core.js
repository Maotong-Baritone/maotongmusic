/* Vocal repertoire V0.2: data model, validation, search and URL state. No DOM access. */
(function (root, factory) {
    'use strict';
    const api = factory();
    if (typeof module === 'object' && module.exports) module.exports = api;
    else root.RepertoireCore = api;
})(typeof window !== 'undefined' ? window : globalThis, function () {
    'use strict';

    const LANGUAGES = {
        de: '德语', it: '意大利语', fr: '法语', en: '英语', ru: '俄语', es: '西班牙语', la: '拉丁语',
        zh: '汉语', cs: '捷克语', pl: '波兰语', pt: '葡萄牙语', ca: '加泰罗尼亚语', hu: '匈牙利语',
        no: '挪威语', sv: '瑞典语', da: '丹麦语', fi: '芬兰语', nl: '荷兰语', ja: '日语', he: '希伯来语',
        ko: '韩语', el: '希腊语', ar: '阿拉伯语', arc: '阿拉米语', xh: '科萨语', zu: '祖鲁语', gd: '苏格兰盖尔语', oc: '奥克语', yi: '意第绪语', gcf: '克里奥尔语', wya: '休伦语', uk: '乌克兰语', cu: '教会斯拉夫语', is: '冰岛语', gl: '加利西亚语', eu: '巴斯克语',
    };
    const VOICES = {
        soprano: '女高音', 'mezzo-soprano': '女中音', contralto: '女低音', countertenor: '假声男高音',
        tenor: '男高音', baritone: '男中音', 'bass-baritone': '低男中音', bass: '男低音',
        high: '高声部', medium: '中声部', low: '低声部', any: '不限声部',
    };
    const GENRES = {
        'art-song': '艺术歌曲', 'solo-madrigal': '独唱牧歌', 'song-cycle': '声乐套曲', 'song-collection': '歌曲集', aria: '歌剧咏叹调',
        'opera-ensemble': '歌剧重唱', 'concert-aria': '音乐会咏叹调', 'oratorio-aria': '清唱剧与康塔塔咏叹调',
        'sacred-song': '独唱宗教歌曲', mass: '弥撒曲', requiem: '安魂曲与追思音乐', passion: '受难曲', oratorio: '清唱剧',
        cantata: '康塔塔', motet: '经文歌', 'psalm-hymn': '诗篇、赞歌与圣母悼歌', 'sacred-chorus': '宗教合唱曲', chorus: '合唱歌曲', melodrama: '配乐朗诵', operetta: '轻歌剧选段', 'musical-theatre': '音乐剧选段',
        'folk-song-arrangement': '民歌改编',
    };
    const PERIODS = {
        renaissance: '文艺复兴', 'early-baroque': '早期巴洛克', baroque: '巴洛克', classical: '古典主义',
        romantic: '浪漫主义', 'late-romantic': '晚期浪漫主义', '20th-early': '20 世纪上半叶',
        '20th-late': '20 世纪下半叶', contemporary: '当代',
    };
    const TITLE_ZH_STATUS = {legacy: '沿用本站', sourced: '有据候选', provisional: '暂译'};
    const PERIOD_ORDER = Object.keys(PERIODS);
    const DIFFICULTY = {1: '入门', 2: '初级', 3: '中级', 4: '高级', 5: '专业级'};
    const ASSESSMENTS = {
        vocal_technique: '声乐技术', language: '语言', musical: '音乐', interpretation: '艺术诠释', piano: '钢琴协作',
    };
    const TAG_WEIGHTS = {core: '核心', secondary: '次要'};
    const REVIEW_STATUS = {draft: '草稿', pending: '待审核', reviewed: '已核对'};
    const SORTS = {
        title: '按标题', 'composer-birth': '按作曲家出生年', year: '按创作年份（早到晚）',
        'year-desc': '按创作年份（晚到早）', difficulty: '按难度（易到难）', 'difficulty-desc': '按难度（难到易）',
    };
    const SCORE_ROLES = {complete: '整套谱', standalone: '单曲谱', excerpt: '选段', contained: '曲集收录'};
    const UNKNOWN = 'unknown';

    const collator = new Intl.Collator('zh-CN', {numeric: true, sensitivity: 'base'});

    function normalize(value) {
        return String(value == null ? '' : value).normalize('NFKC').normalize('NFD')
            .replace(/[̀-ͯ]/g, '').toLowerCase().replace(/ß/g, 'ss')
            .replace(/[^\p{L}\p{N}]/gu, '');
    }

    // Same slug rule as js/composer-index.js, so a route key equals the site's composer ID.
    function routeKey(name) {
        return String(name || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
            .replace(/ß/g, 'ss').replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '');
    }

    const blank = value => value == null || value === '' || (Array.isArray(value) && !value.length);
    const list = value => Array.isArray(value) ? value : [];
    const isYear = value => Number.isInteger(value) && value >= 1000 && value <= 2100;

    /* ---------- validation ---------- */

    function validate(data) {
        const errors = [];
        const err = (where, message) => errors.push(where + ': ' + message);
        for (const key of ['works', 'versions', 'composers']) {
            if (!Array.isArray(data[key])) err(key, '应为数组');
        }
        if (!Array.isArray(data.tags?.tags) || !Array.isArray(data.tags?.categories)) err('tags', '标签或分类表格式无效');
        const works = list(data.works), versions = list(data.versions), composers = list(data.composers);
        const tags = list(data.tags && data.tags.tags), categories = list(data.tags && data.tags.categories);
        const allIds = new Map();
        function claim(id, where) {
            if (typeof id !== 'string' || !/^[a-z0-9][a-z0-9-]*$/.test(id)) return err(where, '无效 ID ' + JSON.stringify(id));
            if (allIds.has(id)) err(where, 'ID 重复 ' + id + '（已用于 ' + allIds.get(id) + '）');
            else allIds.set(id, where);
        }
        const categoryIds = new Set();
        categories.forEach((c, i) => { claim(c.id, 'categories[' + i + ']'); categoryIds.add(c.id);
            if (!c.name_zh || !c.name_en) err('category ' + c.id, '缺少中英文名'); });
        const tagById = new Map();
        const groupIds = new Set();
        for (const g of list(data.tags?.tag_groups)) {
            claim(g.id, 'tag_groups');
            groupIds.add(g.id);
        }
        const usedReadings = new Set();
        tags.forEach((t, i) => { claim(t.id, 'tags[' + i + ']'); tagById.set(t.id, t); });
        const conceptKeys = new Map();
        for (const tag of tags) {
            const where = 'tag ' + tag.id;
            if (!tag.name_zh || !tag.name_en) err(where, '缺少中英文名');
            if (!tag.definition?.trim()) err(where, '缺少标签定义');
            if (!categoryIds.has(tag.category)) err(where, '未知分类 ' + tag.category);
            if (tag.group_id && !groupIds.has(tag.group_id)) err(where, '未知标签分组');
            if (tag.group_id && !tag.reading_id) err(where, '缺少对应的百科条目');
            if (tag.reading_id) {
                if (usedReadings.has(tag.reading_id)) err(where, '重复关联百科条目 ' + tag.reading_id);
                usedReadings.add(tag.reading_id);
            }
            if (tag.parent_id != null) {
                const parent = tagById.get(tag.parent_id);
                if (!parent) err(where, '父标签不存在 ' + tag.parent_id);
                else if (parent.category !== tag.category) err(where, '父标签分类不同');
            }
            const seen = new Set([tag.id]);
            for (let p = tagById.get(tag.parent_id); p; p = tagById.get(p.parent_id)) {
                if (seen.has(p.id)) { err(where, '父标签形成循环'); break; }
                seen.add(p.id);
            }
            // One concept, one tag: names and aliases must not collide inside the vocabulary.
            for (const name of [tag.name_zh, tag.name_en, ...list(tag.aliases)]) {
                const key = normalize(name);
                if (!key) continue;
                if (conceptKeys.has(key) && conceptKeys.get(key) !== tag.id) err(where, '名称或别名与 ' + conceptKeys.get(key) + ' 重复：' + name);
                conceptKeys.set(key, tag.id);
            }
        }
        const composerById = new Map();
        composers.forEach((c, i) => { claim(c.id, 'composers[' + i + ']'); composerById.set(c.id, c); });
        const routes = new Map();
        for (const c of composers) {
            const where = 'composer ' + c.id;
            if (!c.name) err(where, '缺少姓名');
            const key = routeKey(c.name);
            if (c.route_key != null && c.route_key !== key) err(where, 'route_key 应由姓名生成为 ' + key);
            if (routes.has(key)) err(where, '路由键与 ' + routes.get(key) + ' 重复');
            routes.set(key, c.id);
            if (c.birth_year != null && !isYear(c.birth_year)) err(where, '出生年份无效');
            if (c.birth_year != null && blank(c.birth_year_source)) err(where, '出生年份需注明依据');
        }
        const workById = new Map();
        works.forEach((w, i) => { claim(w.id, 'works[' + i + ']'); workById.set(w.id, w); });
        const encyclopediaIds = new Map();
        for (const w of works) {
            const where = 'work ' + w.id;
            if (!w.title_original) err(where, '缺少原题');
            if (!composerById.has(w.composer_id)) err(where, '作曲家不存在 ' + w.composer_id);
            if (w.parent_id != null) {
                const parent = workById.get(w.parent_id);
                if (!parent) err(where, '所属作品不存在 ' + w.parent_id);
                else if (parent.id === w.id) err(where, '不能属于自身');
            }
            if (w.sequence != null && (!Number.isInteger(w.sequence) || w.sequence < 1)) err(where, '所属作品内序号无效');
            if (w.sequence != null && w.parent_id == null && blank(w.collection_title)) err(where, '有序号但未注明所属套曲或集子');
            for (const key of ['composition_year_start', 'composition_year_end']) {
                if (w[key] != null && !isYear(w[key])) err(where, key + ' 无效');
            }
            if (w.composition_year_end != null && w.composition_year_start == null) err(where, '有结束年份但缺少起始年份');
            if (isYear(w.composition_year_start) && isYear(w.composition_year_end) && w.composition_year_end < w.composition_year_start) err(where, '创作年份起止颠倒');
            if (w.genre != null && !GENRES[w.genre]) err(where, '未知体裁 ' + w.genre);
            if (w.period != null && !PERIODS[w.period]) err(where, '未知时期 ' + w.period);
            for (const code of list(w.languages)) if (!LANGUAGES[code]) err(where, '未知语言 ' + code);
            if (new Set(list(w.languages)).size !== list(w.languages).length) err(where, '语言重复');
            for (const key of ['voices_designated', 'voices_recommended']) {
                for (const v of list(w[key])) if (!VOICES[v]) err(where, key + ' 未知声部 ' + v);
            }
            if (w.difficulty != null && !DIFFICULTY[w.difficulty]) err(where, '难度须为 1–5 或留空');
            if (w.duration_minutes != null && !(typeof w.duration_minutes === 'number' && w.duration_minutes > 0)) err(where, '参考时长无效');
            if (w.review_status != null && !REVIEW_STATUS[w.review_status]) err(where, '未知审核状态 ' + w.review_status);
            if (w.title_zh_status != null && !TITLE_ZH_STATUS[w.title_zh_status]) err(where, '未知中文题名状态 ' + w.title_zh_status);
            if (w.title_zh_status != null && !w.title_zh) err(where, '有中文题名状态但缺少中文题');
            for (const [i, a] of list(w.text_authors).entries()) {
                if (!a || (!a.name && !a.name_zh)) err(where, 'text_authors[' + i + '] 缺少姓名');
            }
            const tagIds = new Set();
            for (const link of list(w.tags)) {
                if (!tagById.has(link.tag_id)) err(where, '标签不存在 ' + link.tag_id);
                if (!TAG_WEIGHTS[link.weight]) err(where, '标签权重须为 core 或 secondary：' + link.tag_id);
                if (tagIds.has(link.tag_id)) err(where, '标签重复 ' + link.tag_id);
                tagIds.add(link.tag_id);
            }
            checkScores(list(w.scores), where, err);
            if (w.encyclopedia_work_id != null) {
                if (encyclopediaIds.has(w.encyclopedia_work_id)) err(where, '百科作品已对应 ' + encyclopediaIds.get(w.encyclopedia_work_id));
                encyclopediaIds.set(w.encyclopedia_work_id, w.id);
            }
            for (const s of list(w.sources)) if (!s || !s.citation) err(where, '参考来源缺少出处');
        }
        for (const w of works) {
            const seen = new Set([w.id]);
            for (let p = workById.get(w.parent_id); p; p = workById.get(p.parent_id)) {
                if (seen.has(p.id)) { err('work ' + w.id, '所属关系形成循环'); break; }
                seen.add(p.id);
            }
        }
        const siblings = new Map();
        for (const w of works) if (w.parent_id != null && w.sequence != null) {
            const key = w.parent_id + '#' + w.sequence;
            if (siblings.has(key)) err('work ' + w.id, '与 ' + siblings.get(key) + ' 序号相同');
            siblings.set(key, w.id);
        }
        versions.forEach((v, i) => claim(v.id, 'versions[' + i + ']'));
        const scoreOwner = new Map();
        for (const w of works) for (const s of list(w.scores)) scoreOwner.set(w.id + '#' + s.public_id, 'work');
        for (const v of versions) {
            const where = 'version ' + v.id;
            if (!workById.has(v.work_id)) err(where, '作品不存在 ' + v.work_id);
            for (const voice of list(v.voices)) if (!VOICES[voice]) err(where, '未知声部 ' + voice);
            if (v.difficulty != null && !DIFFICULTY[v.difficulty]) err(where, '难度须为 1–5 或留空');
            for (const key of ['range_low', 'range_high', 'tessitura_low', 'tessitura_high']) {
                if (v[key] != null && pitchNumber(v[key]) == null) err(where, key + ' 音高格式应如 C4、F#5、Bb3');
            }
            if (pitchNumber(v.range_low) != null && pitchNumber(v.range_high) != null && pitchNumber(v.range_low) > pitchNumber(v.range_high)) err(where, '音域上下颠倒');
            if (pitchNumber(v.tessitura_low) != null && pitchNumber(v.tessitura_high) != null && pitchNumber(v.tessitura_low) > pitchNumber(v.tessitura_high)) err(where, '持续音区上下颠倒');
            for (const pitch of [v.tessitura_low, v.tessitura_high].map(pitchNumber)) {
                if (pitch == null) continue;
                const low = pitchNumber(v.range_low), high = pitchNumber(v.range_high);
                if ((low != null && pitch < low) || (high != null && pitch > high)) err(where, '持续音区超出音域');
            }
            for (const [i, a] of list(v.assessments).entries()) {
                if (a.voice != null && !VOICES[a.voice]) err(where, 'assessments[' + i + '] 未知声部');
                for (const key of Object.keys(a)) {
                    if (key === 'voice' || key === 'note') continue;
                    if (!ASSESSMENTS[key]) err(where, '未知评价项 ' + key);
                    else if (a[key] != null && !DIFFICULTY[a[key]]) err(where, key + ' 须为 1–5 或留空');
                }
            }
            checkScores(list(v.scores), where, err);
            for (const s of list(v.scores)) {
                const key = v.work_id + '#' + s.public_id;
                if (scoreOwner.has(key)) err(where, '谱件 ' + s.public_id + ' 已关联到同一作品的' + (scoreOwner.get(key) === 'work' ? '作品层' : '版本 ' + scoreOwner.get(key)));
                scoreOwner.set(key, v.id);
            }
        }
        // One PDF may hold several works only as a collection: every work but at most one must say "contained".
        const holders = new Map();
        const hold = (workId, s) => {
            if (!s || !s.public_id) return;
            if (!holders.has(s.public_id)) holders.set(s.public_id, new Map());
            const roles = holders.get(s.public_id);
            if (!roles.has(workId) || s.role !== 'contained') roles.set(workId, s.role || null);
        };
        for (const w of works) list(w.scores).forEach(s => hold(w.id, s));
        for (const v of versions) list(v.scores).forEach(s => hold(v.work_id, s));
        for (const [publicId, roles] of holders) {
            if (roles.size < 2) continue;
            const outside = [...roles].filter(([, role]) => role !== 'contained').map(([id]) => id);
            if (outside.length > 1) err('score ' + publicId, '关联多首作品时须标为 contained（曲集收录），现有 ' + outside.join('、'));
        }
        return errors;
    }

    function checkScores(scores, where, err) {
        const seen = new Set();
        for (const s of scores) {
            if (!s || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(s.public_id || '')) err(where, '谱件 public_id 无效');
            else if (seen.has(s.public_id)) err(where, '谱件重复 ' + s.public_id);
            else seen.add(s.public_id);
            if (s && s.role != null && !Object.prototype.hasOwnProperty.call(SCORE_ROLES, s.role)) err(where, '未知谱件类型 ' + s.role);
            // Pages count PDF file pages from 1. Leave them out unless checked against the file.
            const page = value => Number.isInteger(value) && value >= 1;
            if (s && s.page_start != null && !page(s.page_start)) err(where, '起始页须为正整数');
            if (s && s.page_end != null && !page(s.page_end)) err(where, '结束页须为正整数');
            if (s && s.page_end != null && s.page_start == null) err(where, '有结束页但缺少起始页');
            if (s && page(s.page_start) && page(s.page_end) && s.page_end < s.page_start) err(where, '结束页不能小于起始页');
        }
    }

    const STEPS = {c: 0, d: 2, e: 4, f: 5, g: 7, a: 9, b: 11};
    function pitchNumber(value) {
        const m = /^([A-Ga-g])(#|b|♯|♭)?(-?\d)$/.exec(String(value == null ? '' : value));
        if (!m) return null;
        const shift = m[2] === '#' || m[2] === '♯' ? 1 : m[2] ? -1 : 0;
        return (Number(m[3]) + 1) * 12 + STEPS[m[1].toLowerCase()] + shift;
    }

    /* ---------- index ---------- */

    function buildIndex(data, options) {
        const opts = options || {};
        const composers = new Map(list(data.composers).map(c => [c.id, {...c, route_key: routeKey(c.name)}]));
        const tagList = list(data.tags && data.tags.tags);
        const categories = list(data.tags && data.tags.categories);
        const tags = new Map(tagList.map(t => [t.id, {...t, children: []}]));
        const tagGroups = new Map(list(data.tags?.tag_groups).map(g => [g.id, g]));
        for (const tag of tags.values()) if (tags.has(tag.parent_id)) tags.get(tag.parent_id).children.push(tag);
        function ancestors(id) {
            const out = [];
            const seen = new Set();
            for (let t = tags.get(tags.get(id) && tags.get(id).parent_id); t && !seen.has(t.id); t = tags.get(t.parent_id)) {
                seen.add(t.id); out.push(t.id);
            }
            return out;
        }
        const versionsByWork = new Map();
        for (const v of list(data.versions)) {
            if (!versionsByWork.has(v.work_id)) versionsByWork.set(v.work_id, []);
            versionsByWork.get(v.work_id).push(v);
        }
        const works = new Map();
        for (const raw of list(data.works)) {
            const composer = composers.get(raw.composer_id) || null;
            const versions = versionsByWork.get(raw.id) || [];
            const tagLinks = list(raw.tags).filter(l => tags.has(l.tag_id));
            const expandedTags = new Set();
            for (const l of tagLinks) { expandedTags.add(l.tag_id); ancestors(l.tag_id).forEach(id => expandedTags.add(id)); }
            const difficulties = new Set();
            if (raw.difficulty != null) difficulties.add(raw.difficulty);
            for (const v of versions) if (v.difficulty != null) difficulties.add(v.difficulty);
            const voicesDesignated = new Set(list(raw.voices_designated));
            const voicesRecommended = new Set(list(raw.voices_recommended));
            for (const v of versions) list(v.voices).forEach(voice => voicesRecommended.add(voice));
            const textAuthors = list(raw.text_authors);
            works.set(raw.id, {
                ...raw, composer, versions, tagLinks, expandedTags,
                languages: list(raw.languages), textAuthors,
                difficulties: [...difficulties].sort(),
                voicesDesignated, voicesRecommended,
                yearStart: isYear(raw.composition_year_start) ? raw.composition_year_start : null,
                yearEnd: isYear(raw.composition_year_end) ? raw.composition_year_end
                    : isYear(raw.composition_year_start) ? raw.composition_year_start : null,
                children: [],
            });
        }
        for (const work of works.values()) {
            const parent = works.get(work.parent_id);
            if (parent) { parent.children.push(work); work.parent = parent; }
        }
        for (const work of works.values()) {
            // Songs whose place in the set is not yet sourced follow the numbered ones, in data order.
            work.children.sort((a, b) => (a.sequence == null) - (b.sequence == null) || (a.sequence || 0) - (b.sequence || 0));
            const c = work.composer || {};
            const collection = work.parent ? [work.parent.title_original, work.parent.title_zh] : [work.collection_title, work.collection_title_zh];
            work.titleKeys = [work.title_original, work.title_zh, ...list(work.aliases)].filter(Boolean).map(normalize);
            work.composerKeys = [c.name, c.name_zh, ...list(c.aliases), c.route_key].filter(Boolean).map(normalize);
            work.authorKeys = work.textAuthors.flatMap(a => [a.name, a.name_zh, ...list(a.aliases)]).filter(Boolean).map(normalize);
            const tagNames = [...work.expandedTags].flatMap(id => {
                const tag = tags.get(id);
                return [tag.name_zh, tag.name_en, ...list(tag.aliases)];
            });
            work.searchKeys = [...work.titleKeys, ...work.composerKeys, ...work.authorKeys,
                work.catalog_number, ...collection, ...tagNames].filter(Boolean).map(normalize);
            work.scoreLinks = collectScores(work, opts.catalog);
        }
        const encyclopedia = new Map(list(data.encyclopedia).filter(c => c?.name_zh && !c.target_id).map(c => [c.id, c]));
        const topics = new Map();
        for (const work of works.values()) work.topicIds = new Set();
        for (const row of list(data.tags?.encyclopedia_topics)) {
            const entry = encyclopedia.get(row.category_id);
            if (!entry || !row.match) continue;
            let group = entry;
            const seen = new Set();
            while (group?.parent_id && !seen.has(group.id)) {
                seen.add(group.id);
                group = encyclopedia.get(group.parent_id);
            }
            if (!group || group.parent_id) continue;
            const {period, genre, tag_ids, work_ids} = row.match;
            const selected = [...works.values()].filter(w =>
                (period && w.period === period) || (genre && w.genre === genre) ||
                list(tag_ids).some(id => w.expandedTags.has(id)) || list(work_ids).includes(w.id));
            if (!selected.length) continue;
            topics.set(entry.id, {...entry, group, guide: row.guide, count: selected.length});
            for (const w of selected) w.topicIds.add(entry.id);
        }
        return {works, composers, tags, tagGroups, categories, ancestors, encyclopedia, topics, catalogAvailable: !!opts.catalog};
    }

    /*
     * A catalog is {rows: Map(public_id -> row|null), composerIdsFor(rawComposer) -> [route keys]}.
     * null rows mark duplicate public_ids. Without a catalog, links are listed as unverified.
     */
    function makeCatalog(rows, composerIdsFor) {
        const byId = new Map();
        for (const row of rows || []) {
            if (!row || !row.public_id) continue;
            byId.set(row.public_id, byId.has(row.public_id) ? null : row);
        }
        return {rows: byId, composerIdsFor: composerIdsFor || (raw => String(raw || '').split('、').map(n => routeKey(n.split('/')[0])))};
    }

    // Legacy singles often have no bilingual_title. Match their title before the
    // translation or version suffix, never just another song by the same composer.
    function sameSingle(work, row) {
        const title = row.bilingual_title?.original_title || row.title.split(/[/（(]/, 1)[0].replace(/,\s*(?:(?:Op|K|KV|D|WWV|BWV|HWV|WAB|RV|SWV)\.?\s*\d|Hob\.\s*[IVX]).*$/i, '');
        if (!work.titleKeys.includes(normalize(title))) return false;
        const number = row.bilingual_title?.catalog_number ||
            row.title.match(/\b(?:Op|KV?|D|WWV)\.?\s*\d+[a-z]?(?:\s*No\.?\s*\d+)?\b/i)?.[0];
        const key = value => normalize(value).replace(/^kv(?=\d)/, 'k');
        return !number || !work.catalog_number || key(number) === key(work.catalog_number);
    }

    // A collection's own catalogue number (Op. 7) must cover the work's (Op. 7 No. 1). Titles differ by nature.
    function sameCollection(work, row) {
        const number = row.bilingual_title?.catalog_number ||
            String(row.title || '').match(/\b(?:Op|KV?|D)\.?\s*\d+[a-z]?(?:\s*No\.?\s*\d+)?\b/i)?.[0];
        if (!number || !work.catalog_number) return true;
        const key = value => normalize(value).replace(/^kv(?=\d)/, 'k');
        const inner = key(work.catalog_number);
        if (inner === key(number)) return true;
        // Only accept a subdivision, not a different opus such as Op. 3a or Op. 30. A collection filed under more
        // than one number, 「D. 957、D. 965A」, holds the songs of each: D. 957 No. 4, and D. 965A itself.
        const parts = String(number).split('、').map(key).filter(Boolean);
        return parts.some(outer => (parts.length > 1 && inner === outer) ||
            (inner.startsWith(outer) && /^no\d+[a-z]?$/.test(inner.slice(outer.length))));
    }

    function collectScores(work, catalog) {
        const seen = new Set();
        const out = [];
        const add = (link, version) => {
            if (!link || seen.has(link.public_id)) return;
            seen.add(link.public_id);
            const entry = {public_id: link.public_id, role: link.role || (version ? 'standalone' : 'complete'),
                note: link.note || '', version_id: version ? version.id : null, status: 'unverified', row: null,
                page_start: link.page_start ?? null, page_end: link.page_end ?? null};
            if (catalog) {
                const row = catalog.rows.get(link.public_id);
                const composerKey = work.composer && work.composer.route_key;
                if (!row || !row.title) entry.status = 'missing';
                else {
                    const people = new Set(catalog.composerIdsFor(row.composer));
                    // A joint or collective credit (「生茂、唐诃」, 「佚名（民歌）」) stands in the composer table as one
                    // entry under its whole name; the site's composer index splits it up or names nobody.
                    const whole = routeKey(String(row.composer || '').split('/')[0]) === composerKey;
                    const collection = entry.role === 'contained' || entry.role === 'complete';
                    if (!composerKey || !(whole || people.has(composerKey))) entry.status = 'mismatch';
                    else if (entry.role === 'standalone' && !sameSingle(work, row)) entry.status = 'mismatch';
                    else if (collection && ((people.size !== 1 && !whole) || !sameCollection(work, row))) entry.status = 'mismatch';
                    else { entry.status = 'available'; entry.row = row; }
                }
            }
            out.push(entry);
        };
        list(work.scores).forEach(s => add(s, null));
        for (const v of work.versions) list(v.scores).forEach(s => add(s, v));
        return out;
    }

    // PDF file pages, counted from 1; printed page numbers may differ.
    function pageLabel(link) {
        if (!link || link.page_start == null) return '';
        return link.page_end != null && link.page_end !== link.page_start
            ? 'PDF 第 ' + link.page_start + '–' + link.page_end + ' 页' : 'PDF 第 ' + link.page_start + ' 页';
    }

    function scoreUrl(publicId, base) {
        return (base == null ? '../index.html' : base) + '?' + new URLSearchParams({score: publicId});
    }

    /* ---------- criteria ---------- */

    const LIST_KEYS = ['composer', 'author', 'lang', 'period', 'voice', 'difficulty', 'tags', 'genre', 'topic'];
    const DEFAULTS = {q: '', composer: [], author: [], lang: [], period: [], genre: [], voice: [], voiceSource: 'any',
        difficulty: [], tags: [], topic: [], tagMode: 'all', yearFrom: null, yearTo: null, sort: 'title'};

    function parseCriteria(search) {
        const params = new URLSearchParams(search || '');
        const c = JSON.parse(JSON.stringify(DEFAULTS));
        c.q = (params.get('q') || '').trim();
        for (const key of LIST_KEYS) {
            const values = params.getAll(key).flatMap(v => v.split(',')).map(v => v.trim()).filter(Boolean);
            c[key] = [...new Set(values)];
        }
        if (['designated', 'recommended'].includes(params.get('voice_source'))) c.voiceSource = params.get('voice_source');
        if (params.get('tag_mode') === 'any') c.tagMode = 'any';
        const year = v => /^\d{4}$/.test(v || '') && isYear(Number(v)) ? Number(v) : null;
        c.yearFrom = year(params.get('year_from'));
        c.yearTo = year(params.get('year_to'));
        if (c.yearFrom != null && c.yearTo != null && c.yearFrom > c.yearTo) [c.yearFrom, c.yearTo] = [c.yearTo, c.yearFrom];
        if (Object.prototype.hasOwnProperty.call(SORTS, params.get('sort'))) c.sort = params.get('sort');
        return c;
    }

    function serializeCriteria(c) {
        const params = new URLSearchParams();
        if (c.q) params.set('q', c.q);
        for (const key of LIST_KEYS) if (c[key] && c[key].length) params.set(key, c[key].join(','));
        if (c.voiceSource && c.voiceSource !== 'any') params.set('voice_source', c.voiceSource);
        if (c.tagMode === 'any') params.set('tag_mode', 'any');
        if (c.yearFrom != null) params.set('year_from', String(c.yearFrom));
        if (c.yearTo != null) params.set('year_to', String(c.yearTo));
        if (c.sort && c.sort !== 'title') params.set('sort', c.sort);
        return params.toString();
    }

    function isEmptyCriteria(c) {
        return !c.q && LIST_KEYS.every(k => !c[k].length) && c.yearFrom == null && c.yearTo == null;
    }

    function matchesQuery(work, q) {
        const query = normalize(q);
        if (!query) return true;
        // Several words narrow the result: every word must occur somewhere.
        const words = String(q).normalize('NFKC').trim().replace(/\b(op|kv?|d)\.?\s*(\d+[a-z]?)(?:\s*no\.?\s*(\d+))?\b/gi,
            (_, prefix, number, part) => prefix + number + (part ? 'no' + part : '')).split(/\s+/).map(normalize).filter(Boolean);
        return words.every(w => /^(op|kv?|d)\d/.test(w)
            ? work.searchKeys.some(k => k.startsWith(w) && !/\d/.test(k.charAt(w.length)))
            : work.searchKeys.some(k => k.includes(w)));
    }

    function matchVoice(work, voices, source) {
        if (!voices.length) return true;
        const pools = source === 'designated' ? [work.voicesDesignated]
            : source === 'recommended' ? [work.voicesRecommended] : [work.voicesDesignated, work.voicesRecommended];
        return voices.some(v => pools.some(p => p.has(v)));
    }

    function filterWorks(index, criteria) {
        const c = criteria;
        const out = [];
        for (const work of index.works.values()) {
            if (!matchesQuery(work, c.q)) continue;
            if (c.composer.length && !c.composer.includes(work.composer_id)) continue;
            if (c.author.length && !work.textAuthors.some(a => c.author.includes(authorKey(a)))) continue;
            if (c.lang.length && !work.languages.some(l => c.lang.includes(l))) continue;
            if (c.period.length && !c.period.includes(work.period)) continue;
            if (c.genre.length && !c.genre.includes(work.genre)) continue;
            if (c.topic.length && !c.topic.some(id => work.topicIds.has(id))) continue;
            if (!matchVoice(work, c.voice, c.voiceSource)) continue;
            if (c.difficulty.length) {
                const wanted = c.difficulty;
                const ok = work.difficulties.some(d => wanted.includes(String(d))) ||
                    (wanted.includes(UNKNOWN) && !work.difficulties.length);
                if (!ok) continue;
            }
            if (c.tags.length) {
                const hit = t => work.expandedTags.has(t);
                if (c.tagMode === 'any' ? !c.tags.some(hit) : !c.tags.every(hit)) continue;
            }
            // Year range: the composition span must overlap the range. Unknown years never match a range.
            if (c.yearFrom != null || c.yearTo != null) {
                if (work.yearStart == null) continue;
                if (c.yearFrom != null && work.yearEnd < c.yearFrom) continue;
                if (c.yearTo != null && work.yearStart > c.yearTo) continue;
            }
            out.push(work);
        }
        return sortWorks(out, c.sort);
    }

    // Anonymous texts are shown but never grouped into one "author" for filtering.
    function authorKey(author) { return author.anonymous ? '' : routeKey(author.name || author.name_zh || ''); }

    function titleCompare(a, b) {
        return collator.compare(a.title_original || '', b.title_original || '') ||
            collator.compare(a.title_zh || '', b.title_zh || '') || a.id.localeCompare(b.id);
    }
    // Unknown values always sort last, in either direction.
    function byNumber(get, desc) {
        return (a, b) => {
            const x = get(a), y = get(b);
            if (x == null && y == null) return titleCompare(a, b);
            if (x == null) return 1;
            if (y == null) return -1;
            return (desc ? y - x : x - y) || titleCompare(a, b);
        };
    }
    function sortWorks(works, sort) {
        const minDifficulty = w => w.difficulties.length ? w.difficulties[0] : null;
        const maxDifficulty = w => w.difficulties.length ? w.difficulties[w.difficulties.length - 1] : null;
        const compare = {
            title: titleCompare,
            'composer-birth': byNumber(w => w.composer && w.composer.birth_year != null ? w.composer.birth_year : null),
            year: byNumber(w => w.yearStart),
            'year-desc': byNumber(w => w.yearStart, true),
            difficulty: byNumber(minDifficulty),
            'difficulty-desc': byNumber(maxDifficulty, true),
        }[sort] || titleCompare;
        return works.slice().sort(compare);
    }

    /* ---------- options from data ---------- */

    function facetOptions(index) {
        const works = [...index.works.values()];
        const count = (values) => {
            const m = new Map();
            values.forEach(v => m.set(v, (m.get(v) || 0) + 1));
            return m;
        };
        const composers = count(works.map(w => w.composer_id).filter(id => index.composers.has(id)));
        const authors = new Map();
        for (const w of works) for (const a of new Map(w.textAuthors.map(x => [authorKey(x), x])).values()) {
            const key = authorKey(a);
            if (!key) continue;
            const entry = authors.get(key) || {value: key, label: authorLabel(a), count: 0};
            entry.count += 1;
            authors.set(key, entry);
        }
        const langs = count(works.flatMap(w => w.languages));
        const periods = count(works.map(w => w.period).filter(Boolean));
        const genres = count(works.map(w => w.genre).filter(Boolean));
        const voices = count(works.flatMap(w => [...new Set([...w.voicesDesignated, ...w.voicesRecommended])]));
        const diffs = count(works.flatMap(w => w.difficulties.map(String)));
        const unrated = works.filter(w => !w.difficulties.length).length;
        const tags = count(works.flatMap(w => [...w.expandedTags]));
        const years = works.flatMap(w => [w.yearStart, w.yearEnd]).filter(y => y != null);
        return {
            composer: [...composers].map(([id, n]) => ({value: id, label: composerLabel(index.composers.get(id)), count: n}))
                .sort((a, b) => collator.compare(a.label, b.label)),
            author: [...authors.values()].sort((a, b) => collator.compare(a.label, b.label)),
            lang: [...langs].map(([v, n]) => ({value: v, label: LANGUAGES[v] || v, count: n}))
                .sort((a, b) => collator.compare(a.label, b.label)),
            period: PERIOD_ORDER.filter(p => periods.has(p)).map(p => ({value: p, label: PERIODS[p], count: periods.get(p)})),
            genre: Object.keys(GENRES).filter(g => genres.has(g)).map(g => ({value: g, label: GENRES[g], count: genres.get(g)})),
            topic: [...index.topics.values()].map(t => ({value: t.id, label: t.name_zh, count: t.count})),
            voice: Object.keys(VOICES).filter(v => voices.has(v)).map(v => ({value: v, label: VOICES[v], count: voices.get(v)})),
            difficulty: [...Object.keys(DIFFICULTY).filter(d => diffs.has(d)).map(d => ({value: d, label: d + ' · ' + DIFFICULTY[d], count: diffs.get(d)})),
                ...(unrated ? [{value: UNKNOWN, label: '未定级', count: unrated}] : [])],
            tags: [...index.categories, ...index.tagGroups.values()].map(cat => ({
                category: cat,
                tags: [...index.tags.values()].filter(t => (t.group_id || t.category) === cat.id && tags.has(t.id))
                    .map(t => ({value: t.id, label: t.name_zh, label_en: t.name_en, count: tags.get(t.id), depth: index.ancestors(t.id).length}))
                    .sort((a, b) => a.depth - b.depth || collator.compare(a.label, b.label)),
            })).filter(group => group.tags.length),
            years: years.length ? {min: Math.min(...years), max: Math.max(...years)} : null,
        };
    }

    function composerLabel(c) {
        if (!c) return '';
        return c.name_zh ? c.name_zh + ' ' + c.name : c.name;
    }
    function authorLabel(a) {
        return [a.name_zh, a.name].filter(Boolean).join(' ');
    }
    function yearLabel(work) {
        if (work.yearStart == null) return '';
        return work.composition_year_end != null && work.composition_year_end !== work.yearStart
            ? work.yearStart + '–' + work.composition_year_end : String(work.yearStart);
    }
    function worksForTag(index, tagId) {
        const core = [], secondary = [];
        for (const work of index.works.values()) {
            if (!work.expandedTags.has(tagId)) continue;
            const direct = work.tagLinks.find(l => l.tag_id === tagId);
            (direct && direct.weight === 'core' ? core : secondary).push(work);
        }
        return {core: sortWorks(core, 'title'), secondary: sortWorks(secondary, 'title')};
    }

    return {
        LANGUAGES, VOICES, GENRES, PERIODS, TITLE_ZH_STATUS, DIFFICULTY, ASSESSMENTS, TAG_WEIGHTS, REVIEW_STATUS, SORTS, SCORE_ROLES, UNKNOWN,
        normalize, routeKey, pitchNumber, validate, buildIndex, makeCatalog, scoreUrl, pageLabel,
        parseCriteria, serializeCriteria, isEmptyCriteria, filterWorks, sortWorks, facetOptions, worksForTag,
        composerLabel, authorLabel, authorKey, yearLabel,
    };
});
