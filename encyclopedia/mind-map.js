(function () {
    const svgNamespace = 'http://www.w3.org/2000/svg';
    const colors = ['#197a70', '#a36b25', '#4c60a2', '#875592', '#ad5049', '#61803e', '#337a9e', '#86614b'];
    const root = {id: '', name_zh: '音乐百科全书', name_en: 'Music Encyclopedia'};

    function groupCategories(categories) {
        const groups = new Map();
        for (const category of categories) {
            const parent = category.parent_id || root.id;
            if (!groups.has(parent)) groups.set(parent, []);
            groups.get(parent).push(category);
        }
        for (const children of groups.values()) {
            children.sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0));
        }
        return groups;
    }

    function layout(groups, expanded, width) {
        const mobile = width < 640;
        const cardWidth = mobile ? Math.min(320, width - 52) : 228;
        const cardHeight = mobile ? 58 : 64;
        const leafHeight = 70;
        const rootWidth = mobile ? cardWidth : 222;
        const rootHeight = mobile ? 60 : 82;
        const row = Math.max(cardHeight, leafHeight) + 9;
        const center = {key: root.id, data: root, x: mobile ? 0 : -rootWidth / 2, y: mobile ? 0 : -rootHeight / 2,
            w: rootWidth, h: rootHeight};
        const nodes = new Map([[root.id, center]]);
        const branches = groups.get(root.id) || [];

        function visibleTree(data, color, ancestors, key = data.id) {
            const target = data.target_id || data.id;
            const children = groups.get(target);
            const isSafe = child => {
                const id = child.target_id || child.id;
                return id !== target && !ancestors.has(id);
            };
            const hasChildren = children?.some(isSafe);
            const height = hasChildren && !data.target_id ? cardHeight : leafHeight;
            const node = {key, data, color, hasChildren, children: [], rows: 1, w: cardWidth, h: height};
            if (hasChildren && expanded.has(key)) {
                const path = new Set(ancestors).add(target);
                // Only descendants reached through a reference need a path-specific
                // instance key. Keep the original record for links and citations.
                const prefix = key === target ? '' : key + '/';
                node.children = children.filter(isSafe)
                    .map(child => visibleTree(child, color, path, prefix + child.id));
                if (node.children.length) node.rows = node.children.reduce((sum, child) => sum + child.rows, 0);
            }
            return node;
        }

        const trees = branches.map((data, index) => visibleTree(data, colors[index % colors.length], new Set()));
        function place(node, parent, x, y) {
            Object.assign(node, {parent, x, y});
            nodes.set(node.key, node);
        }

        if (mobile) {
            let top = rootHeight + 10;
            function stack(children, parent, depth) {
                for (const child of children) {
                    place(child, parent, depth * 23, top);
                    top += child.h + 8;
                    stack(child.children, child, depth + 1);
                }
            }
            stack(trees, center, 1);
        } else {
            function arrange(children, parent, depth, side, top) {
                for (const child of children) {
                    const offset = rootWidth / 2 + 53 + (depth - 1) * (cardWidth + 48);
                    const x = side === 1 ? offset : -offset - child.w;
                    const span = child.rows * row;
                    place(child, parent, x, top + (span - child.h) / 2);
                    arrange(child.children, child, depth + 1, side, top);
                    top += span;
                }
            }
            const leftCount = Math.floor(trees.length / 2);
            for (const [side, children] of [[-1, trees.slice(0, leftCount)], [1, trees.slice(leftCount)]]) {
                const height = children.reduce((sum, child) => sum + child.rows * row, 0);
                arrange(children, center, 1, side, -height / 2);
            }
        }

        return {nodes, bounds: boundsFor(nodes.values()), mobile};
    }

    function boundsFor(nodes) {
        const bounds = {left: Infinity, top: Infinity, right: -Infinity, bottom: -Infinity};
        for (const node of nodes) {
            bounds.left = Math.min(bounds.left, node.x);
            bounds.top = Math.min(bounds.top, node.y);
            bounds.right = Math.max(bounds.right, node.x + node.w);
            bounds.bottom = Math.max(bounds.bottom, node.y + node.h);
        }
        return bounds;
    }

    function drawLink(node, mobile) {
        const path = document.createElementNS(svgNamespace, 'path');
        const {parent, x, y, w, h} = node;
        const endY = y + h / 2;
        if (mobile) {
            const startX = parent.x + 9;
            path.setAttribute('d', `M ${startX} ${parent.y + parent.h} V ${endY - 6} Q ${startX} ${endY} ${startX + 6} ${endY} H ${x}`);
        } else {
            const right = x > parent.x;
            const startX = right ? parent.x + parent.w : parent.x;
            const startY = parent.y + parent.h / 2;
            const endX = right ? x : x + w;
            const middle = (startX + endX) / 2;
            path.setAttribute('d', `M ${startX} ${startY} C ${middle} ${startY} ${middle} ${endY} ${endX} ${endY}`);
        }
        path.setAttribute('stroke', mobile && parent.data === root ? 'currentColor' : node.color);
        return path;
    }

    function drawNode(node, options) {
        const item = document.createElement('div');
        const isRoot = node.data === root;
        item.className = isRoot ? 'mind-map-node mind-map-root' : 'mind-map-node';
        item.dataset.nodeId = node.key;
        item.dataset.categoryId = node.data.id;
        if (node.data.target_id) item.dataset.referenceTarget = node.data.target_id;
        if (options.selected) item.dataset.selected = '';
        item.style.transform = `translate(${node.x}px, ${node.y}px)`;
        item.style.width = `${node.w}px`;
        item.style.height = `${node.h}px`;
        if (node.color) item.style.setProperty('--map-branch', node.color);

        const name = document.createElement(isRoot ? 'div' : 'a');
        name.className = 'mind-map-node-name';
        if (!isRoot) {
            name.href = options.categoryUrl(node.data);
            name.title = [node.data.name_zh, node.data.name_en].filter(Boolean).join(' / ');
        }
        if (options.selected) name.setAttribute('aria-current', 'location');
        for (const [className, value, language] of [
            ['mind-map-zh', node.data.name_zh, 'zh-CN'],
            ['mind-map-en', node.data.name_en, 'en'],
        ]) {
            if (!value) continue;
            const title = document.createElement('span');
            title.className = className;
            title.lang = language;
            title.textContent = value;
            name.append(title);
        }
        item.append(name);
        if (!isRoot && node.hasChildren) {
            const toggle = document.createElement('button');
            toggle.type = 'button';
            toggle.className = 'mind-map-toggle';
            toggle.textContent = options.expanded ? '−' : '+';
            toggle.setAttribute('aria-expanded', String(options.expanded));
            toggle.setAttribute('aria-label', `${options.expanded ? '折叠' : '展开'}${node.data.name_zh}`);
            item.append(toggle);
        }
        if (!isRoot && (!node.hasChildren || node.data.target_id)) {
            const status = document.createElement('span');
            status.className = 'mind-map-node-status';
            status.textContent = node.data.browse_label || (node.data.target_id ? '引用 ↗' : '暂无下级分类');
            name.append(status);
        }
        return item;
    }

    function enableGestures(viewport, changeCamera) {
        const pointers = new Map();
        let previous;
        let dragged = false;

        function point(event) {
            const box = viewport.getBoundingClientRect();
            return {x: event.clientX - box.left, y: event.clientY - box.top};
        }

        function gesture() {
            const [a, b] = pointers.values();
            return b ? {x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, distance: Math.hypot(a.x - b.x, a.y - b.y)} : a;
        }

        function startDrag() {
            for (const id of pointers.keys()) viewport.setPointerCapture(id);
            dragged = true;
            viewport.dataset.dragging = '';
        }

        viewport.addEventListener('pointerdown', event => {
            if (event.button !== 0) return;
            if (!event.target.closest('a, button')) event.preventDefault();
            if (!pointers.size) dragged = false;
            pointers.set(event.pointerId, point(event));
            if (pointers.size === 2) startDrag();
            previous = gesture();
        });
        viewport.addEventListener('pointermove', event => {
            if (!pointers.has(event.pointerId)) return;
            pointers.set(event.pointerId, point(event));
            const next = gesture();
            if (!dragged) {
                if (Math.hypot(next.x - previous.x, next.y - previous.y) < 6) return;
                startDrag();
            }
            const factor = previous.distance > 0 ? next.distance / previous.distance : 1;
            changeCamera(previous, next, factor);
            previous = next;
        });
        function finish(event) {
            if (!pointers.delete(event.pointerId)) return;
            previous = gesture();
            if (!pointers.size) delete viewport.dataset.dragging;
        }
        window.addEventListener('pointerup', finish);
        window.addEventListener('pointercancel', finish);
        viewport.addEventListener('dragstart', event => event.preventDefault());
        viewport.addEventListener('click', event => {
            if (dragged && event.detail && !pointers.size) {
                event.preventDefault();
                event.stopPropagation();
                dragged = false;
            }
        }, true);
        viewport.addEventListener('wheel', event => {
            if (!event.ctrlKey && !event.metaKey) return;
            event.preventDefault();
            const anchor = point(event);
            const delta = event.deltaY * (event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? viewport.clientHeight : 1);
            changeCamera(anchor, anchor, Math.exp(-delta / 470));
        }, {passive: false});
    }

    window.EncyclopediaMindMap = function mount(panel, categories, {locate, categoryUrl, resetLocation}) {
        const groups = groupCategories(categories);
        const byId = new Map(categories.map(category => [category.id, category]));
        const expanded = new Set();
        const browseGroups = new Map();
        let selected = locate;
        const seen = new Set([selected]);
        let parent = byId.get(selected)?.parent_id;
        while (parent && byId.has(parent) && !seen.has(parent)) {
            expanded.add(parent);
            seen.add(parent);
            parent = byId.get(parent).parent_id;
        }

        const stage = panel.querySelector('.mind-map-stage');
        const toolbar = panel.querySelector('.mind-map-toolbar');
        const dialog = panel.querySelector('dialog');
        const viewport = panel.querySelector('.mind-map-viewport');
        const links = panel.querySelector('.mind-map-links');
        const world = panel.querySelector('.mind-map-world');
        const labels = panel.querySelector('.mind-map-nodes');
        const zoomLabel = panel.querySelector('[data-map-scale]');
        const expandButton = panel.querySelector('[data-map-action="expand"]');
        const status = panel.querySelector('[data-map-status]');
        let scene;
        let scale = 1;
        let x = 0;
        let y = 0;
        let previousWidth = 0;
        let previousHeight = 0;

        const midpoint = () => ({x: viewport.clientWidth / 2, y: viewport.clientHeight / 2});

        function paint() {
            world.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
            const label = `${Math.round(scale * 100)}%`;
            if (zoomLabel.textContent !== label) zoomLabel.textContent = label;
        }

        function fitScale({left, right, top, bottom} = scene.bounds) {
            return Math.min(1, (viewport.clientWidth - 22) / (right - left),
                (viewport.clientHeight - 24) / (bottom - top));
        }

        function center(point, nextScale = scale) {
            const middle = midpoint();
            scale = nextScale;
            x = middle.x - point.x * scale;
            y = middle.y - point.y * scale;
            paint();
        }

        function nodeCenter(node) {
            return {x: node.x + node.w / 2, y: node.y + node.h / 2};
        }

        function fit(bounds = scene.bounds) {
            const {left, right, top, bottom} = bounds;
            center({x: (left + right) / 2, y: (top + bottom) / 2}, fitScale(bounds));
        }

        function changeCamera(from, to, factor) {
            const nextScale = Math.max(Math.min(.2, fitScale()), Math.min(2.5, scale * factor));
            x = to.x - (from.x - x) / scale * nextScale;
            y = to.y - (from.y - y) / scale * nextScale;
            scale = nextScale;
            paint();
        }

        function render() {
            scene = layout(groups, expanded, viewport.clientWidth);
            const paths = document.createDocumentFragment();
            const items = document.createDocumentFragment();
            for (const node of scene.nodes.values()) {
                if (node.parent) paths.append(drawLink(node, scene.mobile));
                items.append(drawNode(node, {categoryUrl, selected: selected === node.key,
                    expanded: expanded.has(node.key)}));
            }
            links.replaceChildren(paths);
            labels.replaceChildren(items);
        }

        function clearBrowseChildren(parentId) {
            if (!browseGroups.has(parentId)) return;
            const {original, added} = browseGroups.get(parentId);
            for (const node of added) {
                clearBrowseChildren(node.id);
                expanded.delete(node.id);
                byId.delete(node.id);
            }
            if (original.length) groups.set(parentId, original);
            else groups.delete(parentId);
            browseGroups.delete(parentId);
        }

        function setBrowseChildren(parentId, children, selectedId, {fitResults = false} = {}) {
            if (!byId.has(parentId)) return;
            clearBrowseChildren(parentId);
            // Index results can have their own hierarchy, e.g. a cycle and its songs.
            for (const [id, added] of groupCategories(children)) {
                const original = groups.get(id) || [];
                browseGroups.set(id, {original, added});
                groups.set(id, [...original, ...added]);
                for (const node of added) byId.set(node.id, node);
                expanded.add(id);
            }
            selected = selectedId || parentId;
            if (!viewport.clientWidth || !viewport.clientHeight) return;
            render();
            const target = scene.nodes.get(selected);
            if (fitResults && children.length) {
                const results = [scene.nodes.get(parentId), ...children.map(child => scene.nodes.get(child.id))];
                const bounds = boundsFor(results.filter(Boolean));
                // Keep large result sets readable, even if they need panning.
                if (fitScale(bounds) >= .8) return fit(bounds);
                // A long cycle may fit horizontally even when its full height would shrink the labels.
                const widthScale = Math.min(1, (viewport.clientWidth - 22) / (bounds.right - bounds.left));
                if (target && widthScale >= .8) {
                    const middleY = scene.mobile && !selectedId
                        ? bounds.top + (midpoint().y - 12) / widthScale : nodeCenter(target).y;
                    return center({x: (bounds.left + bounds.right) / 2, y: middleY}, widthScale);
                }
            }
            if (target) center(nodeCenter(target), scene.mobile ? .95 : 1);
        }

        function reveal(node) {
            const point = nodeCenter(node);
            const screenX = x + point.x * scale;
            const screenY = y + point.y * scale;
            const insetX = Math.min(midpoint().x, node.w * scale / 2 + 9);
            const insetY = Math.min(midpoint().y, node.h * scale / 2 + 9);
            x += Math.max(insetX, Math.min(viewport.clientWidth - insetX, screenX)) - screenX;
            y += Math.max(insetY, Math.min(viewport.clientHeight - insetY, screenY)) - screenY;
            paint();
        }

        function revealBranch(node) {
            const bounds = boundsFor([node, ...node.children]);
            const available = fitScale(bounds);
            if (available >= scale) {
                reveal({x: bounds.left, y: bounds.top, w: bounds.right - bounds.left, h: bounds.bottom - bounds.top});
            } else if (scale <= 1 && available >= .8) {
                // Fit a short branch without shrinking long lists or overriding a zoomed-in view.
                fit(bounds);
            } else {
                reveal(node.children[0]);
            }
        }

        labels.addEventListener('click', event => {
            const button = event.target.closest('.mind-map-toggle');
            if (!button) return;
            const id = button.closest('[data-node-id]').dataset.nodeId;
            const opening = !expanded.has(id);
            const node = scene.nodes.get(id);
            const before = nodeCenter(node);
            if (opening) expanded.add(id);
            else expanded.delete(id);
            render();
            const after = nodeCenter(scene.nodes.get(id));
            x += (before.x - after.x) * scale;
            y += (before.y - after.y) * scale;
            paint();
            const replacement = [...labels.children].find(node => node.dataset.nodeId === id).querySelector('button');
            replacement.focus({preventScroll: true});
            if (opening) revealBranch(scene.nodes.get(id));
            status.textContent = `${opening ? '已展开' : '已折叠'}${node.data.name_zh}`;
        });

        labels.addEventListener('focusin', event => {
            if (!event.target.matches(':focus-visible')) return;
            const item = event.target.closest('[data-node-id]');
            if (item) reveal(scene.nodes.get(item.dataset.nodeId));
        });

        const actions = {
            in() { const anchor = midpoint(); changeCamera(anchor, anchor, 1.25); },
            out() { const anchor = midpoint(); changeCamera(anchor, anchor, .8); },
            fit,
            center() { center(nodeCenter(scene.nodes.get(root.id))); },
            reset() {
                selected = undefined;
                expanded.clear();
                for (const parentId of browseGroups.keys()) clearBrowseChildren(parentId);
                resetLocation();
                render();
                fit();
                status.textContent = '已恢复初始视图';
            },
            expand() {
                if (dialog.open) {
                    dialog.close();
                } else {
                    dialog.append(stage);
                    dialog.showModal();
                    expandButton.textContent = '退出大画布';
                    expandButton.setAttribute('aria-expanded', 'true');
                    expandButton.focus({preventScroll: true});
                }
            },
        };
        if (typeof dialog.showModal !== 'function') expandButton.hidden = true;
        dialog.addEventListener('close', () => {
            panel.prepend(stage);
            expandButton.textContent = '大画布';
            expandButton.setAttribute('aria-expanded', 'false');
            expandButton.focus({preventScroll: true});
        });
        toolbar.addEventListener('click', event => {
            const action = event.target.closest('[data-map-action]')?.dataset.mapAction;
            if (action) actions[action]();
        });
        viewport.addEventListener('keydown', event => {
            if (event.target !== viewport) return;
            const steps = {ArrowUp: [0, 55], ArrowDown: [0, -55], ArrowLeft: [55, 0], ArrowRight: [-55, 0]};
            if (steps[event.key]) {
                const [dx, dy] = steps[event.key];
                x += dx;
                y += dy;
                paint();
            } else if (event.key === '+') actions.in();
            else if (event.key === '-') actions.out();
            else if (event.key === 'Home') actions.center();
            else return;
            event.preventDefault();
        });

        function resize() {
            const width = viewport.clientWidth;
            const height = viewport.clientHeight;
            if (!width || !height || (width === previousWidth && height === previousHeight)) return;
            const oldMobile = scene?.mobile;
            const first = !scene;
            const selectedNode = first ? null : scene.nodes.get(selected);
            const oldAnchor = first ? null : nodeCenter(selectedNode || scene.nodes.get(root.id));
            render();
            if (first || oldMobile !== scene.mobile) {
                const target = scene.nodes.get(selected);
                if (target) center(nodeCenter(target), scene.mobile ? .95 : 1);
                else fit();
            } else {
                const nextAnchor = nodeCenter(scene.nodes.get(selected) || scene.nodes.get(root.id));
                x += (width - previousWidth) / 2 + (oldAnchor.x - nextAnchor.x) * scale;
                y += (height - previousHeight) / 2 + (oldAnchor.y - nextAnchor.y) * scale;
                paint();
            }
            previousWidth = width;
            previousHeight = height;
        }

        resize();
        new ResizeObserver(resize).observe(viewport);
        enableGestures(viewport, changeCamera);
        return {setBrowseChildren};
    };
})();
