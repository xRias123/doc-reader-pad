---
name: doc-reader-pad
description: >-
  Opens any Markdown plan (e.g. implementation_plan.md, walkthrough.md) or text document
  in the native Windows desktop app (doc-reader-pad.exe) with 1:1 word highlighting,
  persistent MP3 disk cache (Marek PL + Guy EN), Notatnik scratchpad, and LMB rubber-band
  control. ALWAYS launch this automatically right after creating an implementation_plan.md
  via /plan, or whenever the user asks to read a plan/document aloud.
license: MIT
metadata:
  version: 1.1.0
---

# doc-reader-pad

Automatically open generated `/plan` artifacts (`implementation_plan.md`, `walkthrough.md`) or any `.md` / `.txt` file in the native desktop voice reader — zero copy-paste required.

## Mandatory `/plan` Auto-Launch Rule

Whenever you finish writing an `implementation_plan.md` (for example during `/plan`), **immediately launch the desktop app with that exact file path** in the same turn so the user can listen to the plan right away:

```powershell
# Windows (native desktop app — preferred)
Start-Process -FilePath "$env:USERPROFILE\.gemini\config\skills\doc-reader-pad\bin\doc-reader-pad.exe" -ArgumentList "`"<absolute-path-to-implementation_plan.md>`""
```

If `doc-reader-pad.exe` is not present (e.g. macOS/Linux), fall back to the cross-platform Python script:

```bash
python scripts/doc_reader_pad.py "<absolute-path-to-implementation_plan.md>" --port 8766
```

## Controls (for the user)

- **Click anywhere on text:** Start / Pause
- **Click any word:** Jump and play from that word in 0 ms
- **Hold LMB (rubber-band compass):** Right = faster (`+delta`), Left = slower (`-delta`), Up = Pause/Resume, Down = Rewind with live target preview
- **Keyboard:** `Space` (Pause), `←` / `→` (Speed + HUD pop), `↓` (Rewind)
- **Notatnik tab:** Auto-saved local scratchpad (`~/.gemini/antigravity/doc_reader_notes.md`) with one-click **Read note**
