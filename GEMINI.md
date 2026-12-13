# Instructions for any AI assistant working in this repo

This file is for Codex, Cursor, Gemini, Copilot, ChatGPT and any other assistant. Claude reads the same rules from `CLAUDE.md`.

1. **Read `CLAUDE.md` first.** It holds the owner's standing rules: the video polish gate, the never-repeat catalog, and the book and printable quality gate. They apply to you exactly as written.
2. **Books (Amazon KDP) and printables (Etsy)**, called **"the B line"** in the public DreamForge hub (`docs/LIBRARY.md` there points here). Never copy B line files, names or listings into the hub or any other public repo. the master plan is `kdp_golden_coast/PLAN.md`. What's live and the log of every past action is `kdp_golden_coast/STATUS.md`. Read both before you suggest or start anything, so you never redo finished work.
3. **When you finish a step:**
   - Mark it `[x]` in `PLAN.md` with the date and the proof (ISBN, ASIN, listing number or commit).
   - Add one line to the log in `STATUS.md`.
   - Commit and push in the same session.
   - For partial work, mark `[~]` and note what's left.
4. **Never weaken a quality gate** (`youtube/polish_gate.py`, `kdp_golden_coast/engine/quality_gate.py`) to get something through. Fix the product instead.
