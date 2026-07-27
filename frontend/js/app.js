/**
 * app.js — Application controller
 *
 * Screen flow:  open → overview → study → done → (back to) overview
 *
 * A global header sits above every screen once a deck is loaded:
 *   - the open file's name and its folder
 *   - the active-time clock for the running study session
 *   - a folder deck checklist (top right): every CSV next to the open deck,
 *     ticked once more than 70% of its cards sit in Box 2 or higher
 *   - two mastery bars (this deck, all decks) shading Box 1 dark → Box 5 green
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
            await _afterLoad(result);
        } catch (e) {
            console.error('openDeck failed:', e);
            err.textContent = 'Could not open the file. Please try again.';
            err.hidden = false;
        }
    }

    /** Switch to another deck in the same folder, straight from the checklist. */
    async function switchDeck(path) {
        _closeDeckPanel();
        _abandonTimer();
        try {
            const result = JSON.parse(await window.pywebview.api.open_deck_path(path));
            if (!result.success) {
                const errEl = document.getElementById('overview-error');
                errEl.textContent = result.error || 'Could not open that deck.';
                errEl.hidden = false;
                _show('screen-overview');
                return;
            }
            await _afterLoad(result);
        } catch (e) {
            console.error('switchDeck failed:', e);
        }
    }

    async function _afterLoad(result) {
        lastBox = null;
        _paintDeckIdentity(result.fileName, result.folderName);
        await refreshMastery();
        await refreshDeckList();
        await showOverview();
    }

    // ── Open file identity ────────────────────────────────────────
    function _paintDeckIdentity(fileName, folderName) {
        document.getElementById('deck-name').textContent = fileName || 'Untitled deck';
        document.getElementById('deck-folder').textContent = folderName ? `in ${folderName}` : '';
    }

    // ── Mastery bars (global, every screen) ───────────────────────
    async function refreshMastery() {
        const bar = document.getElementById('mastery-bar');
        try {
            const p = JSON.parse(await window.pywebview.api.get_folder_progress());
            _paintMastery(p);
            bar.hidden = false;
            // A box change can flip a deck's done state — keep an open
            // checklist in step with it.
            if (_panelOpen()) await refreshDeckList();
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

    // ── Folder deck checklist (top right) ─────────────────────────
    async function refreshDeckList() {
        try {
            const payload = JSON.parse(await window.pywebview.api.get_deck_files());
            _paintDeckList(payload);
        } catch (e) {
            console.error('refreshDeckList failed:', e);
        }
    }

    function _paintDeckList(payload) {
        const files = payload.files || [];
        const done = payload.doneCount || 0;

        document.getElementById('decks-score').textContent = `${done}/${files.length}`;
        document.getElementById('deckpanel-title').textContent =
            payload.folderName ? `Decks in ${payload.folderName}` : 'Decks in this folder';

        const list = document.getElementById('decklist');
        list.innerHTML = '';

        if (!files.length) {
            const empty = document.createElement('li');
            empty.className = 'decklist__empty';
            empty.textContent = 'No other CSV decks in this folder.';
            list.appendChild(empty);
            return;
        }

        files.forEach((file, i) => {
            list.appendChild(_deckRow(file, i));
        });
    }

    function _deckRow(file, i) {
        const row = document.createElement('li');
        row.className = 'deckrow'
            + (file.done ? ' deckrow--done' : '')
            + (file.isActive ? ' deckrow--active' : '');
        row.style.setProperty('--i', i);

        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'deckrow__btn';
        btn.setAttribute('aria-label',
            `${file.name}, ${file.percent}% in Box 2 or higher, ${file.done ? 'done' : 'not done'}`
            + (file.isActive ? ', currently open' : ''));

        btn.innerHTML = `
            <span class="deckrow__check" aria-hidden="true">
                <svg viewBox="0 0 14 14" fill="none">
                    <path d="M2.5 7.4 5.4 10.3 11.5 4.2" stroke="currentColor"
                          stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
            </span>
            <span class="deckrow__main">
                <span class="deckrow__name">${_escape(file.name)}</span>
                <span class="deckrow__meta">${_deckMeta(file)}</span>
            </span>
            <span class="deckrow__pct">${file.percent}%</span>
        `;

        if (!file.isActive) btn.addEventListener('click', () => switchDeck(file.path));
        else btn.disabled = true;

        row.appendChild(btn);
        return row;
    }

    function _deckMeta(file) {
        const parts = [`${file.mastered}/${file.total} in Box 2+`];
        if (file.runs > 0) {
            parts.push(`${file.runs} ${file.runs === 1 ? 'run' : 'runs'}`);
            parts.push(ActiveTimer.humanize(file.totalSeconds));
        } else {
            parts.push('not timed yet');
        }
        return _escape(parts.join(' · '));
    }

    function _panelOpen() {
        return !document.getElementById('deck-panel').hidden;
    }

    function _openDeckPanel() {
        document.getElementById('deck-panel').hidden = false;
        document.getElementById('btn-decks').setAttribute('aria-expanded', 'true');
        refreshDeckList();
    }

    function _closeDeckPanel() {
        document.getElementById('deck-panel').hidden = true;
        document.getElementById('btn-decks').setAttribute('aria-expanded', 'false');
    }

    function _toggleDeckPanel() {
        _panelOpen() ? _closeDeckPanel() : _openDeckPanel();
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
            _closeDeckPanel();
            _show('screen-study');
            Study.start(res.cards, { tag: `Box ${box}` });
            _startTimer();
        } catch (e) {
            console.error('startBoxSession failed:', e);
        }
    }

    // ── Active-time clock ─────────────────────────────────────────
    function _startTimer() {
        const clock = document.getElementById('clock');
        clock.hidden = false;
        ActiveTimer.start();
    }

    /** Stop the clock without recording — the run was left unfinished. */
    function _abandonTimer() {
        if (ActiveTimer.isRunning()) ActiveTimer.stop();
        document.getElementById('clock').hidden = true;
    }

    function _paintClock(seconds, counting) {
        document.getElementById('clock-time').textContent = ActiveTimer.format(seconds);
        document.getElementById('clock-state').textContent = counting ? 'on task' : 'paused';
        document.getElementById('clock').classList.toggle('clock--paused', !counting);
    }

    // ── Session complete ──────────────────────────────────────────
    async function showDone(summary) {
        const { reviewed, correct, missed, tag } = summary;
        const seconds = ActiveTimer.isRunning() ? ActiveTimer.stop() : 0;
        document.getElementById('clock').hidden = true;

        document.getElementById('done-line').textContent =
            `You reviewed ${reviewed} ${reviewed === 1 ? 'card' : 'cards'} in ${tag}.`;

        const recap = document.getElementById('recap');
        recap.innerHTML = '';
        _recapTile(recap, reviewed, 'Reviewed', 'neutral');
        _recapTile(recap, correct, 'Right', 'got');
        _recapTile(recap, missed, 'Wrong', 'miss');
        _recapTile(recap, ActiveTimer.format(seconds), 'Active time', 'neutral');
        if (reviewed > 0) {
            _recapTile(recap, `${Math.round((correct / reviewed) * 100)}%`, 'Accuracy', 'neutral');
        }

        _show('screen-done');
        await _recordTime(seconds, reviewed);
        await refreshDeckList();
    }

    /** Store this run's active time and report how it compares to the last one. */
    async function _recordTime(seconds, reviewed) {
        const strip = document.getElementById('done-time');
        const kicker = document.getElementById('done-kicker');
        strip.hidden = true;

        if (lastBox === null) return;

        try {
            const res = JSON.parse(
                await window.pywebview.api.record_study_time(seconds, reviewed, lastBox));

            kicker.textContent = `Iteration ${res.iteration} complete`;

            // The active time itself is already a recap tile — this line adds
            // the pace, the comparison with the last run, and the deck total.
            const parts = [];
            if (reviewed > 0) {
                parts.push(`<strong>${ActiveTimer.humanize(res.activeSeconds / reviewed)}</strong> per card`);
            }
            if (res.previousSeconds === null || res.previousSeconds === undefined) {
                parts.push('first timed run of this deck');
            } else {
                const delta = res.previousSeconds - res.activeSeconds;
                if (delta === 0) parts.push('same as the last run');
                else parts.push(`${ActiveTimer.humanize(Math.abs(delta))} ${delta > 0 ? 'faster' : 'slower'} than the last run`);
            }
            const history = res.history || {};
            if (history.count > 1) {
                parts.push(`${ActiveTimer.humanize(history.totalSeconds)} on this deck over ${history.count} runs`);
            }
            if (res.error) parts.push('time could not be saved');

            strip.innerHTML = parts.join(' <span class="timeline__sep">·</span> ');
            strip.hidden = false;
        } catch (e) {
            console.error('recordTime failed:', e);
        }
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
        _abandonTimer();
        _closeDeckPanel();
        document.getElementById('mastery-bar').hidden = true;
        _show('screen-open');
    }
    function backToOverview() {
        _abandonTimer();
        return showOverview();
    }
    function studyAgain() {
        if (lastBox === null) return showOverview();
        return startBoxSession(lastBox);
    }

    // ── Helpers ───────────────────────────────────────────────────
    function _escape(text) {
        return String(text).replace(/[&<>"']/g, c => (
            { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
        ));
    }

    // ── Wiring ────────────────────────────────────────────────────
    function init() {
        document.getElementById('btn-open').addEventListener('click', openDeck);
        document.getElementById('btn-open-another').addEventListener('click', backToOpen);
        document.getElementById('btn-back').addEventListener('click', backToOverview);
        document.getElementById('btn-done-again').addEventListener('click', studyAgain);
        document.getElementById('btn-done-overview').addEventListener('click', backToOverview);
        document.getElementById('btn-decks').addEventListener('click', _toggleDeckPanel);

        ActiveTimer.setTickHandler(_paintClock);

        // Click anywhere outside the checklist closes it.
        document.addEventListener('click', e => {
            if (!_panelOpen()) return;
            if (e.target.closest('.deckpick')) return;
            _closeDeckPanel();
        });

        // Escape closes the checklist first, before the study screen sees it.
        document.addEventListener('keydown', e => {
            if (e.key === 'Escape' && _panelOpen()) {
                e.stopPropagation();
                e.preventDefault();
                _closeDeckPanel();
                document.getElementById('btn-decks').focus();
            }
        }, true);
    }
    document.addEventListener('DOMContentLoaded', init);

    return {
        openDeck, switchDeck, showOverview, startBoxSession, showDone,
        backToOverview, backToOpen, studyAgain, refreshMastery, refreshDeckList,
    };
})();
