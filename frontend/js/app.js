/**
 * app.js — Application controller
 *
 * Screen flow:  open → overview → study → done → (back to) overview
 *
 * The overview is the hub: pick a Leitner box to study. A folder-wide
 * "exam readiness" bar sits above every screen once a deck is loaded — it
 * aggregates box levels across all CSVs in the deck's folder (Box 1 dark →
 * Box 5 green), so progress across every exam deck is always in view.
 *
 * All persistence and scheduling live in the Python backend; this file only
 * calls the exposed API and paints results.
 */

const App = (() => {

    let lastBox = null;   // remembers the last studied box for "Study again"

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
            await refreshMastery();
            await showOverview();
        } catch (e) {
            console.error('openDeck failed:', e);
            err.textContent = 'Could not open the file. Please try again.';
            err.hidden = false;
        }
    }

    // ── Folder mastery bar (global, every screen) ─────────────────
    async function refreshMastery() {
        const bar = document.getElementById('mastery-bar');
        try {
            const p = JSON.parse(await window.pywebview.api.get_folder_progress());
            _paintMastery(p);
            bar.hidden = false;
        } catch (e) {
            console.error('refreshMastery failed:', e);
        }
    }

    function _paintMastery(p) {
        // Bar 1: the open deck only.
        _paintTrack('deck-track', p.deckBoxes || {}, p.deckTotal || 0);
        const dt = p.deckTotal || 0;
        document.getElementById('deck-files').textContent = `${dt} ${dt === 1 ? 'card' : 'cards'}`;

        // Bar 2: every deck in the folder.
        _paintTrack('folder-track', p.boxes || {}, p.total || 0);
        const total = p.total || 0;
        const files = p.files || 1;
        document.getElementById('folder-files').textContent =
            `${total} ${total === 1 ? 'card' : 'cards'} · ${files} ${files === 1 ? 'deck' : 'decks'}`;
    }

    function _paintTrack(trackId, boxes, total) {
        const track = document.getElementById(trackId);
        track.innerHTML = '';
        if (total === 0) {
            track.innerHTML = '<span class="seg seg--empty" style="width:100%"></span>';
            return;
        }
        for (let box = 1; box <= 5; box++) {
            const n = boxes[box] || 0;
            if (n === 0) continue;
            const seg = document.createElement('span');
            seg.className = `seg seg--l${box}`;
            seg.style.width = (n / total * 100) + '%';
            seg.title = `Box ${box}: ${n} ${n === 1 ? 'card' : 'cards'}`;
            track.appendChild(seg);
        }
    }

    // ── Deck overview ─────────────────────────────────────────────
    async function showOverview() {
        const errEl = document.getElementById('overview-error');
        errEl.hidden = true;

        let stats;
        try {
            stats = JSON.parse(await window.pywebview.api.get_stats());
        } catch (e) {
            console.error('showOverview failed:', e);
            errEl.textContent = 'Could not read the deck. Please reopen the file.';
            errEl.hidden = false;
            _show('screen-overview');
            return;
        }

        const total = stats.total || 0;
        document.getElementById('overview-total').textContent =
            `${total} ${total === 1 ? 'card' : 'cards'}`;
        _paintBoxes(stats.boxes || {});
        _show('screen-overview');
    }

    function _paintBoxes(boxCounts) {
        const grid = document.getElementById('boxes-grid');
        grid.innerHTML = '';

        for (let box = 1; box <= 5; box++) {
            const count = boxCounts[box] || 0;
            const empty = count === 0;

            const tile = document.createElement('button');
            tile.type = 'button';
            tile.className = 'box box--l' + box + (empty ? ' box--empty' : '');
            tile.disabled = empty;
            tile.setAttribute('aria-label', `Box ${box}, ${count} ${count === 1 ? 'card' : 'cards'}`);
            tile.innerHTML = `
                <span class="box__n">Box ${box}</span>
                <span class="box__count">${count}</span>
                <span class="box__unit">${count === 1 ? 'card' : 'cards'}</span>
            `;
            if (!empty) tile.addEventListener('click', () => startBoxSession(box));
            grid.appendChild(tile);
        }
    }

    // ── Session entry ─────────────────────────────────────────────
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
            lastBox = box;
            document.getElementById('save-warning').hidden = true;
            _show('screen-study');
            Study.start(res.cards, { tag: `Box ${box}` });
        } catch (e) {
            console.error('startBoxSession failed:', e);
        }
    }

    // ── Session complete ──────────────────────────────────────────
    function showDone(summary) {
        const { reviewed, correct, missed, tag } = summary;
        document.getElementById('done-line').textContent =
            `You reviewed ${reviewed} ${reviewed === 1 ? 'card' : 'cards'} in ${tag}.`;

        const recap = document.getElementById('recap');
        recap.innerHTML = '';
        _recapTile(recap, reviewed, 'Reviewed', 'neutral');
        _recapTile(recap, correct, 'Right', 'got');
        _recapTile(recap, missed, 'Wrong', 'miss');
        if (reviewed > 0) {
            _recapTile(recap, `${Math.round((correct / reviewed) * 100)}%`, 'Accuracy', 'neutral');
        }
        _show('screen-done');
    }

    function _recapTile(container, value, label, tone) {
        const el = document.createElement('div');
        el.className = `recap__tile recap__tile--${tone}`;
        el.innerHTML = `<span class="recap__value">${value}</span><span class="recap__label">${label}</span>`;
        container.appendChild(el);
    }

    // ── Navigation ────────────────────────────────────────────────
    function backToOpen() {
        lastBox = null;
        document.getElementById('mastery-bar').hidden = true;
        _show('screen-open');
    }
    function backToOverview() { showOverview(); }
    function studyAgain() {
        if (lastBox === null) return showOverview();
        return startBoxSession(lastBox);
    }

    // ── Wiring ────────────────────────────────────────────────────
    function init() {
        document.getElementById('btn-open').addEventListener('click', openDeck);
        document.getElementById('btn-open-another').addEventListener('click', backToOpen);
        document.getElementById('btn-back').addEventListener('click', backToOverview);
        document.getElementById('btn-done-again').addEventListener('click', studyAgain);
        document.getElementById('btn-done-overview').addEventListener('click', backToOverview);
    }
    document.addEventListener('DOMContentLoaded', init);

    return { openDeck, showOverview, startBoxSession, showDone, backToOverview, backToOpen, studyAgain, refreshMastery };
})();
