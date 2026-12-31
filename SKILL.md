---
name: doc-reader-pad
description: >-
  Opens any Markdown plan (e.g. implementation_plan.md, walkthrough.md) or text document
  in a local real-time voice reader + scratchpad with 1:1 word highlighting, persistent MP3
  disk cache (Marek PL + Guy EN), and LMB rubber-band joystick control (right=faster,
  left=slower, up=pause/resume, down=rewind). Use automatically when the user asks to
  read a plan/document aloud or right after generating a /plan artifact.
license: MIT
metadata:
  version: 1.0.0
---

# doc-reader-pad

Launch the local voice reader & scratchpad for any `.md` / `.txt` file or the user's newest `/plan` artifact — zero copy-paste required.

## When to Use

- The user asks to listen to a plan, walkthrough, or Markdown file ("read this plan", "przeczytaj mi ten plan", "odpal czytnik").
- Right after generating an `implementation_plan.md` via `/plan` when the user wants audio review.

## How to Launch

Run `scripts/doc_reader_pad.py` relative to this skill directory (optional `edge-tts` enables persistent disk-cached Marek PL & Guy EN neural voices):

```bash
# Auto-load newest Antigravity plan + built-in scratchpad
python scripts/doc_reader_pad.py

# Open a specific Markdown or text file
python scripts/doc_reader_pad.py /path/to/implementation_plan.md --port 8766

# Clear cached MP3/JSON files
python scripts/doc_reader_pad.py --clear-cache
```

## Controls

- **Click anywhere on text:** Start / Pause
- **Click any word:** Jump and play from that word in 0 ms
- **Hold LMB (rubber-band compass):** Right = faster (`+delta`), Left = slower (`-delta`), Up = Pause/Resume, Down = Rewind with live target preview
- **Keyboard:** `Space` (Pause), `←` / `→` (Speed + HUD pop), `↓` (Rewind)
- **Notatnik tab:** Auto-saved local scratchpad (`~/.gemini/antigravity/doc_reader_notes.md`) with one-click **Read note**
