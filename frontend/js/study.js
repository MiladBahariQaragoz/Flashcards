/**
 * study.js — Study engine
 *
 * Drives one session: question → reveal → grade → next. Supports mouse and
 * keyboard, and after each grade flashes the scheduling consequence
 * ("Got it · Box 3 · in 3 days") so a mis-grade is immediately visible —
 * the closest thing to an undo without changing the backend contract.
 */

const Study = (() => {

    let cards = [];
    let i = 0;
    let reviewed = 0, correct = 0, missed = 0;
    let revealed = false;
    let busy = false;
    let ctx = { tag: 'Review' };
    let toastTimer = null;

    // ── Session lifecycle ─────────────────────────────────────────
    function start(sessionCards, context) {
        cards = sessionCards;
        ctx = context || { tag: 'Review' };
        i = 0; reviewed = 0; correct = 0; missed = 0;
        document.getElementById('session-tag').textContent = ctx.tag;
        _render();
    }

    // ── Reveal ────────────────────────────────────────────────────
    function reveal() {
        if (revealed) return;
        const card = cards[i];
        if (!card) return;

        _setContent(card.Back);
        document.getElementById('card-tag').textContent = 'Answer';
        document.getElementById('card').classList.add('is-revealed');
        document.getElementById('flip-hint').hidden = true;
        document.getElementById('btn-reveal').hidden = true;
        document.getElementById('grade').hidden = false;
        document.getElementById('kbd-hints').hidden = false;
        revealed = true;
    }

    // ── Grade ─────────────────────────────────────────────────────
    async function grade(gotIt) {
        if (!revealed || busy) return;
        const card = cards[i];
        if (!card) return;

        busy = true;
        _disableGrade(true);

        try {
            const res = JSON.parse(await window.pywebview.api.answer_card(card.index, gotIt));

            if (res.saveError) _saveWarning(res.saveError);

            reviewed++;
            gotIt ? correct++ : missed++;
            _flashConsequence(gotIt, res.newBox, res.nextReviewDate);

            i++;
            if (i >= cards.length) {
                App.showDone({ reviewed, correct, missed, tag: ctx.tag });
            } else {
                _render();
            }
        } catch (e) {
            console.error('grade failed:', e);
            _saveWarning('Something went wrong. That answer may not have been saved.');
        } finally {
            busy = false;
            _disableGrade(false);
        }
    }

    // ── Rendering ─────────────────────────────────────────────────
    function _render() {
        const card = cards[i];
        if (!card) return;

        revealed = false;
        _setContent(card.Front);
        document.getElementById('card-tag').textContent = 'Question';

        const cardEl = document.getElementById('card');
        cardEl.classList.remove('is-revealed');
        document.getElementById('flip-hint').hidden = false;
        document.getElementById('btn-reveal').hidden = false;
        document.getElementById('grade').hidden = true;
        document.getElementById('kbd-hints').hidden = true;

        // Progress: cards completed so far.
        document.getElementById('prog-current').textContent = i + 1;
        document.getElementById('prog-total').textContent = cards.length;
        const pct = cards.length ? (i / cards.length) * 100 : 0;
        document.getElementById('track-fill').style.width = pct + '%';

        // Re-trigger entrance animation.
        cardEl.style.animation = 'none';
        void cardEl.offsetWidth;
        cardEl.style.animation = '';
    }

    function _setContent(raw) {
        const el = document.getElementById('card-content');
        const html = Renderer.renderMath(raw);
        if (html.trim() === '') {
            el.innerHTML = '<span class="card__empty">this side is empty</span>';
        } else {
            el.innerHTML = html;
        }
    }

    // ── Consequence toast ─────────────────────────────────────────
    function _flashConsequence(gotIt, newBox, nextReviewDate) {
        let toast = document.getElementById('consequence');
        if (!toast) {
            toast = document.createElement('div');
            toast.id = 'consequence';
            toast.className = 'consequence';
            document.getElementById('stage').appendChild(toast);
        }
        const when = _relativeDay(nextReviewDate);
        toast.className = 'consequence ' + (gotIt ? 'consequence--got' : 'consequence--miss');
        toast.innerHTML =
            `<strong>${gotIt ? 'Got it' : 'Missed'}</strong> → Box ${newBox} · review ${when}`;

        // Restart the show/fade animation.
        clearTimeout(toastTimer);
        toast.classList.remove('is-visible');
        void toast.offsetWidth;
        toast.classList.add('is-visible');
        toastTimer = setTimeout(() => toast.classList.remove('is-visible'), 1500);
    }

    function _relativeDay(iso) {
        const target = new Date(iso + 'T00:00:00');
        const n = new Date();
        const today = new Date(n.getFullYear(), n.getMonth(), n.getDate());
        const days = Math.round((target - today) / 86400000);
        if (days <= 0) return 'today';
        if (days === 1) return 'tomorrow';
        return `in ${days} days`;
    }

    // ── UI helpers ────────────────────────────────────────────────
    function _saveWarning(msg) {
        document.getElementById('save-warning-text').textContent = msg;
        document.getElementById('save-warning').hidden = false;
    }

    function _disableGrade(disabled) {
        document.getElementById('btn-got').disabled = disabled;
        document.getElementById('btn-miss').disabled = disabled;
    }

    // ── Keyboard ──────────────────────────────────────────────────
    function _onKey(e) {
        if (!document.getElementById('screen-study').classList.contains('active')) return;
        if (e.repeat) return;

        const k = e.key;
        if (k === 'Escape') { e.preventDefault(); App.backToOverview(); return; }

        if (!revealed) {
            if (k === ' ' || k === 'Enter') { e.preventDefault(); reveal(); }
            return;
        }
        // Revealed: grade only via explicit keys (never Space, to avoid mis-grades).
        if (k === '1' || k === 'ArrowLeft' || k === 'j') { e.preventDefault(); grade(false); }
        else if (k === '2' || k === 'ArrowRight' || k === 'k') { e.preventDefault(); grade(true); }
    }

    // ── Wiring ────────────────────────────────────────────────────
    function init() {
        document.getElementById('btn-reveal').addEventListener('click', reveal);
        document.getElementById('card').addEventListener('click', reveal);
        document.getElementById('btn-got').addEventListener('click', () => grade(true));
        document.getElementById('btn-miss').addEventListener('click', () => grade(false));
        document.addEventListener('keydown', _onKey);
    }
    document.addEventListener('DOMContentLoaded', init);

    return { start, reveal, grade };
})();
