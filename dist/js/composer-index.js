(function (root) {
    'use strict';

    function normalizeAccents(str) { if (!str) return ""; return str.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }

    // Only explicit aliases identify the same person; a shared surname never merges people.
    const COMPOSER_NAME_GROUPS = [
        ['Wolfgang Amadeus Mozart/莫扎特', 'Mozart', '莫扎特', '沃尔夫冈', '阿玛迪乌斯'],
        ['Antonín Dvořák/德沃夏克', 'Dvorak', '德沃夏克', '安东宁'],
        ['Johann Sebastian Bach/巴赫', 'J.S. Bach/巴赫', 'J.S. Bach', 'Bach', '巴赫'],
        ['Ludwig van Beethoven/贝多芬', 'Beethoven', '贝多芬', '路德维希'],
        ['Franz Schubert/舒伯特', 'Schubert', '舒伯特', '弗朗茨'],
        ['Robert Schumann/舒曼', 'Schumann', '舒曼', '罗伯特'],
        ['Pyotr Ilyich Tchaikovsky/柴可夫斯基', 'Tchaikovsky', '柴可夫斯基'],
        ['Sergei Rachmaninoff/拉赫玛尼诺夫', 'Rachmaninoff', 'Rachmaninov', 'Sergey', '拉赫玛尼诺夫'],
        ['Gabriel Fauré/福雷', 'Faure', '福雷'],
        ['Claude Debussy/德彪西', 'Debussy', '德彪西'],
        ['Gustav Mahler/马勒', 'Mahler', '马勒'],
        ['Giuseppe Verdi/威尔第', 'Verdi', 'G. Verdi', '威尔第'],
        ['Giacomo Puccini/普契尼', 'Puccini', '普契尼'],
        ['Richard Wagner/瓦格纳', 'Wagner', '瓦格纳'],
        ['Richard Strauss/理查·施特劳斯', 'Richard Strauss', '理查·施特劳斯'],
        ['Johann Strauss II/小约翰·施特劳斯', 'Johann Strauss II', 'Johann Strauß II', '小施特劳斯', '小约翰·施特劳斯'],
        ['Christoph Willibald Gluck/格鲁克', 'Christoph Gluck / 格鲁克'],
        ['Gaetano Donizetti/多尼采蒂', 'Domenico Gaetano Donizetti/多尼采蒂'],
        ['Erich Wolfgang Korngold/科恩戈尔德', 'Erich Korngold/科恩戈尔德'],
        ['Gioachino Rossini/罗西尼', 'Giaochino Rossini'],
        ['Henry Purcell/普赛尔', 'Henry Purcell/普塞尔'],
        ['Jules Massenet/马斯奈', 'Jules Massenet/儒勒 马斯内'],
        ['Ruggero Leoncavallo/莱昂卡瓦洛', 'Ruggero Leoncavallo/莱翁卡瓦洛'],
        ['Vincenzo Bellini/贝利尼', 'Vincenzo Bellini/贝里尼'],
        ['Bedřich Smetana/斯美塔那', 'Smetana, Bedřich/斯美塔那'],
        ['Thomas Adès'],
        ['Georg Friedrich Händel/亨德尔', 'George Frideric Handel', 'Handel', '亨德尔'],
        ['Franz Joseph Haydn/海顿', 'Joseph Haydn', '海顿'],
        ['Saint-Saëns/圣桑', 'Camille Saint-Saëns', 'Camille Saint-Saëns/圣-桑']
    ];
    const NON_PERSON_COMPOSERS = new Set(['ABRSM', '多位作曲家', '未署名（待核）', '杨林，莫若伟等', '佚名（民歌）', '佚名（古曲）', '中央乐团（集体创作）']);
    function normalizeComposerName(value) {
        return normalizeAccents(String(value || '').normalize('NFKC')).replace(/ß/g, 'ss').replace(/[^\p{L}\p{N}]/gu, '');
    }

    function build(data) {
        const composerDirectory = new Map();
        const composerCredits = new Map();
        const composerQueryIndex = new Map();
        const canonicalNames = new Map();
        COMPOSER_NAME_GROUPS.forEach(group => group.forEach(name => canonicalNames.set(normalizeComposerName(name), group[0])));
        function person(rawName) {
            const name = canonicalNames.get(normalizeComposerName(rawName)) || rawName.trim().replace(/\s*\/\s*/g, '/');
            const englishName = name.split('/')[0];
            const id = normalizeAccents(englishName).replace(/ß/g, 'ss').replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '');
            if (!composerDirectory.has(id)) composerDirectory.set(id, { id, name, aliases: new Set() });
            const entry = composerDirectory.get(id);
            // A bare spelling may be seen before the bilingual one; keep the fuller display name either way.
            const group = COMPOSER_NAME_GROUPS.find(g => g[0] === name);
            if (group) {
                entry.name = name;
                entry.fromGroup = true;
            } else if (!entry.fromGroup && !entry.name.includes('/') && name.includes('/')) {
                entry.name = name;
            }
            [name, ...name.split('/'), rawName].forEach(alias => entry.aliases.add(alias));
            if (group) group.forEach(alias => entry.aliases.add(alias));
            return { person: entry };
        }
        data.forEach(item => {
            const raw = String(item.composer || '');
            if (composerCredits.has(raw)) return;
            let credits;
            if (!raw || NON_PERSON_COMPOSERS.has(raw)) credits = [{ text: raw }];
            else if (normalizeComposerName(raw) === normalizeComposerName('姜夔 / 罗忠镕（配伴奏）')) {
                credits = [person('姜夔'), { text: ' / 罗忠镕（配伴奏）' }];
            } else {
                credits = raw.split('、').flatMap((name, index) => index ? [{ text: '、' }, person(name)] : [person(name)]);
            }
            composerCredits.set(raw, credits);
        });
        composerDirectory.forEach(entry => {
            entry.searchText = [...entry.aliases].join(' ');
            entry.aliases.forEach(alias => {
                const key = normalizeComposerName(alias);
                if (!composerQueryIndex.has(key)) composerQueryIndex.set(key, new Set());
                composerQueryIndex.get(key).add(entry.id);
            });
        });

        function exactComposer(value) {
            if (composerDirectory.has(value)) return composerDirectory.get(value);
            const matches = composerQueryIndex.get(normalizeComposerName(value));
            return matches?.size === 1 ? composerDirectory.get([...matches][0]) : null;
        }

        function idsFor(raw) {
            return (composerCredits.get(String(raw || '')) || []).filter(c => c.person).map(c => c.person.id);
        }

        return {directory: composerDirectory, credits: composerCredits, exactComposer, idsFor};
    }

    root.ComposerIndex = {build, normalizeName: normalizeComposerName};
})(window);
