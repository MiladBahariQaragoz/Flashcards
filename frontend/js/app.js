/**
 * app.js — Application controller
 *
 * Screen flow:
 *   open  →  overview  →  study  →  done  →  (back to) overview
 *
 * The overview is the hub: it exposes the primary "review what's due today"
 * action (backed by get_due_cards) plus per-box drilling. Finishing a session
 * returns here, not to the file picker — you stay inside your deck.
 *
 * All persistence and scheduling live in the Python backend; this file only
 * calls the exposed API and paints results.
 */

const App = (() => {

    // Remembers the last session so "Study again" can repeat it.
    let lastContext = null;

    // ── Screen navigation ─────────────────────────────────────────
    function _show(screenId) {
        document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
        document.getElementById(screenId)?.classList.add('active');
    }

    // ── Open a deck ───────────────────────────────────────────────
    async function openDeck() {
        const err = document.getElementById('open-error');
        err.hidden = true;

        try {
            const result = JSON.parse(await window.pywebview.api.pick_file());
            if (!result.success) {
                err.textContent = result.error || 'Could not open that file.';
                err.hidden = false;
                return;
            }
            await showOverview();
        } catch (e) {
            console.error('openDeck failed:', e);
            err.textContent = 'Could not open the file. Please try again.';
            err.hidden = false;
        }
    }

    // ── Deck overview ─────────────────────────────────────────────
    async function showOverview() {
        const errEl = document.getElementById('overview-error');
        errEl.hidden = true;

        let stats, due;
        try {
            stats = JSON.parse(await window.pywebview.api.get_stats());
            due = JSON.parse(await window.pywebview.api.get_due_cards());
        } catch (e) {
            console.error('showOverview failed:', e);
            errEl.textContent = 'Could not read the deck. Please reopen the file.';
            errEl.hidden = false;
            _show('screen-overview');
            return;
        }

        const total = stats.total || 0;
        const dueTotal = due.count || 0;
        const dueByBox = _countByBox(due.cards || []);

        // Header
        document.getElementById('overview-total').textContent =
            `${total} ${total === 1 ? 'card' : 'cards'}`;

        // Primary "due today" panel
        _paintDuePanel(total, dueTotal);

        // Box tiles
        _paintBoxes(stats.boxes || {}, dueByBox);

        _show('screen-overview');
    }

    function _paintDuePanel(total, dueTotal) {
        const countEl = document.getElementById('due-count');
        const labelEl = document.getElementById('due-label');
        const hintEl = document.getElementById('due-hint');
        const btn = document.getElementById('btn-study-due');

        countEl.textContent = dueTotal;

        if (total === 0) {
            countEl.textContent = '—';
            labelEl.textContent = 'no cards in this deck yet';
            hintEl.textContent = 'Add rows with Front and Back columns to your CSV, then reopen it.';
            btn.disabled = true;
            btn.textContent = 'Nothing to study';
        } else if (dueTotal === 0) {
            labelEl.textContent = 'all caught up';
            hintEl.textContent = 'Nothing is scheduled for today. Drill a box below if you want extra practice.';
            btn.disabled = true;
            btn.textContent = 'Nothing due';
        } else {
            labelEl.textContent = dueTotal === 1 ? 'card due today' : 'cards due today';
            hintEl.textContent = 'Reviews every card spaced repetition scheduled for now, across all boxes.';
            btn.disabled = false;
            btn.textContent = 'Start review';
        }
    }

    function _paintBoxes(boxCounts, dueByBox) {
        const grid = document.getElementById('boxes-grid');
        grid.innerHTML = '';

        for (let box = 1; box <= 5; box++) {
            const count = boxCounts[box] || 0;
            const dueHere = dueByBox[box] || 0;
            const empty = count === 0;

            const tile = document.createElement('button');
            tile.type = 'button';
            tile.className = 'box' + (empty ? ' box--empty' : '');
            tile.disabled = empty;
            tile.setAttribute('aria-label',
                `Box ${box}, ${count} ${count === 1 ? 'card' : 'cards'}` +
                (dueHere ? `, ${dueHere} due` : ''));

            tile.innerHTML = `
                <span class="box__n">${box}</span>
                <span class="box__count">${count}</span>
                <span class="box__unit">${count === 1 ? 'card' : 'cards'}</span>
                ${dueHere ? `<span class="box__due">${dueHere} due</span>` : `<span class="box__due box__due--none"></span>`}
            `;
            if (!empty) tile.addEventListener('click', () => startBoxSession(box));
            grid.appendChild(tile);
        }
    }

    // ── Session entry points ──────────────────────────────────────
    async function startDueSession() {
        try {
            const due = JSON.parse(await window.pywebview.api.get_due_cards());
            if (!due.count) { await showOverview(); return; }
            lastContext = { mode: 'due' };
            _beginStudy(due.cards, { tag: 'Due today' });
        } catch (e) {
            console.error('startDueSession failed:', e);
        }
    }

    async function startBoxSession(box) {
        const errEl = document.getElementById('overview-error');
        errEl.hidden = true;
        try {
            const res = JSON.parse(await window.pywebview.api.get_cards_by_box(box));
            if (!res.success) {
                errEl.textContent = res.error || 'Could not load that box.';
                errEl.hidden = false;
                return;
            }
            if (!res.count) { await showOverview(); return; }
            lastContext = { mode: 'box', box };
            _beginStudy(res.cards, { tag: `Box ${box}` });
        } catch (e) {
            console.error('startBoxSession failed:', e);
        }
    }

    function _beginStudy(cards, ctx) {
        document.getElementById('save-warning').hidden = true;
        _show('screen-study');
        Study.start(cards, ctx);
    }

    // ── Session complete ──────────────────────────────────────────
    function showDone(summary) {
        const { reviewed, correct, missed, tag } = summary;

        // "Due today" → "...cards due today."   "Box 3" → "...cards in Box 3."
        const where = tag === 'Due today' ? 'due today' : `in ${tag}`;
        document.getElementById('done-line').textContent =
            `You reviewed ${reviewed} ${reviewed === 1 ? 'card' : 'cards'} ${where}.`;

        const recap = document.getElementById('recap');
        recap.innerHTML = '';
        _recapTile(recap, reviewed, 'Reviewed', 'neutral');
        _recapTile(recap, correct, 'Got it', 'got');
        _recapTile(recap, missed, 'Missed', 'miss');
        if (reviewed > 0) {
            const pct = Math.round((correct / reviewed) * 100);
            _recapTile(recap, `${pct}%`, 'Accuracy', 'neutral');
        }

        _show('screen-done');
    }

    function _recapTile(container, value, label, tone) {
        const el = document.createElement('div');
        el.className = `recap__tile recap__tile--${tone}`;
        el.innerHTML = `<span class="recap__value">${value}</span><span class="recap__label">${label}</span>`;
        container.appendChild(el);
    }

    // ── Navigation helpers ────────────────────────────────────────
    function backToOpen() { lastContext = null; _show('screen-open'); }
    function backToOverview() { showOverview(); }

    async function studyAgain() {
        if (!lastContext) { await showOverview(); return; }
        if (lastContext.mode === 'due') return startDueSession();
        return startBoxSession(lastContext.box);
    }

    // ── Utilities ─────────────────────────────────────────────────
    function _countByBox(cards) {
        const acc = {};
        for (const c of cards) acc[c.Box] = (acc[c.Box] || 0) + 1;
        return acc;
    }

    // ── Wiring ────────────────────────────────────────────────────
    function init() {
        document.getElementById('btn-open').addEventListener('click', openDeck);
        document.getElementById('btn-open-another').addEventListener('click', backToOpen);
        document.getElementById('btn-study-due').addEventListener('click', startDueSession);
        document.getElementById('btn-back').addEventListener('click', backToOverview);
        document.getElementById('btn-done-again').addEventListener('click', studyAgain);
        document.getElementById('btn-done-overview').addEventListener('click', backToOverview);
    }

    document.addEventListener('DOMContentLoaded', init);

    return { openDeck, showOverview, startDueSession, startBoxSession, showDone, backToOverview, backToOpen, studyAgain };
})();
