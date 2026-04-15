/**
 * app.js — Main application controller
 *
 * Manages screen transitions and orchestrates the high-level flow:
 *   1. File selection → load CSV
 *   2. Start study session (if due cards exist)
 *   3. Show completion / no-cards screen
 */

const App = (() => {

    let selectedBox = null;

    // ── Screen Navigation ─────────────────────────────────────────

    function _showScreen(screenId) {
        document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
        const target = document.getElementById(screenId);
        if (target) {
            target.classList.add('active');
        }
    }

    // ── File Selection ────────────────────────────────────────────

    async function pickFile() {
        const errorEl = document.getElementById('file-error');
        errorEl.style.display = 'none';

        try {
            const resultJson = await window.pywebview.api.pick_file();
            const result = JSON.parse(resultJson);

            if (!result.success) {
                errorEl.textContent = result.error;
                errorEl.style.display = 'block';
                return;
            }

            await _showBoxSelection();

        } catch (err) {
            console.error('Error picking file:', err);
            errorEl.textContent = 'Failed to open file. Please try again.';
            errorEl.style.display = 'block';
        }
    }

    // ── Session Management ────────────────────────────────────────

    async function _showBoxSelection() {
        const boxErrorEl = document.getElementById('box-error');
        boxErrorEl.style.display = 'none';
        await _populateStats('stats-grid-box-select');
        _showScreen('screen-box-select');
    }

    async function _startSession(box) {
        try {
            const cardsJson = await window.pywebview.api.get_cards_by_box(box);
            const cardsResult = JSON.parse(cardsJson);

            if (!cardsResult.success) {
                const boxErrorEl = document.getElementById('box-error');
                boxErrorEl.textContent = cardsResult.error || 'Unable to load cards for the selected box.';
                boxErrorEl.style.display = 'block';
                return;
            }

            selectedBox = box;

            if (cardsResult.count === 0) {
                await _showNoCardsForBox(box);
                return;
            }

            // Hide save warning from any previous session
            document.getElementById('save-warning').style.display = 'none';

            _showScreen('screen-study');
            Study.start(cardsResult.cards);

        } catch (err) {
            console.error('Error starting session:', err);
        }
    }

    async function showDone(answeredCount) {
        document.getElementById('done-message').textContent =
            `You reviewed ${answeredCount} card${answeredCount !== 1 ? 's' : ''} this session.`;

        await _populateStats('stats-grid');
        _showScreen('screen-done');
    }

    async function _showNoCardsForBox(box) {
        const subtitle = document.getElementById('no-cards-message');
        subtitle.textContent = `No cards are currently in Box ${box}. Choose another box to keep studying.`;
        await _populateStats('stats-grid-nodue');
        _showScreen('screen-no-cards');
    }

    async function _populateStats(gridId) {
        try {
            const statsJson = await window.pywebview.api.get_stats();
            const stats = JSON.parse(statsJson);
            const grid = document.getElementById(gridId);
            grid.innerHTML = '';

            _addStatCard(grid, stats.total, 'Total Cards');
            _addStatCard(grid, stats.due, 'Due Today');

            for (let box = 1; box <= 5; box++) {
                _addStatCard(grid, stats.boxes[box] || 0, `Box ${box}`);
            }
        } catch (err) {
            console.error('Error loading stats:', err);
        }
    }

    function _addStatCard(container, value, label) {
        const card = document.createElement('div');
        card.className = 'stat-card';
        card.innerHTML = `
            <div class="stat-value">${value}</div>
            <div class="stat-label">${label}</div>
        `;
        container.appendChild(card);
    }

    // ── Navigation Helpers ────────────────────────────────────────

    function goHome() {
        selectedBox = null;
        _showScreen('screen-file-select');
    }

    async function studyAgain() {
        if (selectedBox === null) {
            await _showBoxSelection();
            return;
        }
        await _startSession(selectedBox);
    }

    async function startBoxSession(box) {
        await _startSession(box);
    }

    // ── Public API ────────────────────────────────────────────────
    return { pickFile, goHome, studyAgain, showDone, startBoxSession };
})();
