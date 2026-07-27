# Offline Math Flashcard App — Project Guide

## Project Summary
A lightweight, offline desktop flashcard application for engineering students. Uses the **Leitner spaced-repetition system** and renders mathematical formulas via **KaTeX**. Built with a Python + pywebview backend and a vanilla HTML/CSS/JS frontend. Data is stored in portable CSV files.

The window header always shows which file is open, a checklist of every deck in that folder with its done state, and — during a session — a clock that counts only the time the app window is actually in front.

## Architecture

```
FlashCard/
├── claude.md                  # This file — project instructions
├── 2026-04-15-offline-flashcard-app-design.md  # Original design spec
├── main.py                    # Entry point — launches pywebview window
├── backend/
│   ├── __init__.py
│   ├── csv_handler.py         # CSV read/write, column imputation
│   ├── scheduler.py           # Leitner box logic & date scheduling
│   ├── deck_index.py          # Per-file mastery stats for the deck checklist
│   ├── time_log.py            # Active study time per deck, per iteration
│   └── window_focus.py        # Is this app's window the foreground window?
├── frontend/
│   ├── index.html             # Main HTML shell
│   ├── css/
│   │   └── style.css          # All styling
│   ├── js/
│   │   ├── app.js             # Main application controller
│   │   ├── study.js           # Study engine (card display, answer flow)
│   │   ├── timer.js           # Foreground-only active-time tracker
│   │   └── renderer.js        # KaTeX math rendering helper
│   └── lib/
│       ├── katex.min.js       # Local KaTeX bundle (offline)
│       ├── katex.min.css      # KaTeX styles
│       └── fonts/             # KaTeX fonts directory
├── tests/
│   ├── test_scheduler.py      # Unit tests for Leitner scheduling
│   ├── test_csv_handler.py    # Unit tests for CSV parsing & imputation
│   ├── test_deck_index.py     # Unit tests for the done threshold & folder scan
│   ├── test_time_log.py       # Unit tests for iteration timing records
│   └── test_window_focus.py   # Unit tests for the foreground-window check
└── sample_data/
    └── sample_cards.csv        # Example flashcard CSV for testing
```

## Tech Stack
- **Backend:** Python 3.10+, `pywebview` for native desktop window
- **Frontend:** HTML5, vanilla CSS, vanilla JavaScript
- **Math Rendering:** KaTeX (local bundle, fully offline)
- **Data:** CSV files (portable, no database)
- **Testing:** `pytest` for backend unit tests

## Key Conventions

### CSV Format
| Column         | Type   | Notes                                      |
|----------------|--------|--------------------------------------------|
| Front          | string | Question text. `$...$` inline, `$$...$$` block math |
| Back           | string | Answer text. Same math formatting          |
| Box            | int    | Leitner level 1–5. Auto-added, default 1   |
| NextReviewDate | string | `YYYY-MM-DD`. Auto-added, default today    |

### Leitner Schedule
| Box | Interval on Correct |
|-----|---------------------|
| 1   | +1 day              |
| 2   | +1 day              |
| 3   | +3 days             |
| 4   | +7 days             |
| 5   | +14 days            |

On **Incorrect**: reset to Box 1, due tomorrow.

### Deck Checklist
The header's top-right panel lists every `*.csv` in the open deck's folder. A deck is ticked as **done** when **more than 70%** of its cards sit in **Box 2 or higher** — the threshold lives in `backend/deck_index.py` (`DONE_THRESHOLD`, `MASTERED_BOX`). The tick is derived from the data, never toggled by hand. Selecting a row loads that deck. The active deck's numbers come from memory, so they move as answers are given; sibling decks are read once per load and cached.

### Study Time Tracking
One **iteration** is one study run carried through to the session summary. Runs left early are not recorded.

Only time the app window is in the foreground counts. `frontend/js/timer.js` decides that in order of authority:
1. `document.hidden` — minimized, so never counted.
2. The OS, via `is_app_foreground()` → `backend/window_focus.py`, polled about once a second. This is the deciding signal, because the embedded browser control reports `document.hasFocus()` as `false` even when the window is plainly in front (verified against WebView2).
3. `document.hasFocus()` or input in the last moment — used only where the OS cannot answer (non-Windows).

Times are recorded in `%APPDATA%\FlashCard\time_log.json` (`~/.local/share/FlashCard/time_log.json` elsewhere), keyed by absolute deck path. It sits outside the deck folders so study folders stay portable; deleting it loses timing history only, never card progress.

### Python ↔ JS Communication
- `pywebview` exposes a Python API class to the JS frontend via `window.pywebview.api`.
- All file I/O happens in Python; the frontend only calls API methods and receives JSON.

### Error Handling
1. Missing `Front`/`Back` headers → UI warning, no crash.
2. File locked by another process → non-fatal warning, progress cannot save.
3. Invalid LaTeX → KaTeX renders raw string in red (built-in behavior).

## Development Workflow

### Running
```bash
pip install pywebview
python main.py
```

### Testing
```bash
pip install pytest
pytest tests/ -v
```

### Packaging
```bash
pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name FlashCard \
    --add-data "frontend;frontend" --hidden-import webview.platforms.edgechromium main.py
```
Builds `dist/FlashCard.exe` (~36 MB), with the whole `frontend/` tree — KaTeX and its fonts included — packed inside. `_resource_path()` in `main.py` resolves those files from `sys._MEIPASS` when frozen. Build output (`dist/`, `build/`, `*.spec`) is ignored by git.

## Implementation Phases

### Phase 1: Backend Core
- [x] `backend/scheduler.py` — Leitner box transitions & date math
- [x] `backend/csv_handler.py` — CSV load, column imputation, save

### Phase 2: Python Entry Point
- [x] `main.py` — pywebview window, API class exposing backend to JS

### Phase 3: Frontend
- [x] `frontend/index.html` — HTML shell with file-select & study screens
- [x] `frontend/css/style.css` — Premium dark-mode styling
- [x] `frontend/js/app.js` — App controller, screen navigation
- [x] `frontend/js/study.js` — Study engine logic
- [x] `frontend/js/renderer.js` — KaTeX rendering helper

### Phase 4: KaTeX Bundle
- [x] Download and place local KaTeX files in `frontend/lib/`

### Phase 5: Testing
- [x] `tests/test_scheduler.py`
- [x] `tests/test_csv_handler.py`
- [x] `sample_data/sample_cards.csv`

### Phase 6: Folder Awareness & Timing
- [x] Open file name shown in the header on every screen
- [x] `backend/deck_index.py` — per-file mastery stats, 70% done rule
- [x] Deck checklist panel, top right, switches decks on click
- [x] `backend/time_log.py` — per-iteration active time, stored per user
- [x] `backend/window_focus.py` + `frontend/js/timer.js` — foreground-only clock
