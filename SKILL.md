---
name: doc-reader-pad
description: >-
  Opens any Markdown plan (e.g. implementation_plan.md, walkthrough.md) or text document
  in the local real-time voice reader + scratchpad inside the Antigravity browser pane
  (with a 1-click "↗ Aplikacja" button to pop it out into the native Windows desktop app
  doc-reader-pad.exe). ALWAYS launch this automatically right after creating an
  implementation_plan.md via /plan, or whenever the user asks to read a plan/document aloud.
license: MIT
metadata:
  version: 1.2.0
---

# doc-reader-pad

Automatically open generated `/plan` artifacts (`implementation_plan.md`, `walkthrough.md`) or any `.md` / `.txt` file right inside Antigravity's browser pane — with a built-in **↗ Aplikacja** button to pop out into the standalone native desktop window (`doc-reader-pad.exe`) whenever the user wants.

## Mandatory `/plan` Auto-Launch Rule

Whenever you finish writing an `implementation_plan.md` (for example during `/plan`):

1. Start the local reader daemon (pass the exact absolute path of the plan file):
   ```powershell
   python "$env:USERPROFILE\.gemini\config\skills\doc-reader-pad\scripts\doc_reader_pad.py" "<absolute-path-to-implementation_plan.md>" --no-open --port 8766
   ```
   *(Run with `IsDaemon: true` so it stays alive while the user reads.)*
2. Immediately open `http://127.0.0.1:8766/` in the Antigravity browser pane (via the `browser` subagent).
3. Inside the reader header, the user has a **↗ Aplikacja** button that pops the exact same plan out into the native desktop app (`doc-reader-pad.exe`) in 1 click.

## Controls

- **Click anywhere on text:** Start / Pause
- **Click any word:** Jump and play from that word in 0 ms
- **Hold LMB (rubber-band compass):** Right = faster (`+delta`), Left = slower (`-delta`), Up = Pause/Resume, Down = Rewind with live target preview
- **Keyboard:** `Space` (Pause), `←` / `→` (Speed + HUD pop), `↓` (Rewind)
- **Notatnik tab:** Auto-saved local scratchpad (`~/.gemini/antigravity/doc_reader_notes.md`) with one-click **Read note**
