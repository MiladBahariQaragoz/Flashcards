/**
 * study.js — Study engine
 *
 * Drives one session: question → reveal → grade → next.
 *   Reveal:  click the card / Show answer / Space
 *   Grade:   → (right) moves the card up a box, ← (wrong) resets it to Box 1
 *
 * After each grade it flashes the box change and refreshes the folder-wide
 * mastery bar, so progress is visible immediately.
 */

const Study = (() => {

    let cards = [];
    let i = 0;
    let reviewed = 0, correct = 0, missed = 0;
    let revealed = false;
    let busy = false;
    let ctx = { tag: 'Study' };
    let toastTimer = null;

    // ── Session lifecycle ─────────────────────────────────────────
    function start(sessionCards, context) {
        cards = sessionCards;
        ctx = context || { tag: 'Study' };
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
    async function grade(right) {
        if (!revealed || busy) return;
        const card = cards[i];
        if (!card) return;

        busy = true;
        _disableGrade(true);

        try {
            const res = JSON.parse(await window.pywebview.api.answer_card(card.index, right));
            if (res.saveError) _saveWarning(res.saveError);

            reviewed++;
            right ? correct++ : missed++;
            _flashConsequence(right, res.newBox);
            App.refreshMastery();   // box moved → update the folder mastery bar

            i++;
            if (i >= cards.length) {
                await App.showDone({ reviewed, correct, missed, tag: ctx.tag });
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

        document.getElementById('prog-current').textContent = i + 1;
        document.getElementById('prog-total').textContent = cards.length;
        document.getElementById('track-fill').style.width =
            (cards.length ? (i / cards.length) * 100 : 0) + '%';

        cardEl.style.animation = 'none';
        void cardEl.offsetWidth;
        cardEl.style.animation = '';
    }

    function _setContent(raw) {
        const el = document.getElementById('card-content');
        const html = Renderer.renderMath(raw);
        el.innerHTML = html.trim() === ''
            ? '<span class="card__empty">this side is empty</span>'
            : html;
    }

    // ── Consequence toast (box movement only — no scheduling dates) ─
    function _flashConsequence(right, newBox) {
        let toast = document.getElementById('consequence');
        if (!toast) {
            toast = document.createElement('div');
            toast.id = 'consequence';
            document.getElementById('stage').appendChild(toast);
        }
        toast.className = 'consequence ' + (right ? 'consequence--got' : 'consequence--miss');
        toast.innerHTML = `<strong>${right ? 'Right' : 'Wrong'}</strong> → Box ${newBox}`;

        clearTimeout(toastTimer);
        toast.classList.remove('is-visible');
        void toast.offsetWidth;
        toast.classList.add('is-visible');
        toastTimer = setTimeout(() => toast.classList.remove('is-visible'), 1300);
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

    // ── Keyboard: Space reveal · → right · ← wrong · Esc exit ──────
    function _onKey(e) {
        if (!document.getElementById('screen-study').classList.contains('active')) return;
        if (e.repeat) return;

        const k = e.key;
        if (k === 'Escape') { e.preventDefault(); App.backToOverview(); return; }

        if (!revealed) {
            if (k === ' ' || k === 'Spacebar' || k === 'Enter' || e.code === 'Space') { e.preventDefault(); reveal(); }
            return;
        }
        if (k === 'ArrowRight') { e.preventDefault(); grade(true); }
        else if (k === 'ArrowLeft') { e.preventDefault(); grade(false); }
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
