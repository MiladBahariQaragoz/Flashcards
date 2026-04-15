# Offline Math Flashcard App - Design Spec

## Overview
A lightweight, offline desktop application for studying flashcards using the spaced-repetition Leitner system. It is designed specifically for engineering students, featuring native offline rendering of mathematical formulas via KaTeX. 

## Architecture
- **Backend:** Python script using `pywebview` to launch a native desktop window. Python handles all file I/O operations and scheduling logic.
- **Frontend:** HTML, CSS, and vanilla JavaScript for a fast, responsive UI. Uses local KaTeX bundles for rendering math.
- **Data Store:** CSV files. The app reads questions/answers and writes progress metadata back to the same CSV file to ensure portability.

## Data Flow (CSV Structure)
The system operates completely file-by-file. The parsed CSV will have the following structure:
- `Front`: Question text (supports single `$` for inline math, `$$` for block math).
- `Back`: Answer text (supports same math formatting).
- `Box`: The Leitner progression level (1-5). Added dynamically if not present. Default: 1.
- `NextReviewDate`: Scheduled review date (YYYY-MM-DD). Added dynamically if not present. Default: Today's date.

## Components
1. **File Selection UI:** 
   - A screen to choose the CSV file from the local file system.
2. **Study Engine:**
   - Filters cards where `NextReviewDate <= Today`.
   - Displays the "Front" of the card and a "Show Answer" button. 
   - Displays the "Back" and prompts for "Correct" or "Incorrect" input.
3. **Leitner Scheduler:**
   - On "Incorrect": Resets the card to Box 1, due Tomorrow (or Today).
   - On "Correct": Advances the piece to the next box (2 = +1 day, 3 = +3 days, 4 = +7 days, 5 = +14+ days).
   - Saves row changes directly to the CSV after each card decision to prevent data loss.

## Error Handling
1. **Malformed CSVs:** If the CSV lacks `Front` or `Back` headers, surface a clear UI warning instead of a crash.
2. **File Locks:** If the CSV is opened in Excel (locked file system), the app will display a non-fatal warning stating your progress cannot be saved until the file is closed.
3. **Syntax Errors in Math:** KaTeX handles invalid LaTeX gracefully, rendering the raw string in red instead of breaking the entire UI. 

## Testing
- Unit tests for the Leitner date scheduling (ensuring Box transitions correctly assign future dates based on a mocked "today").
- Unit tests for CSV parsing and column imputation (adding Box/Date correctly if missing).
- Manual UI testing of KaTeX rendering for math equations, file selection, and offline persistence.
