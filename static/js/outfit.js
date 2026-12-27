/* Outfit Builder: turn the rows, spin a random look, pick sizes, total up. */
(function () {
    'use strict';

    var root = document.querySelector('.outfit');
    var form = document.getElementById('outfitForm');
    var spinButton = document.getElementById('outfitSpin');
    var hint = document.getElementById('outfitHint');
    var gears = document.querySelectorAll('.outfit__gear');
    var calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var STORE_KEY = 'mfOutfit';
    var saved = {};
    var turns = 0;

    try { saved = JSON.parse(sessionStorage.getItem(STORE_KEY)) || {}; } catch (e) { /* start fresh */ }

    function money(value) {
        return '৳' + value.toLocaleString('en-US', { maximumFractionDigits: 2 });
    }

    // Gear outline behind the clothes
    function gearPath(teeth) {
        var d = '';
        for (var i = 0; i < teeth; i++) {
            [[0, 90], [0.18, 104], [0.42, 104], [0.6, 90]].forEach(function (p) {
                var a = (i + p[0]) / teeth * 2 * Math.PI;
                d += (d ? 'L' : 'M') + (Math.cos(a) * p[1]).toFixed(1) + ' ' + (Math.sin(a) * p[1]).toFixed(1);
            });
        }
        return d + 'Z';
    }
    gears.forEach(function (gear) {
        gear.innerHTML = '<path d="' + gearPath(22) + '"/><circle r="74"/><circle r="22"/>';
    });

    var slots = JSON.parse(document.getElementById('outfitData').textContent).map(function (data) {
        var row = document.querySelector('.outfit__row[data-slot="' + data.id + '"]');
        var line = document.querySelector('.outfit__line[data-slot="' + data.id + '"]');
        var before = saved[data.id] || {};
        var slot = {
            id: data.id, items: data.items, row: row, line: line,
            size: before.size || '',
            index: Math.max(data.items.findIndex(function (item) { return item.id === before.item; }), 0)
        };
        var track = row.querySelector('.outfit__track');
        slot.nodes = data.items.map(function (item, i) {
            var node = document.createElement('div');
            var img = document.createElement('img');
            node.className = 'outfit__item';
            img.src = item.image;
            img.alt = item.name;
            img.draggable = false;
            node.appendChild(img);
            node.addEventListener('click', function () { if (i !== slot.index && !slot.swiped) go(slot, i); });
            track.appendChild(node);
            return node;
        });
        return slot;
    });

    // Shortest way round the wheel from the active item to item i
    function offsetOf(slot, i) {
        var n = slot.items.length;
        var d = ((i - slot.index) % n + n) % n;
        return d > n / 2 ? d - n : d;
    }

    function place(slot) {
        slot.nodes.forEach(function (node, i) {
            var d = offsetOf(slot, i);
            var c = Math.max(-2, Math.min(2, d));
            node.style.transform = 'translateX(calc(var(--step) * ' + c + ')) translateY(' + Math.abs(c) * 14 +
                'px) rotate(' + c * 11 + 'deg) scale(' + (d ? 0.8 : 1) + ')';
            node.classList.toggle('is-active', d === 0);
            node.classList.toggle('is-side', Math.abs(d) === 1);
            node.setAttribute('aria-hidden', d === 0 ? 'false' : 'true');
        });
    }

    function current(slot) { return slot.items[slot.index]; }

    function describe(slot) {
        var item = current(slot);
        var box = slot.line.querySelector('.outfit__sizes');
        var link = slot.line.querySelector('.outfit__name a');
        var available = item.sizes.filter(function (s) { return s.stock > 0; });
        // Keep the chosen size while browsing, if this item has it
        var chosen = available.some(function (s) { return s.size === slot.size; }) ? slot.size : '';
        if (item.sizes.length === 1) chosen = item.sizes[0].size;

        link.textContent = item.name;
        link.href = item.url;
        slot.line.querySelector('.outfit__price').textContent = money(item.price);
        slot.line.querySelector('[name=product_id]').value = item.id;
        slot.line.querySelector('[name=size]').value = chosen;
        if (chosen) slot.line.classList.remove('needs-size');

        box.textContent = '';
        item.sizes.forEach(function (s) {
            var button = document.createElement('button');
            button.type = 'button';
            button.className = 'outfit__size';
            button.textContent = s.size;
            button.disabled = s.stock <= 0;
            button.setAttribute('aria-pressed', String(s.size === chosen));
            if (s.stock <= 0) button.title = 'Sold out';
            button.addEventListener('click', function () {
                slot.size = s.size;
                refresh(slot);
                Array.prototype.forEach.call(box.children, function (b) { if (b.textContent === s.size) b.focus(); });
            });
            box.appendChild(button);
        });
    }

    function refresh(slot) {
        describe(slot);
        document.getElementById('outfitTotal').textContent = money(slots.reduce(function (sum, s) {
            return sum + current(s).price;
        }, 0));
        if (!document.querySelector('.outfit__line.needs-size')) hint.textContent = '';
        var state = {};
        slots.forEach(function (s) { state[s.id] = { item: current(s).id, size: s.size }; });
        try { sessionStorage.setItem(STORE_KEY, JSON.stringify(state)); } catch (e) { /* private mode */ }
    }

    function turnGears(direction) {
        turns += direction;
        gears.forEach(function (gear, i) {
            gear.style.transform = 'rotate(' + turns * 16.36 * (i ? -1 : 1) + 'deg)';
        });
    }

    function go(slot, index) {
        if (spinButton.disabled) return;
        var n = slot.items.length;
        index = (index % n + n) % n;
        turnGears(offsetOf(slot, index) < 0 ? -1 : 1);
        slot.index = index;
        place(slot);
        refresh(slot);
    }

    function spin() {
        if (spinButton.disabled) return;
        // Pick a different look from the one on screen where there is a choice
        var targets = slots.map(function (slot) {
            var n = slot.items.length;
            return n < 2 ? slot.index : (slot.index + 1 + Math.floor(Math.random() * (n - 1))) % n;
        });
        function finish() {
            root.classList.remove('is-spinning');
            spinButton.disabled = false;
            slots.forEach(function (slot, i) { slot.index = targets[i]; place(slot); refresh(slot); });
        }
        if (calm) { finish(); return; }

        spinButton.disabled = true;
        root.classList.add('is-spinning');
        // Each row makes at least 8 steps and stops on its target, top row first
        var left = slots.map(function (slot, i) {
            var n = slot.items.length;
            if (n < 2) return 0;
            var steps = ((targets[i] - slot.index) % n + n) % n;
            while (steps < 8 + i * 4) steps += n;
            return steps;
        });
        var timer = setInterval(function () {
            slots.forEach(function (slot, i) {
                if (!left[i]) return;
                left[i]--;
                slot.index = (slot.index + 1) % slot.items.length;
                place(slot);
            });
            turnGears(1);
            if (!left.some(Boolean)) { clearInterval(timer); finish(); }
        }, 120);
    }

    slots.forEach(function (slot) {
        var prev = slot.row.querySelector('.outfit__arrow--prev');
        var next = slot.row.querySelector('.outfit__arrow--next');
        if (prev) prev.addEventListener('click', function () { go(slot, slot.index - 1); });
        if (next) next.addEventListener('click', function () { go(slot, slot.index + 1); });

        var startX = null;
        slot.row.addEventListener('pointerdown', function (e) { startX = e.clientX; slot.swiped = false; });
        slot.row.addEventListener('pointerup', function (e) {
            if (startX === null || slot.items.length < 2) return;
            var moved = e.clientX - startX;
            startX = null;
            if (Math.abs(moved) < 40) return;
            slot.swiped = true; // so the click that follows does not turn the row again
            go(slot, slot.index + (moved < 0 ? 1 : -1));
        });
        slot.row.addEventListener('pointercancel', function () { startX = null; });
        place(slot);
        refresh(slot);
    });

    spinButton.addEventListener('click', spin);

    form.addEventListener('submit', function (e) {
        var missing = slots.filter(function (slot) { return !slot.line.querySelector('[name=size]').value; });
        slots.forEach(function (slot) { slot.line.classList.toggle('needs-size', missing.indexOf(slot) >= 0); });
        if (missing.length || spinButton.disabled) {
            e.preventDefault();
            if (missing.length) hint.textContent = 'Choose a size for each highlighted item.';
        }
    });
})();
