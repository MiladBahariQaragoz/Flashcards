/**
 * study.js — Study engine
 *
 * Manages the card queue during an active study session:
 *   - Tracks current card index in the due queue
 *   - Shows question → show answer → correct/incorrect flow
 *   - Communicates with python backend via pywebview API
 *   - Updates UI elements (progress, box badge, card content)
 */

const Study = (() => {

    let dueCards = [];
    let currentIndex = 0;
    let answeredCount = 0;

    /**
     * Start a study session with the given array of due cards.
     */
    function start(cards) {
        dueCards = cards;
        currentIndex = 0;
        answeredCount = 0;
        _updateProgress();
        _showCurrentCard();
    }

    /**
     * Show the answer side of the current card.
     */
    function showAnswer() {
        const card = dueCards[currentIndex];
        if (!card) return;

        const contentEl = document.getElementById('card-content');
        const labelEl = document.getElementById('card-label');

        contentEl.innerHTML = Renderer.renderMath(card.Back);
        labelEl.textContent = 'ANSWER';

        // Switch buttons
        document.getElementById('btn-show-answer').style.display = 'none';
        document.getElementById('answer-buttons').style.display = 'flex';

        // Add a subtle visual cue
        document.getElementById('flashcard').style.borderColor = 'var(--accent)';
    }

    /**
     * Process the user's answer (correct or incorrect).
     */
    async function answer(correct) {
        const card = dueCards[currentIndex];
        if (!card) return;

        // Disable buttons to prevent double-tap
        _setButtonsDisabled(true);

        try {
            // Call python backend
            const resultJson = await window.pywebview.api.answer_card(card.index, correct);
            const result = JSON.parse(resultJson);

            if (result.saveError) {
                _showSaveWarning(result.saveError);
            }

            answeredCount++;
            currentIndex++;

            if (currentIndex >= dueCards.length) {
                // Session complete
                App.showDone(answeredCount);
            } else {
                _updateProgress();
                _showCurrentCard();
            }
        } catch (err) {
            console.error('Error answering card:', err);
            _showSaveWarning('An unexpected error occurred. Your answer may not have been saved.');
        } finally {
            _setButtonsDisabled(false);
        }
    }

    // ── Private Helpers ───────────────────────────────────────────

    function _showCurrentCard() {
        const card = dueCards[currentIndex];
        if (!card) return;

        const contentEl = document.getElementById('card-content');
        const labelEl = document.getElementById('card-label');
        const flashcardEl = document.getElementById('flashcard');

        // Reset to question state
        contentEl.innerHTML = Renderer.renderMath(card.Front);
        labelEl.textContent = 'QUESTION';
        flashcardEl.style.borderColor = '';

        // Show "Show Answer" button, hide correct/incorrect
        document.getElementById('btn-show-answer').style.display = 'inline-flex';
        document.getElementById('answer-buttons').style.display = 'none';

        // Update box badge
        document.getElementById('current-box-badge').textContent = `Box ${card.Box}`;

        // Trigger card entrance animation
        flashcardEl.style.animation = 'none';
        void flashcardEl.offsetHeight; // force reflow
        flashcardEl.style.animation = 'slideUp 0.4s ease';
    }

    function _updateProgress() {
        document.getElementById('progress-current').textContent = currentIndex + 1;
        document.getElementById('progress-total').textContent = dueCards.length;

        const pct = dueCards.length > 0
            ? ((currentIndex) / dueCards.length) * 100
            : 0;
        document.getElementById('progress-bar-fill').style.width = pct + '%';
    }

    function _showSaveWarning(msg) {
        const banner = document.getElementById('save-warning');
        document.getElementById('save-warning-text').textContent = msg;
        banner.style.display = 'flex';
    }

    function _setButtonsDisabled(disabled) {
        document.getElementById('btn-correct').disabled = disabled;
        document.getElementById('btn-incorrect').disabled = disabled;
        document.getElementById('btn-show-answer').disabled = disabled;
    }

    return { start, showAnswer, answer };
})();
