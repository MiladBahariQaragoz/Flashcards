# Offline Math Flashcard App — Project Guide

## Project Summary
A lightweight, offline desktop flashcard application for engineering students. Uses the **Leitner spaced-repetition system** and renders mathematical formulas via **KaTeX**. Built with a Python + pywebview backend and a vanilla HTML/CSS/JS frontend. Data is stored in portable CSV files.

## Architecture

```
FlashCard/
├── claude.md                  # This file — project instructions
├── 2026-04-15-offline-flashcard-app-design.md  # Original design spec
├── main.py                    # Entry point — launches pywebview window
├── backend/
│   ├── __init__.py
│   ├── csv_handler.py         # CSV read/write, column imputation
│   └── scheduler.py           # Leitner box logic & date scheduling
├── frontend/
│   ├── index.html             # Main HTML shell
│   ├── css/
│   │   └── style.css          # All styling
│   ├── js/
│   │   ├── app.js             # Main application controller
│   │   ├── study.js           # Study engine (card display, answer flow)
│   │   └── renderer.js        # KaTeX math rendering helper
│   └── lib/
│       ├── katex.min.js       # Local KaTeX bundle (offline)
│       ├── katex.min.css      # KaTeX styles
│       └── fonts/             # KaTeX fonts directory
├── tests/
│   ├── test_scheduler.py      # Unit tests for Leitner scheduling
│   └── test_csv_handler.py    # Unit tests for CSV parsing & imputation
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
