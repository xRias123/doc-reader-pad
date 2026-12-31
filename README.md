<div align="center">

<img src="assets/hero-banner.svg" alt="doc-reader-pad — Live Word-Synced Voice Reader & Scratchpad with LMB Rubber-Band Control" width="100%" />

<br /><br />

# doc-reader-pad

**Read AI plans, Markdown docs, and your own notes aloud — synced 1:1 to every spoken word.**  
Synthesizes once into a persistent local MP3 disk cache so speed changes (`0.5x–3.0x`), pausing, rewinding, and clicking any word happen in **0 ms**.

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg?style=flat-square" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.9+" />
  <img src="https://img.shields.io/badge/launcher-Rust%20native%20.exe-F97316?style=flat-square&logo=rust&logoColor=white" alt="Rust Launcher" />
  <a href="docs/TEST_REPORT.md"><img src="https://img.shields.io/badge/tests-7%2F7%20passing-10B981?style=flat-square" alt="7/7 tests passing" /></a>
  <img src="https://img.shields.io/badge/Agent%20Skills-Antigravity%20%7C%20Claude%20%7C%20Codex%20%7C%20Cursor-F59E0B?style=flat-square" alt="Agent Skills Compatible" />
</p>

</div>

---

## 🎯 LMB Rubber-Band & Keyboard Controls

<div align="center">
  <img src="assets/gesture-diagram.svg" alt="doc-reader-pad gesture and keyboard control diagram" width="100%" />
</div>

---

## ✨ Key Features

- **1:1 Exact Word Synchronization:** Uses `edge-tts` `WordBoundary` timestamps with monotonic word alignment so punctuation, numbers, and hyphenated tokens never drift.
- **Persistent Disk Cache (0 ms reactions):** Each document + voice is synthesized **once** into `~/.gemini/antigravity/doc_reader_cache/`. Speed (`playbackRate` with `preservesPitch`), pause/resume, rewind, and clicking any word operate directly on the cached MP3 with **zero re-synthesis**.
- **Curated Neural Voices:** Clean 2-button toggle for **Marek Neural (PL)** and **Guy Neural (EN)**.
- **Built-in Scratchpad (`Notatnik`):** Write or paste notes directly in the app (auto-saved to `~/.gemini/antigravity/doc_reader_notes.md`) and read them aloud with one click.
- **Zero-Copy `/plan` Auto-Discovery + Drag & Drop:** Automatically discovers your latest Antigravity `.md` plans, or drop any `.md` / `.txt` file onto the window.
- **Responsive Keyboard HUD:** Pressing `←`, `→`, `↓`, or `Space` pops a clean center HUD indicator and highlights the active shortcut badge.
- **Native Rust Windows Launcher (`launcher/main.rs`):** Zero-crate Rust binary (`~245 KB`, no console window) for instant double-click launch outside your IDE.

---

## 📦 Install

### As an Agent Skill
```bash
npx skills add xRias123/doc-reader-pad
```

### Run Locally
```bash
pip install edge-tts
python scripts/doc_reader_pad.py
# Or open a specific Markdown file:
python scripts/doc_reader_pad.py path/to/plan.md
```

### Build Native Windows Desktop App (`.exe`, Rust + WebView2)
```bash
cd desktop
cargo build --release
# Output: desktop/target/release/doc-reader-pad.exe
```
Or download the pre-built **`doc-reader-pad.exe`** from [GitHub Releases](https://github.com/xRias123/doc-reader-pad/releases).

---

## 🧪 Automated Tests

Run the self-contained test suite:
```bash
python tests/test_doc_reader_pad.py
```

Latest verified results (**7/7 PASSED** — see [docs/TEST_REPORT.md](docs/TEST_REPORT.md)):

| # | Test Case | Status |
| :-: | :--- | :-: |
| 1 | `discover_docs` finds explicit `.md` file first | ✅ PASS |
| 2 | `GET /` serves full UI + Notatnik | ✅ PASS |
| 3 | `GET /api/docs` returns docs & curated voices (`Marek PL` + `Guy EN`) | ✅ PASS |
| 4 | `GET /api/doc?idx=0` returns exact Markdown | ✅ PASS |
| 5 | `POST/GET /api/notes` persists scratchpad + `/api/audio/` blocks path traversal | ✅ PASS |
| 6 | `edge-tts` persistent disk cache + `WordBoundary` (< 5 ms cache hit) | ✅ PASS |

---

## 📄 License

[MIT](LICENSE) © 2026 [xRias123](https://github.com/xRias123)
