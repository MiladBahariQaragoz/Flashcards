# FlashCard — Offline Math Study App

A lightweight, offline desktop flashcard application built for engineering students. Uses the **Leitner spaced-repetition system** to schedule reviews and **KaTeX** to render mathematical formulas natively — no internet required.

![Python](https://img.shields.io/badge/Python-3.10+-3776ab?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

---

## Features

- 📂 **CSV-based** — portable, editable in Excel/Notepad, no database needed
- 🧠 **Leitner spaced repetition** — 5-box system that schedules reviews at increasing intervals
- ∑ **KaTeX math rendering** — inline `$...$` and block `$$...$$` LaTeX, fully offline
- 💾 **Auto-save** — progress is written to the CSV after every card, preventing data loss
- 🖥️ **Native desktop window** — powered by pywebview, no browser needed
- 🌙 **Premium dark theme** — modern UI with smooth animations

## Quick Start

### 1. Install dependencies

```bash
pip install pywebview
```

### 2. Run the app

```bash
python main.py
```

### 3. Open a CSV file

Click **"Open CSV File"** and select any CSV with `Front` and `Back` columns. A sample deck is included at `sample_data/sample_cards.csv`.

## CSV Format

Only two columns are required — the app adds `Box` and `NextReviewDate` automatically:

| Column | Required | Description |
|--------|----------|-------------|
| `Front` | ✅ | Question text |
| `Back` | ✅ | Answer text |
| `Box` | Auto | Leitner level 1–5 (default: 1) |
| `NextReviewDate` | Auto | Next review date, YYYY-MM-DD (default: today) |

### Math Syntax

- **Inline math:** `$x^2 + y^2$`
- **Block math:** `$$\int_0^1 x \, dx = \frac{1}{2}$$`
- **Plain text** works too — math is optional

### Example CSV

```csv
Front,Back
"What is the derivative of $x^2$?","$2x$"
"State the quadratic formula","$$x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}$$"
"What is Euler's identity?","$$e^{i\pi} + 1 = 0$$"
```

A blank template is available at `sample_data/template.csv`.

## How It Works

The app uses the **Leitner system** with 5 boxes:

| Box | Correct → Next Review | Incorrect → |
|-----|----------------------|-------------|
| 1 | +1 day → Box 2 | Box 1, +1 day |
| 2 | +1 day → Box 3 | Box 1, +1 day |
| 3 | +3 days → Box 4 | Box 1, +1 day |
| 4 | +7 days → Box 5 | Box 1, +1 day |
| 5 | +14 days (stay) | Box 1, +1 day |

Each session shows only cards that are **due today**. Cards you know well get pushed to higher boxes and appear less frequently.

## Project Structure

```
FlashCard/
├── main.py                    # Entry point (pywebview window + API)
├── backend/
│   ├── csv_handler.py         # CSV load/save/validation
│   └── scheduler.py           # Leitner box logic & date scheduling
├── frontend/
│   ├── index.html             # UI shell (4 screens)
│   ├── css/style.css          # Dark theme styling
│   ├── js/
│   │   ├── app.js             # Screen navigation & file picking
│   │   ├── study.js           # Card review flow
│   │   └── renderer.js        # KaTeX math rendering
│   └── lib/                   # Local KaTeX bundle (offline)
├── tests/                     # pytest unit tests
└── sample_data/               # Example & template CSVs
```

## Running Tests

```bash
pip install pytest
python -m pytest tests/ -v
```

## Building a Standalone App

Produces a single `dist/FlashCard.exe` that runs without Python installed. The
frontend, KaTeX and its fonts are bundled inside, so the app stays fully offline.

```bash
pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name FlashCard ^
    --add-data "frontend;frontend" --hidden-import webview.platforms.edgechromium main.py
```

On macOS and Linux the `--add-data` separator is `:` instead of `;`, and the
hidden import becomes the backend for that platform (`webview.platforms.cocoa`
or `webview.platforms.qt`/`gtk`).

The app needs the WebView2 runtime, which ships with Windows 10 and 11. Study
times are kept in `%APPDATA%\FlashCard\time_log.json`, outside the app, so they
survive rebuilding.

## License

MIT
