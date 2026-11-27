(function () {
    const root = document.documentElement;
    const themeButton = document.getElementById('encyclopedia-theme');
    const categoryId = new URLSearchParams(window.location.search).get('category');
    const grid = document.getElementById('encyclopedia-categories');
    const categoryPanel = document.getElementById('encyclopedia-category');
    const iconSprite = 'icons.svg?v=0.3';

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

    function categoryUrl(id) {
        return `index.html?${new URLSearchParams({category: id})}`;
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

    function renderDirectory(category, children) {
        const list = document.getElementById('encyclopedia-subcategories');
        const template = document.getElementById('encyclopedia-directory-template');
        if (category.directory_label) list.setAttribute('aria-label', category.directory_label);
        if (category.directory_note) {
            const note = document.getElementById('encyclopedia-directory-note');
            note.textContent = category.directory_note;
            note.hidden = false;
        }
        for (const child of children) {
            const card = template.content.cloneNode(true);
            card.querySelector('a').href = categoryUrl(child.id);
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
            list.append(card);
        }
        document.getElementById('encyclopedia-directory').hidden = false;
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

    function renderCategory(category, categories) {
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
        const children = category ? categories.filter(item => item.parent_id === category.id) : [];
        const back = document.getElementById(children.length ? 'encyclopedia-directory-back' : 'encyclopedia-category-back');
        if (parent) {
            back.href = categoryUrl(parent.id);
            back.textContent = `返回${parent.name_zh}`;
        }
        if (children.length) {
            children.sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0));
            renderDirectory(category, children);
        } else {
            categoryPanel.hidden = false;
        }
    }

    async function loadCategories() {
        try {
            const response = await fetch('categories.json?v=0.3');
            if (!response.ok) throw new Error(`Category request failed (${response.status})`);
            const {schema_version: version, categories} = await response.json();
            if (version !== 1 || !Array.isArray(categories)) throw new Error('Invalid category data');

            if (categoryId === null) renderHome(categories.filter(category => !category.parent_id));
            else renderCategory(categories.find(category => category.id === categoryId), categories);
        } catch (error) {
            document.getElementById('encyclopedia-load-error').hidden = false;
            console.error(error);
        }
    }

    loadCategories();
})();
