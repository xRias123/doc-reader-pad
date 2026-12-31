# Test Report — `doc-reader-pad`

- **Date:** 2026-12-31
- **Environment:** Windows 11 x64, Python `3.14.0`, `edge-tts`, Rust `rustc`
- **Command:** `python tests/test_doc_reader_pad.py`
- **Result:** **7 / 7 PASSED** (exit code `0`)

| # | Test Case | Result |
| :-: | :--- | :-: |
| 1 | `discover_docs` finds explicit `.md` file first | PASS |
| 2 | `GET /` serves full UI + Notatnik | PASS |
| 3 | `GET /api/docs` returns documents and curated voices (`Marek PL` + `Guy EN`) | PASS |
| 4 | `GET /api/doc?idx=0` returns exact Markdown | PASS |
| 5 | `POST/GET /api/notes` persists scratchpad to disk | PASS |
| 6 | `/api/audio/` rejects invalid / path-traversal keys | PASS |
| 7 | `edge-tts` persistent disk cache + `WordBoundary` (cache hit in 15.0 ms, 14,112 bytes MP3) | PASS |

## Native Launcher Build
- `rustc -O -o doc-reader-pad.exe launcher/main.rs` → succeeded (`245,248 bytes`, zero console window).
