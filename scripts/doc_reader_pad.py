#!/usr/bin/env python3
"""
doc-reader-pad: Ship-ready real-time Markdown & Notes voice reader with:
- Auto-discovery of Antigravity plans (~/.gemini/antigravity/brain/*/*.md)
- Built-in auto-saved Scratchpad / Notatnik (~/.gemini/antigravity/doc_reader_notes.md)
- Drag & drop .md/.txt files directly into the reader
- Curated male Microsoft Neural voices (Marek PL + Guy EN) with persistent disk MP3 cache
  and exact 1:1 WordBoundary alignment
- Click anywhere = Start/Pause; click any word = jump & read in 0ms
- Hold LMB -> translucent radial compass rubber-band (Right=faster, Left=slower, Up=pause, Down=rewind)
- Crisp visual HUD feedback for keyboard arrows (Left/Right/Down/Space)
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import os
import shutil
import subprocess
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

BRAIN_DIR = Path.home() / ".gemini" / "antigravity" / "brain"
CACHE_DIR = Path.home() / ".gemini" / "antigravity" / "doc_reader_cache"
NOTES_FILE = Path.home() / ".gemini" / "antigravity" / "doc_reader_notes.md"

try:
    import edge_tts  # type: ignore

    HAS_EDGE_TTS = True
except Exception:
    HAS_EDGE_TTS = False

NEURAL_VOICES = [
    {"id": "edge:pl-PL-MarekNeural", "short": "Marek PL", "voice": "pl-PL-MarekNeural"},
    {"id": "edge:en-US-GuyNeural", "short": "Guy EN", "voice": "en-US-GuyNeural"},
]


async def _synth_edge_async(text: str, voice: str) -> dict[str, Any]:
    comm = edge_tts.Communicate(text, voice, boundary="WordBoundary")
    audio_chunks: list[bytes] = []
    boundaries: list[dict[str, Any]] = []
    async for chunk in comm.stream():
        ctype = chunk.get("type")
        if ctype == "audio":
            audio_chunks.append(chunk["data"])
        elif ctype == "WordBoundary":
            boundaries.append(
                {
                    "text": chunk.get("text", ""),
                    "start_s": chunk.get("offset", 0) / 10_000_000.0,
                    "dur_s": chunk.get("duration", 0) / 10_000_000.0,
                }
            )
    b64 = base64.b64encode(b"".join(audio_chunks)).decode("ascii")
    return {"audio_b64": b64, "boundaries": boundaries}


def synth_edge_cached(text: str, voice: str) -> dict[str, Any]:
    """Synthesize full document ONCE and cache MP3 + WordBoundary JSON on disk."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(f"{voice}\n{text}".encode("utf-8")).hexdigest()[:24]
    mp3_path = CACHE_DIR / f"{key}.mp3"
    meta_path = CACHE_DIR / f"{key}.json"

    if mp3_path.is_file() and meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return {"cache_key": key, "cached": True, "boundaries": meta.get("boundaries", [])}

    data = asyncio.run(_synth_edge_async(text, voice))
    mp3_path.write_bytes(base64.b64decode(data["audio_b64"]))
    meta_path.write_text(json.dumps({"voice": voice, "boundaries": data["boundaries"]}), encoding="utf-8")
    return {"cache_key": key, "cached": False, "boundaries": data["boundaries"]}


def read_notes() -> str:
    if NOTES_FILE.is_file():
        return NOTES_FILE.read_text(encoding="utf-8", errors="replace")
    return "# Notatnik\n\nWpisz lub wklej tutaj dowolny tekst, a potem kliknij **Czytaj notatkę**.\n"


def save_notes(content: str) -> None:
    NOTES_FILE.parent.mkdir(parents=True, exist_ok=True)
    NOTES_FILE.write_text(content, encoding="utf-8")


HTML_APP = r"""<!DOCTYPE html>
<html lang="pl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>doc-reader-pad — Voice Reader &amp; Scratchpad</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible+Next:wght@400;600;700;800&family=Lexend:wght@400;600;700;800&display=swap" rel="stylesheet" />
<style>
  :root {
    --bg: #070a12; --panel: rgba(13, 19, 34, 0.84); --card: rgba(30, 41, 59, 0.62);
    --border: rgba(148, 163, 184, 0.16); --text: #f1f5f9; --muted: #94a3b8;
    --accent: #38bdf8; --accent2: #818cf8; --hi: #fde047; --green: #34d399; --red: #fb7185;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background: radial-gradient(circle at 18% 0%, rgba(56,189,248,0.09), transparent 42%),
                radial-gradient(circle at 86% 8%, rgba(129,140,248,0.09), transparent 42%),
                var(--bg);
    color: var(--text); height: 100vh; display: flex; flex-direction: column; overflow: hidden;
    user-select: none;
  }
  .top-progress { height: 3px; width: 100%; background: rgba(255,255,255,0.05); position: relative; z-index: 30; }
  .top-progress-fill {
    height: 100%; width: 0%; background: linear-gradient(90deg, var(--accent), var(--accent2), var(--green));
    transition: width 0.16s ease-out; box-shadow: 0 0 12px rgba(56,189,248,0.65);
  }
  header {
    background: var(--panel); backdrop-filter: blur(18px); -webkit-backdrop-filter: blur(18px);
    border-bottom: 1px solid var(--border);
    padding: 11px 20px; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; z-index: 20;
  }
  .brand {
    font-weight: 800; font-size: 15px; letter-spacing: -0.4px;
    background: linear-gradient(90deg, #38bdf8, #a5b4fc); -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    margin-right: 4px;
  }
  .seg {
    display: inline-flex; background: rgba(15,23,42,0.85); border: 1px solid var(--border);
    border-radius: 10px; padding: 3px; gap: 2px;
  }
  .seg button {
    border: none; background: transparent; color: var(--muted); padding: 5px 11px;
    border-radius: 7px; font-size: 12px; font-weight: 600; cursor: pointer; transition: all .15s;
  }
  .seg button.active { background: rgba(56,189,248,0.18); color: var(--accent); }
  .seg button:hover:not(.active) { color: var(--text); }

  select, button.ctrl {
    background: var(--card); color: var(--text); border: 1px solid var(--border);
    border-radius: 10px; padding: 7px 12px; font-size: 12.5px; cursor: pointer;
    transition: all 0.15s ease;
  }
  select { max-width: 230px; }
  button.ctrl:hover, select:hover { border-color: rgba(56,189,248,0.6); background: rgba(30,41,59,0.92); }
  button.primary {
    background: linear-gradient(135deg, #0284c7, #4f46e5); border: 1px solid rgba(56,189,248,0.5);
    color: #fff; border-radius: 10px; font-weight: 700; font-size: 12.5px; padding: 7px 16px;
    cursor: pointer; box-shadow: 0 4px 14px rgba(2,132,199,0.28); transition: all .15s;
  }
  button.primary:hover { filter: brightness(1.1); transform: translateY(-1px); }

  .pill {
    font-family: ui-monospace, Consolas, monospace; font-size: 12px; font-weight: 700; padding: 6px 12px;
    border-radius: 999px; background: rgba(52,211,153,0.12); border: 1px solid rgba(52,211,153,0.32); color: var(--green);
    transition: transform .14s ease, box-shadow .14s ease;
  }
  .pill.pulse { transform: scale(1.14); box-shadow: 0 0 18px rgba(52,211,153,0.55); }
  .eta-pill {
    font-family: ui-monospace, Consolas, monospace; font-size: 11.5px; padding: 6px 10px;
    border-radius: 999px; background: rgba(148,163,184,0.1); border: 1px solid var(--border); color: var(--muted);
  }
  .spacer { flex: 1; }

  .main-wrap { flex: 1; display: flex; overflow: hidden; position: relative; }
  #reader {
    flex: 1; overflow-y: auto; padding: 44px 24px 140px 24px; cursor: pointer;
  }
  #reader::-webkit-scrollbar { width: 8px; }
  #reader::-webkit-scrollbar-thumb { background: rgba(148,163,184,0.2); border-radius: 999px; }
  #reader-inner {
    position: relative;
    max-width: 780px; margin: 0 auto; line-height: 1.95; font-size: 21px;
    background: rgba(15, 23, 42, 0.44); border: 1px solid var(--border); border-radius: 20px;
    padding: 40px 48px; box-shadow: 0 24px 60px rgba(0,0,0,0.38);
  }
  /* GPU-accelerated word glider (Instant 0ms by default; smooth when .anim-on) */
  #wordPill {
    position: absolute; top: 0; left: 0; width: 0; height: 0; border-radius: 8px;
    background: var(--pill-solid, #E5A93C);
    pointer-events: none; z-index: 1; opacity: 0;
    will-change: transform, width, height, opacity;
    transition: none;
  }
  body.anim-on #wordPill {
    transition: transform 90ms cubic-bezier(0.22, 1, 0.36, 1),
                width 90ms cubic-bezier(0.22, 1, 0.36, 1),
                height 90ms cubic-bezier(0.22, 1, 0.36, 1),
                opacity 140ms ease;
  }
  /* Aperture / Moving-Page Mode ("Okienko") */
  #reader.aperture-mode {
    overflow: hidden !important;
    padding: 0 !important;
    position: relative;
  }
  #reader.aperture-mode #reader-inner {
    transition: none;
    will-change: transform;
    margin: 0;
  }
  body.anim-on #reader.aperture-mode #reader-inner {
    transition: transform 135ms cubic-bezier(0.22, 1, 0.36, 1);
  }
  #apertureOverlay {
    position: absolute; inset: 0; pointer-events: none; z-index: 15;
    display: none; align-items: center; justify-content: center;
  }
  #apertureOverlay.open { display: flex; }
  .ap-stack { position: relative; width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; }
  .ap-layer { position: absolute; pointer-events: none; color: var(--accent); display: none; }
  .ap-layer.on { display: block; }
  .ap-guides { width: 220px; height: 58px; }
  .ap-guides::before, .ap-guides::after {
    content: ""; position: absolute; left: 50%; transform: translateX(-50%);
    width: 26px; height: 2.5px; border-radius: 99px; background: currentColor; opacity: 0.78;
  }
  .ap-guides::before { top: -6px; }
  .ap-guides::after { bottom: -6px; }
  .ap-dot { width: 220px; height: 58px; }
  .ap-dot::before {
    content: ""; position: absolute; left: 50%; top: -9px; transform: translateX(-50%);
    width: 6px; height: 6px; border-radius: 50%; background: currentColor; opacity: 0.9;
  }
  .ap-horizon {
    width: 100%; height: 60px;
    border-top: 1px solid currentColor; border-bottom: 1px solid currentColor;
    opacity: 0.28;
  }
  .chip-row { display: flex; flex-wrap: wrap; gap: 5px; }
  .chip {
    background: rgba(15,23,42,0.7); color: var(--muted); border: 1px solid var(--border);
    border-radius: 7px; padding: 4px 8px; font-size: 11px; font-weight: 600; cursor: pointer;
    display: inline-flex; align-items: center; gap: 5px; transition: all .12s;
  }
  .chip:hover { color: var(--text); border-color: var(--accent); }
  .chip.on { background: rgba(56,189,248,0.18); color: var(--accent); border-color: var(--accent); }
  .swatch { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
  .blk {
    position: relative; z-index: 2; border-left: 3px solid transparent;
    padding: 4px 12px 4px 14px; margin-left: -17px; border-radius: 10px;
    transition: opacity 240ms ease, background 240ms ease, border-color 240ms ease;
  }
  #reader.focus-playing .blk { opacity: 0.45; }
  #reader.focus-playing .blk:hover { opacity: 0.85; }
  #reader.focus-playing .blk.active-blk {
    opacity: 1; background: rgba(56, 189, 248, 0.06); border-left-color: var(--accent);
  }
  #reader-inner h1, #reader-inner h2, #reader-inner h3 { color: #f8fafc; margin: 28px 0 12px; line-height: 1.3; letter-spacing: -0.3px; }
  #reader-inner h1:first-child { margin-top: 0; }
  #reader-inner h1 { font-size: 1.45em; border-bottom: 1px solid var(--border); padding-bottom: 12px; }
  #reader-inner h2 { font-size: 1.18em; color: var(--accent); }
  #reader-inner h3 { font-size: 1.02em; color: #a5b4fc; }
  #reader-inner p, #reader-inner li { margin-bottom: 12px; }
  #reader-inner ul { padding-left: 24px; }

  .w {
    position: relative; z-index: 2;
    display: inline; padding: 2px 4px; border-radius: 6px;
    transition: color 90ms ease, opacity 120ms ease;
    cursor: pointer;
  }
  .w:not(.active) { opacity: var(--dim-word, 1); }
  .w:hover { background: rgba(56,189,248,.16); }
  .w.active { color: #090d16; font-weight: 700; }
  .w.preview-rew { background: rgba(253,224,71,.24); outline: 1px solid var(--hi); color: #fef08a; }
  .w.done { color: #94a3b8; }

  /* Scratchpad / Notatnik panel */
  #notesView {
    flex: 1; display: none; flex-direction: column; align-items: center; padding: 36px 24px; overflow-y: auto;
  }
  #notesView.open { display: flex; }
  .notes-card {
    width: 100%; max-width: 780px; flex: 1; display: flex; flex-direction: column; gap: 12px;
    background: rgba(15, 23, 42, 0.55); border: 1px solid var(--border); border-radius: 20px; padding: 24px 28px;
  }
  .notes-bar { display: flex; justify-content: space-between; align-items: center; font-size: 12px; color: var(--muted); }
  #notesArea {
    flex: 1; width: 100%; min-height: 360px; resize: none; background: rgba(7,10,18,0.6);
    color: var(--text); border: 1px solid var(--border); border-radius: 12px; padding: 18px;
    font-family: ui-monospace, Consolas, "Inter", monospace; font-size: 15px; line-height: 1.7;
    outline: none; user-select: text;
  }
  #notesArea:focus { border-color: var(--accent); }

  aside#settings {
    width: 300px; background: var(--panel); backdrop-filter: blur(18px);
    border-left: 1px solid var(--border); padding: 20px; display: flex; flex-direction: column; gap: 16px; overflow-y: auto;
  }
  aside#settings.hidden { display: none; }
  .set-title { font-size: 13px; font-weight: 700; color: var(--text); }
  .set-group { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: var(--muted); }
  .set-group label { display: flex; justify-content: space-between; color: #cbd5e1; font-weight: 600; }
  input[type="range"] { width: 100%; accent-color: var(--accent); cursor: pointer; }
  .hint-box {
    background: rgba(30,41,59,0.55); border: 1px solid var(--border); border-radius: 12px;
    padding: 13px 14px; font-size: 12px; line-height: 1.7; color: var(--muted);
  }
  .hint-box strong { color: var(--text); }

  /* Responsive keyboard HUD toast */
  #hudToast {
    position: fixed; left: 50%; top: 50%; transform: translate(-50%, -50%) scale(0.86);
    background: rgba(11, 15, 25, 0.88); backdrop-filter: blur(14px);
    border: 1.5px solid var(--accent); border-radius: 16px; padding: 14px 26px;
    font-family: ui-monospace, Consolas, monospace; font-size: 20px; font-weight: 800; color: var(--text);
    box-shadow: 0 18px 50px rgba(0,0,0,0.55); pointer-events: none; z-index: 120;
    opacity: 0; transition: opacity .15s ease, transform .15s ease;
  }
  #hudToast.show { opacity: 1; transform: translate(-50%, -50%) scale(1); }

  /* Drag & drop overlay */
  #dropOverlay {
    position: fixed; inset: 0; background: rgba(7, 10, 18, 0.85); backdrop-filter: blur(8px);
    display: none; align-items: center; justify-content: center; z-index: 150;
    border: 3px dashed var(--accent); margin: 16px; border-radius: 20px;
    font-size: 22px; font-weight: 700; color: var(--accent);
  }
  #dropOverlay.open { display: flex; }

  #joyCanvas { position: fixed; inset: 0; pointer-events: none; z-index: 100; }

  .status-bar {
    background: var(--panel); backdrop-filter: blur(12px); border-top: 1px solid var(--border);
    padding: 8px 20px; font-size: 12px; font-family: ui-monospace, Consolas, monospace;
    color: var(--muted); display: flex; justify-content: space-between; align-items: center; gap: 12px;
  }
  .kbd-hints { display: flex; gap: 8px; font-size: 11px; color: #64748b; }
  .kbd-hints span {
    padding: 2px 7px; border-radius: 5px; background: rgba(255,255,255,0.04); border: 1px solid var(--border);
    transition: all .14s;
  }
  .kbd-hints span.lit { border-color: var(--accent); color: var(--accent); background: rgba(56,189,248,0.14); }
</style>
</head>
<body>
  <div class="top-progress"><div id="topProgressFill" class="top-progress-fill"></div></div>
  <header>
    <span class="brand">doc-reader-pad</span>

    <div class="seg" title="Przełącz tryb Czytnik / Okienko / Notatnik">
      <button id="modeReader" class="active">Czytnik</button>
      <button id="modeAperture" title="Tryb Okienko: wzrok w jednym punkcie, kartka przesuwa się pod spodem">Okienko</button>
      <button id="modeNotes">Notatnik</button>
    </div>

    <select id="docSelect" title="Wybierz dokument / plan"></select>

    <div class="seg" id="voiceSeg" title="Lektor Neural (Marek PL / Guy EN)"></div>
    <button id="muteBtn" class="ctrl" title="Włącz / wyłącz głos lektora (M)">🔊 Głos</button>

    <button id="playBtn" class="primary">▶ Czytaj</button>
    <button id="rewBtn" class="ctrl" title="Cofnij słowa">↺ -12</button>
    <span id="speedPill" class="pill">1.00x</span>
    <span id="etaPill" class="eta-pill">~0:00</span>
    <div class="spacer"></div>
    <button id="popoutBtn" class="ctrl" title="Przenieś do natywnej aplikacji desktopowej (.exe)">↗ Aplikacja</button>
    <button id="settingsBtn" class="ctrl">⚙</button>
  </header>

  <div class="main-wrap">
    <div id="reader"><div id="reader-inner">Ładowanie dokumentu…</div></div>
    <div id="apertureOverlay">
      <div class="ap-stack">
        <div id="apHorizon" class="ap-layer ap-horizon"></div>
        <div id="apGuides" class="ap-layer ap-guides"></div>
        <div id="apDot" class="ap-layer ap-dot"></div>
      </div>
    </div>

    <div id="notesView">
      <div class="notes-card">
        <div class="notes-bar">
          <span id="notesStatus">Notatnik (zapisywany automatycznie na dysku)</span>
          <button id="readNotesBtn" class="primary">▶ Czytaj tę notatkę</button>
        </div>
        <textarea id="notesArea" placeholder="Wpisz lub wklej tutaj tekst Markdown..."></textarea>
      </div>
    </div>

    <aside id="settings" class="hidden">
      <div class="set-title">Wygląd i tryb czytania</div>
      <div class="set-group">
        <label>Animacja ruchu <span id="vAnimState">OFF (0 ms)</span></label>
        <div class="chip-row">
          <button id="animOffBtn" class="chip on">Instant (0 ms)</button>
          <button id="animOnBtn" class="chip">Płynna (ON)</button>
        </div>
      </div>
      <div class="set-group">
        <label>Motyw (Monkeytype)</label>
        <div id="themeChips" class="chip-row"></div>
      </div>
      <div class="set-group">
        <label>Czcionka</label>
        <div id="fontChips" class="chip-row"></div>
      </div>
      <div class="set-group">
        <label>Zaznaczone słowo (można łączyć)</label>
        <div id="wordStyleChips" class="chip-row"></div>
        <div class="chip-row" style="margin-top:4px;">
          <button id="toggleGlow" class="chip">+ Focus Glow</button>
          <button id="toggleOrp" class="chip">+ ORP Pivot</button>
        </div>
      </div>
      <div class="set-group">
        <label>Okienko — warstwy (stackowalne)</label>
        <div class="chip-row">
          <button id="apNoneBtn" class="chip">Brak</button>
          <button id="apGuidesBtn" class="chip on">Minimal Guides</button>
          <button id="apDotBtn" class="chip">Dot</button>
          <button id="apHorizonBtn" class="chip">Horizon Band</button>
        </div>
      </div>
      <div class="set-group">
        <label>Siła winiety (Okienko) <span id="vVig">65%</span></label>
        <input id="vigRange" type="range" min="0" max="95" value="65" />
      </div>
      <div class="set-group">
        <label>Rozmiar tekstu <span id="vFontSize">21 px</span></label>
        <input id="fontSize" type="range" min="15" max="32" value="21" />
      </div>
      <div class="set-title" style="margin-top:4px;">Gumka (LPM)</div>
      <div class="set-group">
        <label>Próg pauzy (↑ góra) <span id="vPauseTh">70 px</span></label>
        <input id="pauseTh" type="range" min="35" max="150" value="70" />
      </div>
      <div class="set-group">
        <label>Próg cofania (↓ dół) <span id="vRewTh">70 px</span></label>
        <input id="rewTh" type="range" min="35" max="150" value="70" />
      </div>
      <div class="set-group">
        <label>Czułość prędkości (←/→) <span id="vSpeedSens">130 px</span></label>
        <input id="speedSens" type="range" min="60" max="260" value="130" />
      </div>
      <div class="set-group">
        <label>Krok cofania (słowa) <span id="vRewWords">12</span></label>
        <input id="rewWords" type="range" min="4" max="40" value="12" />
      </div>
      <div class="set-group">
        <label>Przezroczystość gumki <span id="vAlpha">75%</span></label>
        <input id="joyAlpha" type="range" min="25" max="100" value="75" />
      </div>
    </aside>
  </div>

  <div class="status-bar">
    <span id="statusText">Kliknij na tekst, aby zacząć — lub przytrzymaj LPM (kompas-gumka).</span>
    <div class="kbd-hints">
      <span id="hintLeft">← Wolniej</span>
      <span id="hintRight">→ Szybciej</span>
      <span id="hintDown">↓ Cofnij</span>
      <span id="hintSpace">Spacja Pauza</span>
    </div>
    <span id="progressText">0 / 0 słów</span>
  </div>

  <div id="hudToast"></div>
  <div id="dropOverlay">Upuść plik .md / .txt, aby wczytać do czytnika</div>
  <canvas id="joyCanvas"></canvas>

<script>
(() => {
  const readerEl = document.getElementById("reader");
  const readerInner = document.getElementById("reader-inner");
  const notesView = document.getElementById("notesView");
  const notesArea = document.getElementById("notesArea");
  const notesStatus = document.getElementById("notesStatus");
  const modeReaderBtn = document.getElementById("modeReader");
  const modeApertureBtn = document.getElementById("modeAperture");
  const modeNotesBtn = document.getElementById("modeNotes");
  const apertureOverlay = document.getElementById("apertureOverlay");
  let currentMode = "reader"; // "reader" | "aperture" | "notes"
  const readNotesBtn = document.getElementById("readNotesBtn");
  const topProgressFill = document.getElementById("topProgressFill");
  const etaPill = document.getElementById("etaPill");
  const docSelect = document.getElementById("docSelect");
  const voiceSeg = document.getElementById("voiceSeg");
  const muteBtn = document.getElementById("muteBtn");
  const playBtn = document.getElementById("playBtn");
  const rewBtn = document.getElementById("rewBtn");
  const speedPill = document.getElementById("speedPill");
  const statusText = document.getElementById("statusText");
  const progressText = document.getElementById("progressText");
  const settingsEl = document.getElementById("settings");
  const settingsBtn = document.getElementById("settingsBtn");
  const popoutBtn = document.getElementById("popoutBtn");
  const hudToast = document.getElementById("hudToast");
  const isDesktopApp = new URLSearchParams(window.location.search).get("desktop") === "1";
  if (isDesktopApp && popoutBtn) popoutBtn.style.display = "none";
  const dropOverlay = document.getElementById("dropOverlay");
  const canvas = document.getElementById("joyCanvas");
  const ctx = canvas.getContext("2d");

  const LS_KEY = "doc_reader_pad_v2";
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(LS_KEY) || "{}"); } catch {}
  function persist() {
    try { localStorage.setItem(LS_KEY, JSON.stringify({ rate, selectedVoiceId, voiceEnabled, cfg })); } catch {}
  }

  let docs = [];
  let currentDocIdx = 0;
  let neuralVoices = [];
  let selectedVoiceId = saved.selectedVoiceId || "edge:pl-PL-MarekNeural";
  let voiceEnabled = saved.voiceEnabled !== false;
  let silentTimer = null;
  let words = [];
  let currentIdx = 0;
  let prevHighlightedIdx = -1;
  let activeBlockEl = null;
  let wordPillEl = null;
  let scrollTargetY = null;
  let scrollRaf = null;
  let previewRewIdx = -1;
  let isPlaying = false;
  let rate = typeof saved.rate === "number" ? saved.rate : 1.0;
  let speakGen = 0;
  let activeAudio = null;
  let activeVoiceKey = "";
  let activeBoundaries = [];
  let activeBoundaryWordMap = [];
  let wordStartTimes = [];
  let rafSync = null;
  let fullAudioPromise = null;
  let hudTimer = null;
  let notesSaveTimer = null;

  const cfg = Object.assign({
    fontSize: 21, pauseTh: 70, rewTh: 70, speedSens: 130, rewWords: 12, alpha: 0.75,
    animOn: false, theme: "obsidian", font: "atkinson", wordStyle: "softpill",
    focusGlow: false, orpPivot: false,
    apGuides: true, apDot: false, apHorizon: false, vigPct: 65
  }, saved.cfg || {});

  const THEMES = {
    obsidian: { name: "Obsidian", bg: "#0F1115", panel: "rgba(18,21,28,0.9)", paper: "#15181E", text: "#E6E8EC", muted: "#6B7280", accent: "#E5A93C", orp: "#F87171", pillBg: "rgba(229,169,60,0.22)", pillSolid: "#E5A93C", pillText: "#111215", vigRgb: "15,17,21", border: "rgba(255,255,255,0.08)" },
    paper:    { name: "Paper",    bg: "#EFEAE0", panel: "rgba(244,239,230,0.94)", paper: "#FAF7F2", text: "#1F1D1A", muted: "#8C857B", accent: "#C26D2D", orp: "#DC2626", pillBg: "rgba(194,109,45,0.16)", pillSolid: "#F3D3B5", pillText: "#1F1D1A", vigRgb: "239,234,224", border: "rgba(31,29,26,0.11)" },
    sepia:    { name: "Sepia",    bg: "#E8DEC8", panel: "rgba(236,227,208,0.94)", paper: "#F4ECD8", text: "#3B2F2F", muted: "#8D7B68", accent: "#9A5B25", orp: "#B91C1C", pillBg: "rgba(154,91,37,0.16)", pillSolid: "#E6CEAA", pillText: "#2C2222", vigRgb: "232,222,200", border: "rgba(59,47,47,0.12)" },
    amoled:   { name: "AMOLED",   bg: "#000000", panel: "rgba(8,8,10,0.92)", paper: "#070709", text: "#F4F4F5", muted: "#52525B", accent: "#FACC15", orp: "#EF4444", pillBg: "rgba(250,204,21,0.20)", pillSolid: "#FACC15", pillText: "#000000", vigRgb: "0,0,0", border: "rgba(255,255,255,0.09)" },
    sage:     { name: "Sage",     bg: "#0E1311", panel: "rgba(16,22,19,0.92)", paper: "#141B18", text: "#E3EAE6", muted: "#6D7E75", accent: "#6EE7B7", orp: "#FB7185", pillBg: "rgba(110,231,183,0.18)", pillSolid: "#34D399", pillText: "#09120E", vigRgb: "14,19,17", border: "rgba(110,231,183,0.12)" },
    nord:     { name: "Nord",     bg: "#191E28", panel: "rgba(28,34,46,0.92)", paper: "#222936", text: "#ECEFF4", muted: "#7B88A1", accent: "#88C0D0", orp: "#BF616A", pillBg: "rgba(136,192,208,0.2)", pillSolid: "#88C0D0", pillText: "#191E28", vigRgb: "25,30,40", border: "rgba(136,192,208,0.14)" },
    daylight: { name: "Daylight", bg: "#F3F4F6", panel: "rgba(255,255,255,0.94)", paper: "#FFFFFF", text: "#18181B", muted: "#9CA3AF", accent: "#2563EB", orp: "#DC2626", pillBg: "rgba(37,99,235,0.12)", pillSolid: "#DBEAFE", pillText: "#1E3A8A", vigRgb: "243,244,246", border: "rgba(24,24,27,0.10)" },
    midnight: { name: "Midnight", bg: "#070B14", panel: "rgba(13,19,34,0.9)", paper: "#0D1424", text: "#F1F5F9", muted: "#64748B", accent: "#38BDF8", orp: "#FB7185", pillBg: "rgba(56,189,248,0.20)", pillSolid: "#38BDF8", pillText: "#070B14", vigRgb: "7,11,20", border: "rgba(56,189,248,0.14)" }
  };

  const FONTS = {
    atkinson: { name: "Atkinson", css: '"Atkinson Hyperlegible Next", "Atkinson Hyperlegible", "Segoe UI", sans-serif' },
    lexend:   { name: "Lexend",   css: '"Lexend", "Segoe UI", sans-serif' },
    sans:     { name: "Sans",     css: '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif' },
    serif:    { name: "Serif",    css: 'Georgia, "Iowan Old Style", serif' },
    mono:     { name: "Mono",     css: 'ui-monospace, Consolas, monospace' }
  };

  const WORD_STYLES = {
    softpill:  "Soft Pill",
    tint:      "Soft Tint",
    underline: "Underline",
    bold:      "Bold",
    none:      "Brak"
  };

  function applyAppearance() {
    const t = THEMES[cfg.theme] || THEMES.obsidian;
    const root = document.documentElement.style;
    root.setProperty("--bg", t.bg);
    root.setProperty("--panel", t.panel);
    root.setProperty("--text", t.text);
    root.setProperty("--muted", t.muted);
    root.setProperty("--accent", t.accent);
    root.setProperty("--border", t.border);
    root.setProperty("--pill-solid", t.pillSolid);
    document.body.style.background = t.bg;
    readerInner.style.background = t.paper;
    readerInner.style.color = t.text;
    readerInner.style.borderColor = t.border;
    readerInner.style.fontFamily = (FONTS[cfg.font] || FONTS.atkinson).css;

    document.body.classList.toggle("anim-on", !!cfg.animOn);
    document.getElementById("vAnimState").textContent = cfg.animOn ? "ON (Płynna)" : "OFF (0 ms)";
    document.getElementById("animOffBtn").classList.toggle("on", !cfg.animOn);
    document.getElementById("animOnBtn").classList.toggle("on", !!cfg.animOn);

    document.getElementById("toggleGlow").classList.toggle("on", !!cfg.focusGlow);
    document.getElementById("toggleOrp").classList.toggle("on", !!cfg.orpPivot);

    document.getElementById("apGuides").classList.toggle("on", !!cfg.apGuides);
    document.getElementById("apDot").classList.toggle("on", !!cfg.apDot);
    document.getElementById("apHorizon").classList.toggle("on", !!cfg.apHorizon);
    const anyAp = cfg.apGuides || cfg.apDot || cfg.apHorizon;
    document.getElementById("apNoneBtn").classList.toggle("on", !anyAp);
    document.getElementById("apGuidesBtn").classList.toggle("on", !!cfg.apGuides);
    document.getElementById("apDotBtn").classList.toggle("on", !!cfg.apDot);
    document.getElementById("apHorizonBtn").classList.toggle("on", !!cfg.apHorizon);

    const va = (cfg.vigPct / 100).toFixed(2);
    apertureOverlay.style.background = cfg.vigPct > 0
      ? `radial-gradient(ellipse 300px 115px at 50% 50%, transparent 0%, transparent 45%, rgba(${t.vigRgb},${va}) 100%)`
      : "none";

    if (words[currentIdx]) highlightWord(currentIdx);
  }

  function renderDesignChips() {
    const tc = document.getElementById("themeChips");
    tc.innerHTML = "";
    Object.entries(THEMES).forEach(([k, v]) => {
      const b = document.createElement("button");
      b.className = "chip" + (cfg.theme === k ? " on" : "");
      b.innerHTML = `<span class="swatch" style="background:${v.paper};border:1px solid ${v.accent}"></span>${v.name}`;
      b.onclick = () => { cfg.theme = k; persist(); renderDesignChips(); applyAppearance(); };
      tc.appendChild(b);
    });

    const fc = document.getElementById("fontChips");
    fc.innerHTML = "";
    Object.entries(FONTS).forEach(([k, v]) => {
      const b = document.createElement("button");
      b.className = "chip" + (cfg.font === k ? " on" : "");
      b.textContent = v.name;
      b.onclick = () => { cfg.font = k; persist(); renderDesignChips(); applyAppearance(); };
      fc.appendChild(b);
    });

    const wc = document.getElementById("wordStyleChips");
    wc.innerHTML = "";
    Object.entries(WORD_STYLES).forEach(([k, label]) => {
      const b = document.createElement("button");
      b.className = "chip" + (cfg.wordStyle === k ? " on" : "");
      b.textContent = label;
      b.onclick = () => { cfg.wordStyle = k; persist(); renderDesignChips(); applyAppearance(); };
      wc.appendChild(b);
    });
  }

  document.getElementById("animOffBtn").onclick = () => { cfg.animOn = false; persist(); applyAppearance(); };
  document.getElementById("animOnBtn").onclick = () => { cfg.animOn = true; persist(); applyAppearance(); };
  document.getElementById("toggleGlow").onclick = () => { cfg.focusGlow = !cfg.focusGlow; persist(); applyAppearance(); };
  document.getElementById("toggleOrp").onclick = () => { cfg.orpPivot = !cfg.orpPivot; persist(); applyAppearance(); };
  document.getElementById("apNoneBtn").onclick = () => { cfg.apGuides = false; cfg.apDot = false; cfg.apHorizon = false; persist(); applyAppearance(); };
  document.getElementById("apGuidesBtn").onclick = () => { cfg.apGuides = !cfg.apGuides; persist(); applyAppearance(); };
  document.getElementById("apDotBtn").onclick = () => { cfg.apDot = !cfg.apDot; persist(); applyAppearance(); };
  document.getElementById("apHorizonBtn").onclick = () => { cfg.apHorizon = !cfg.apHorizon; persist(); applyAppearance(); };
  const vigInp = document.getElementById("vigRange"), vigLbl = document.getElementById("vVig");
  vigInp.value = cfg.vigPct; vigLbl.textContent = cfg.vigPct + "%";
  vigInp.oninput = () => { cfg.vigPct = Number(vigInp.value); vigLbl.textContent = cfg.vigPct + "%"; persist(); applyAppearance(); };

  function showHud(text, color = "#38bdf8", hintId = null) {
    hudToast.textContent = text;
    hudToast.style.borderColor = color;
    hudToast.style.color = color;
    hudToast.classList.add("show");
    clearTimeout(hudTimer);
    hudTimer = setTimeout(() => hudToast.classList.remove("show"), 650);

    speedPill.classList.add("pulse");
    setTimeout(() => speedPill.classList.remove("pulse"), 180);

    if (hintId) {
      const h = document.getElementById(hintId);
      if (h) {
        h.classList.add("lit");
        setTimeout(() => h.classList.remove("lit"), 320);
      }
    }
  }

  function bindRange(id, lblId, key, suffix, scale = 1) {
    const inp = document.getElementById(id), lbl = document.getElementById(lblId);
    const rawVal = Math.round(cfg[key] / scale);
    inp.value = rawVal;
    lbl.textContent = rawVal + suffix;
    if (key === "rewWords") rewBtn.textContent = `↺ -${rawVal}`;
    if (key === "fontSize") readerInner.style.fontSize = rawVal + "px";
    inp.oninput = () => {
      cfg[key] = Number(inp.value) * scale;
      lbl.textContent = inp.value + suffix;
      if (key === "rewWords") rewBtn.textContent = `↺ -${inp.value}`;
      if (key === "fontSize") readerInner.style.fontSize = inp.value + "px";
      persist();
    };
  }
  bindRange("fontSize", "vFontSize", "fontSize", " px");
  bindRange("pauseTh", "vPauseTh", "pauseTh", " px");
  bindRange("rewTh", "vRewTh", "rewTh", " px");
  bindRange("speedSens", "vSpeedSens", "speedSens", " px");
  bindRange("rewWords", "vRewWords", "rewWords", "");
  bindRange("joyAlpha", "vAlpha", "alpha", "%", 0.01);
  settingsBtn.onclick = () => settingsEl.classList.toggle("hidden");

  function updateMuteBtn() {
    muteBtn.textContent = voiceEnabled ? "🔊 Głos" : "🔇 Cichy";
    muteBtn.style.borderColor = voiceEnabled ? "" : "rgba(251,113,133,0.45)";
    muteBtn.style.color = voiceEnabled ? "" : "#fb7185";
  }
  updateMuteBtn();

  muteBtn.onclick = () => {
    voiceEnabled = !voiceEnabled;
    updateMuteBtn();
    persist();
    showHud(voiceEnabled ? "🔊 Głos WŁ" : "🔇 Tryb Cichy", voiceEnabled ? "#34d399" : "#fb7185");
    if (activeAudio) activeAudio.muted = !voiceEnabled;
    if (isPlaying) {
      if (voiceEnabled && silentTimer) {
        // Switching from silent timer to live voice
        startSpeakingFrom(currentIdx);
      }
    }
  };
  if (popoutBtn) {
    popoutBtn.onclick = async () => {
      stopSpeaking(true);
      showHud("↗ Otwieram aplikację…", "#38bdf8");
      try {
        const res = await fetch("/api/popout", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ idx: currentDocIdx }),
        });
        if (!res.ok) throw new Error(await res.text());
        statusText.textContent = "Otwarto w natywnej aplikacji doc-reader-pad.exe.";
      } catch (e) {
        statusText.textContent = `Nie udało się uruchomić .exe: ${e.message}`;
      }
    };
  }

  function resizeCanvas() { canvas.width = window.innerWidth; canvas.height = window.innerHeight; }
  window.addEventListener("resize", resizeCanvas);
  resizeCanvas();

  // Mode switcher: Reader <-> Okienko (Aperture) <-> Notatnik
  function setMode(mode) {
    currentMode = mode;
    const isNotes = mode === "notes";
    const isAperture = mode === "aperture";
    modeReaderBtn.classList.toggle("active", mode === "reader");
    modeApertureBtn.classList.toggle("active", isAperture);
    modeNotesBtn.classList.toggle("active", isNotes);
    readerEl.style.display = isNotes ? "none" : "block";
    notesView.classList.toggle("open", isNotes);
    readerEl.classList.toggle("aperture-mode", isAperture);
    apertureOverlay.classList.toggle("open", isAperture);

    if (isNotes) {
      stopSpeaking(true);
    } else if (isAperture) {
      readerEl.scrollTop = 0;
      if (words[currentIdx]) {
        centerPaperOnWord(words[currentIdx].el);
        positionWordPill(words[currentIdx].el);
      }
      showHud("Tryb Okienko — wzrok w środku", "#38bdf8");
    } else {
      readerInner.style.transform = "none";
      if (words[currentIdx]) {
        positionWordPill(words[currentIdx].el);
        nudgeSmoothScroll(words[currentIdx].el);
      }
    }
  }
  modeReaderBtn.onclick = () => setMode("reader");
  modeApertureBtn.onclick = () => setMode("aperture");
  modeNotesBtn.onclick = () => setMode("notes");

  notesArea.addEventListener("input", () => {
    notesStatus.textContent = "Zapisywanie…";
    clearTimeout(notesSaveTimer);
    notesSaveTimer = setTimeout(async () => {
      await fetch("/api/notes", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content: notesArea.value }),
      });
      notesStatus.textContent = "Zapisano na dysku ✓";
    }, 350);
  });

  readNotesBtn.onclick = () => {
    setMode("reader");
    stopSpeaking(false);
    renderMarkdown(notesArea.value || "# Notatnik\n\nPusta notatka.");
    statusText.textContent = "Załadowano z Notatnika — rozpoczynam czytanie.";
    if (words.length) startSpeakingFrom(0);
  };

  // Drag & Drop .md / .txt
  window.addEventListener("dragover", (e) => { e.preventDefault(); dropOverlay.classList.add("open"); });
  window.addEventListener("dragleave", (e) => { if (e.target === dropOverlay) dropOverlay.classList.remove("open"); });
  window.addEventListener("drop", async (e) => {
    e.preventDefault();
    dropOverlay.classList.remove("open");
    const file = e.dataTransfer?.files?.[0];
    if (!file) return;
    const txt = await file.text();
    setMode("reader");
    stopSpeaking(false);
    renderMarkdown(txt);
    statusText.textContent = `Wczytano plik: ${file.name}`;
    if (words.length && selectedVoiceId.startsWith("edge:")) {
      ensureFullEdgeAudio(selectedVoiceId.replace(/^edge:/, "")).catch(() => {});
    }
  });

  // Curated 2-button voice toggle (Marek PL / Guy EN)
  function renderVoiceButtons() {
    voiceSeg.innerHTML = "";
    neuralVoices.forEach(v => {
      const btn = document.createElement("button");
      btn.textContent = v.short;
      btn.className = v.id === selectedVoiceId ? "active" : "";
      btn.onclick = () => {
        if (selectedVoiceId === v.id) return;
        selectedVoiceId = v.id;
        persist();
        renderVoiceButtons();
        showHud(`Lektor: ${v.short}`, "#38bdf8");
        const wasPlaying = isPlaying;
        stopSpeaking(false);
        if (wasPlaying) startSpeakingFrom(currentIdx);
        else if (words.length) ensureFullEdgeAudio(v.voice).catch(() => {});
      };
      voiceSeg.appendChild(btn);
    });
  }

  function normWord(s) { return (s || "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ""); }

  function alignBoundariesToWords(boundaries, chunkWords, startIdx) {
    const normChunk = chunkWords.map(normWord);
    const map = new Array(boundaries.length);
    let wi = 0;
    for (let bi = 0; bi < boundaries.length; bi++) {
      const bt = normWord(boundaries[bi].text);
      if (!bt) { map[bi] = startIdx + Math.min(wi, chunkWords.length - 1); continue; }
      let matched = -1;
      const limit = Math.min(chunkWords.length, wi + 6);
      for (let k = wi; k < limit; k++) {
        const cw = normChunk[k];
        if (!cw) continue;
        if (cw === bt || (bt.length >= 2 && cw.includes(bt)) || (cw.length >= 2 && bt.includes(cw))) {
          matched = k; break;
        }
      }
      if (matched !== -1) {
        wi = matched;
        map[bi] = startIdx + wi;
        if (normChunk[wi] === bt || normChunk[wi].endsWith(bt)) wi = Math.min(chunkWords.length - 1, wi + 1);
      } else {
        map[bi] = startIdx + Math.min(wi, chunkWords.length - 1);
      }
    }
    return map;
  }

  function cleanMdInline(s) {
    return s.replace(/`([^`]+)`/g, "$1").replace(/\[([^\]]+)\]\([^)]+\)/g, "$1").replace(/[*_~]+/g, "").trim();
  }

  function renderMarkdown(md) {
    stopSpeaking(false);
    readerInner.innerHTML = '<div id="wordPill"></div>';
    wordPillEl = document.getElementById("wordPill");
    words = [];
    currentIdx = 0;
    prevHighlightedIdx = -1;
    activeBlockEl = null;

    const lines = md.replace(/\r\n/g, "\n").split("\n");
    let inCode = false, ul = null;

    function appendWordsTo(parent, text, blockEl) {
      const tokens = text.split(/\s+/).filter(Boolean);
      tokens.forEach((tok, i) => {
        const idx = words.length;
        const span = document.createElement("span");
        span.className = "w";
        span.textContent = tok;
        span.dataset.idx = idx;
        span.onclick = (e) => {
          if (dragMoved) return;
          e.stopPropagation();
          if (isPlaying && idx === currentIdx) {
            togglePlay();
          } else {
            currentIdx = idx;
            highlightWord(idx);
            startSpeakingFrom(idx);
          }
        };
        parent.appendChild(span);
        if (i < tokens.length - 1) parent.appendChild(document.createTextNode(" "));
        words.push({ text: tok, el: span, blk: blockEl });
      });
    }

    for (const raw of lines) {
      if (raw.trim().startsWith("```")) { inCode = !inCode; continue; }
      if (inCode) continue;
      const line = raw.trim();
      if (!line || line === "---") { ul = null; continue; }
      const h = line.match(/^(#{1,3})\s+(.*)$/);
      if (h) { ul = null; const el = document.createElement("h" + h[1].length); el.className = "blk"; appendWordsTo(el, cleanMdInline(h[2]), el); readerInner.appendChild(el); continue; }
      const li = line.match(/^[-*+]\s+(.*)$/) || line.match(/^\d+\.\s+(.*)$/);
      if (li) { if (!ul) { ul = document.createElement("ul"); readerInner.appendChild(ul); } const item = document.createElement("li"); item.className = "blk"; appendWordsTo(item, cleanMdInline(li[1]), item); ul.appendChild(item); continue; }
      ul = null;
      const p = document.createElement("p");
      p.className = "blk";
      appendWordsTo(p, cleanMdInline(line.replace(/^>\s*/, "")), p);
      readerInner.appendChild(p);
    }
    updateProgress();
    if (words.length) highlightWord(0);
  }

  function clearPreviewRew() {
    if (previewRewIdx >= 0 && previewRewIdx < words.length) words[previewRewIdx].el.classList.remove("preview-rew");
    previewRewIdx = -1;
  }
  function setPreviewRew(idx) {
    clearPreviewRew();
    if (idx >= 0 && idx < words.length) { previewRewIdx = idx; words[idx].el.classList.add("preview-rew"); }
  }

  function positionWordPill(el) {
    if (!wordPillEl || !el) return;
    const t = THEMES[cfg.theme] || THEMES.obsidian;
    const ir = readerInner.getBoundingClientRect();
    const wr = el.getBoundingClientRect();
    const x = wr.left - ir.left;
    const y = wr.top - ir.top;

    if (cfg.wordStyle === "softpill") {
      wordPillEl.style.opacity = "1";
      wordPillEl.style.borderRadius = "8px";
      wordPillEl.style.background = t.pillSolid;
      wordPillEl.style.boxShadow = `0 2px 14px ${t.pillBg}`;
      wordPillEl.style.transform = `translate3d(${(x - 3).toFixed(1)}px, ${(y - 1).toFixed(1)}px, 0)`;
      wordPillEl.style.width = `${(wr.width + 6).toFixed(1)}px`;
      wordPillEl.style.height = `${(wr.height + 2).toFixed(1)}px`;
    } else if (cfg.wordStyle === "tint") {
      wordPillEl.style.opacity = "1";
      wordPillEl.style.borderRadius = "8px";
      wordPillEl.style.background = t.pillBg;
      wordPillEl.style.boxShadow = "none";
      wordPillEl.style.transform = `translate3d(${(x - 3).toFixed(1)}px, ${(y - 1).toFixed(1)}px, 0)`;
      wordPillEl.style.width = `${(wr.width + 6).toFixed(1)}px`;
      wordPillEl.style.height = `${(wr.height + 2).toFixed(1)}px`;
    } else if (cfg.wordStyle === "underline") {
      wordPillEl.style.opacity = "1";
      wordPillEl.style.borderRadius = "99px";
      wordPillEl.style.background = t.accent;
      wordPillEl.style.boxShadow = "none";
      wordPillEl.style.transform = `translate3d(${(x + 2).toFixed(1)}px, ${(y + wr.height - 2).toFixed(1)}px, 0)`;
      wordPillEl.style.width = `${Math.max(8, wr.width - 4).toFixed(1)}px`;
      wordPillEl.style.height = "3px";
    } else {
      wordPillEl.style.opacity = "0";
    }
  }

  function nudgeSmoothScroll(el) {
    const r = el.getBoundingClientRect();
    const vh = window.innerHeight;
    const idealY = vh * 0.42;
    if (Math.abs(r.top - idealY) > vh * 0.16) {
      scrollTargetY = Math.max(0, readerEl.scrollTop + (r.top - idealY));
      if (!scrollRaf) {
        const step = () => {
          if (scrollTargetY === null) { scrollRaf = null; return; }
          const diff = scrollTargetY - readerEl.scrollTop;
          if (Math.abs(diff) < 1.5) {
            readerEl.scrollTop = scrollTargetY;
            scrollTargetY = null;
            scrollRaf = null;
            return;
          }
          readerEl.scrollTop += diff * 0.16;
          scrollRaf = requestAnimationFrame(step);
        };
        scrollRaf = requestAnimationFrame(step);
      }
    }
  }

  function centerPaperOnWord(el) {
    if (!el || currentMode !== "aperture") return;
    // Measure word position relative to untransformed #reader-inner using offset chain
    const ir = readerInner.getBoundingClientRect();
    const wr = el.getBoundingClientRect();
    const rr = readerEl.getBoundingClientRect();
    // Current word center relative to #reader viewport
    const wordRelX = (wr.left - ir.left) + wr.width / 2;
    const wordRelY = (wr.top - ir.top) + wr.height / 2;
    const targetX = rr.width / 2 - wordRelX;
    const targetY = rr.height / 2 - wordRelY;
    readerInner.style.transform = `translate3d(${targetX.toFixed(1)}px, ${targetY.toFixed(1)}px, 0)`;
  }

  window.addEventListener("resize", () => {
    if (words[currentIdx]) {
      positionWordPill(words[currentIdx].el);
      if (currentMode === "aperture") centerPaperOnWord(words[currentIdx].el);
    }
  });

  function highlightWord(idx) {
    if (idx < 0 || idx >= words.length) return;
    const t = THEMES[cfg.theme] || THEMES.obsidian;
    const prev = prevHighlightedIdx;
    currentIdx = idx;

    // Reset previous active word cleanly (including ORP innerHTML & glow)
    if (prev >= 0 && prev < words.length) {
      const pw = words[prev];
      pw.el.classList.remove("active");
      if (pw.el.innerHTML !== pw.text) pw.el.textContent = pw.text;
      pw.el.style.color = "";
      pw.el.style.fontWeight = "";
      pw.el.style.textShadow = "";
      pw.el.style.opacity = "";
      if (idx === prev + 1) {
        pw.el.classList.add("done");
      } else if (idx < prev) {
        for (let i = idx; i <= prev; i++) words[i].el.classList.remove("done");
      } else {
        for (let i = prev; i < idx; i++) words[i].el.classList.add("done");
      }
    }

    const w = words[idx];
    w.el.classList.remove("done");
    w.el.classList.add("active");
    prevHighlightedIdx = idx;

    // Apply stacked word styles (base + optional Focus Glow + optional ORP Pivot)
    if (cfg.orpPivot && w.text.length > 0) {
      const pv = Math.min(w.text.length - 1, Math.floor(w.text.length * 0.35));
      const orpColor = cfg.wordStyle === "softpill" ? "#B91C1C" : t.orp;
      w.el.innerHTML = `${w.text.slice(0, pv)}<span style="color:${orpColor};font-weight:800">${w.text[pv]}</span>${w.text.slice(pv + 1)}`;
    } else if (w.el.innerHTML !== w.text) {
      w.el.textContent = w.text;
    }

    if (cfg.wordStyle === "softpill") {
      w.el.style.color = t.pillText;
      w.el.style.fontWeight = "700";
    } else if (cfg.wordStyle === "tint" || cfg.wordStyle === "bold") {
      w.el.style.color = t.accent;
      w.el.style.fontWeight = "800";
    } else {
      w.el.style.color = t.text;
      w.el.style.fontWeight = "700";
    }

    w.el.style.textShadow = cfg.focusGlow ? `0 0 14px ${t.accent}` : "";
    readerInner.style.setProperty("--dim-word", cfg.focusGlow ? "0.42" : "1");

    if (w.blk !== activeBlockEl) {
      if (activeBlockEl) activeBlockEl.classList.remove("active-blk");
      activeBlockEl = w.blk;
      if (activeBlockEl) activeBlockEl.classList.add("active-blk");
    }

    positionWordPill(w.el);
    if (currentMode === "aperture") {
      centerPaperOnWord(w.el);
    } else {
      nudgeSmoothScroll(w.el);
    }
    updateProgress();
  }

  function updateProgress() {
    const total = words.length;
    const pos = Math.min(currentIdx + 1, total);
    progressText.textContent = `${pos} / ${total} słów`;
    speedPill.textContent = `${rate.toFixed(2)}x`;
    topProgressFill.style.width = `${(total ? (pos / total) * 100 : 0).toFixed(1)}%`;
    const remSec = Math.round((Math.max(0, total - currentIdx) / (165 * rate)) * 60);
    etaPill.textContent = `~${Math.floor(remSec / 60)}:${String(remSec % 60).padStart(2, "0")}`;
  }

  function stopSpeaking(keepAudio = false) {
    speakGen++;
    isPlaying = false;
    clearTimeout(silentTimer);
    silentTimer = null;
    readerEl.classList.remove("focus-playing");
    cancelAnimationFrame(rafSync);
    if (activeAudio) {
      activeAudio.pause();
      if (!keepAudio) { activeAudio.src = ""; activeAudio = null; activeVoiceKey = ""; fullAudioPromise = null; }
    }
    playBtn.textContent = "▶ Czytaj";
  }

  function ensureFullEdgeAudio(voice) {
    if (activeAudio && activeVoiceKey === voice) return Promise.resolve(activeAudio);
    if (fullAudioPromise && activeVoiceKey === voice) return fullAudioPromise;

    activeVoiceKey = voice;
    const allWords = words.map(w => w.text);
    statusText.textContent = `Buforuję cały dokument (${voice})…`;

    fullAudioPromise = fetch("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: allWords.join(" "), voice }),
    }).then(async (res) => {
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      activeBoundaries = data.boundaries || [];
      activeBoundaryWordMap = alignBoundariesToWords(activeBoundaries, allWords, 0);

      wordStartTimes = new Array(words.length).fill(-1);
      for (let i = 0; i < activeBoundaries.length; i++) {
        const wi = activeBoundaryWordMap[i];
        if (wi >= 0 && wi < words.length && wordStartTimes[wi] < 0) wordStartTimes[wi] = activeBoundaries[i].start_s;
      }
      let lastT = 0;
      for (let i = 0; i < wordStartTimes.length; i++) {
        if (wordStartTimes[i] >= 0) lastT = wordStartTimes[i];
        else wordStartTimes[i] = lastT;
      }

      const audio = new Audio(`/api/audio/${data.cache_key}.mp3`);
      audio.preload = "auto";
      audio.preservesPitch = true;
      audio.playbackRate = rate;
      audio.muted = !voiceEnabled;
      activeAudio = audio;
      audio.onended = () => {
        cancelAnimationFrame(rafSync);
        isPlaying = false;
        playBtn.textContent = "▶ Czytaj";
        statusText.textContent = "Zakończono czytanie dokumentu.";
      };
      statusText.textContent = data.cached
        ? `Gotowe z cache dyskowego (${voice}) — 0 ms opóźnienia.`
        : `Zbuforowano w cache dyskowym (${voice}).`;
      return audio;
    }).catch((err) => { fullAudioPromise = null; activeVoiceKey = ""; throw err; });
    return fullAudioPromise;
  }

  function startSyncLoop(myGen) {
    cancelAnimationFrame(rafSync);
    const tick = () => {
      if (myGen !== speakGen || !activeAudio || activeAudio.paused) return;
      const t = activeAudio.currentTime;
      let mapped = currentIdx;
      if (activeBoundaries.length >= 2) {
        let bIdx = 0;
        for (let i = 0; i < activeBoundaries.length; i++) {
          if (activeBoundaries[i].start_s <= t + 0.065) bIdx = i;
          else break;
        }
        mapped = activeBoundaryWordMap[bIdx] ?? 0;
      } else if (activeAudio.duration > 0) {
        mapped = Math.min(words.length - 1, Math.floor((t / activeAudio.duration) * words.length));
      }
      if (mapped !== currentIdx) highlightWord(mapped);
      rafSync = requestAnimationFrame(tick);
    };
    rafSync = requestAnimationFrame(tick);
  }

  async function playEdgeFrom(startIdx, myGen) {
    const voice = selectedVoiceId.replace(/^edge:/, "");
    try {
      const audio = await ensureFullEdgeAudio(voice);
      if (myGen !== speakGen) return;
      audio.preservesPitch = true;
      audio.playbackRate = rate;
      const targetT = wordStartTimes[startIdx] ?? 0;
      if (Math.abs(audio.currentTime - targetT) > 0.08) audio.currentTime = Math.max(0, targetT);
      await audio.play();
      if (myGen !== speakGen) return;
      isPlaying = true;
      readerEl.classList.add("focus-playing");
      playBtn.textContent = "⏸ Pauza";
      statusText.textContent = `Czytam (${rate.toFixed(2)}x) — cache dyskowy.`;
      highlightWord(startIdx);
      startSyncLoop(myGen);
    } catch (err) {
      statusText.textContent = `Błąd syntezy: ${err.message}`;
    }
  }

  function startSilentLoop(startIdx, myGen) {
    isPlaying = true;
    readerEl.classList.add("focus-playing");
    playBtn.textContent = "⏸ Pauza";
    statusText.textContent = `Tryb cichy (${rate.toFixed(2)}x) — bez syntezy głosu.`;
    highlightWord(startIdx);

    const scheduleNext = (idx) => {
      if (myGen !== speakGen || !isPlaying) return;
      if (idx >= words.length - 1) {
        isPlaying = false;
        readerEl.classList.remove("focus-playing");
        playBtn.textContent = "▶ Czytaj";
        statusText.textContent = "Zakończono czytanie dokumentu.";
        return;
      }
      const wlen = Math.max(3, (words[idx]?.text || "").length);
      const baseMs = (60000 / (210 * rate)) * (0.72 + Math.min(wlen, 14) * 0.045);
      silentTimer = setTimeout(() => {
        if (myGen !== speakGen || !isPlaying) return;
        highlightWord(idx + 1);
        scheduleNext(idx + 1);
      }, Math.max(60, baseMs));
    };
    scheduleNext(startIdx);
  }

  function startSpeakingFrom(startIdx) {
    if (!words.length) return;
    startIdx = Math.max(0, Math.min(startIdx, words.length - 1));
    const keepSame = activeVoiceKey === selectedVoiceId.replace(/^edge:/, "");
    stopSpeaking(keepSame);
    const myGen = speakGen;
    isPlaying = true;
    playBtn.textContent = "⏸ Pauza";
    if (!voiceEnabled && !activeAudio) {
      startSilentLoop(startIdx, myGen);
    } else {
      playEdgeFrom(startIdx, myGen);
    }
  }

  function setRate(newRate) {
    rate = Math.max(0.5, Math.min(3.0, Math.round(newRate * 20) / 20));
    if (activeAudio) activeAudio.playbackRate = rate;
    updateProgress();
    persist();
  }

  function togglePlay() {
    if (isPlaying) {
      stopSpeaking(true);
      statusText.textContent = `Pauza na słowie #${currentIdx + 1}.`;
      showHud("⏸ PAUZA", "#fb7185", "hintSpace");
    } else {
      startSpeakingFrom(currentIdx);
      showHud(`▶ ${rate.toFixed(2)}x`, "#34d399", "hintSpace");
    }
  }

  function rewindWords(n) {
    const target = Math.max(0, currentIdx - n);
    highlightWord(target);
    statusText.textContent = `Cofnięto o ${n} słów (do #${target + 1}).`;
    showHud(`↺ -${n} słów`, "#fde047", "hintDown");
    if (activeAudio && wordStartTimes.length === words.length) {
      activeAudio.currentTime = Math.max(0, wordStartTimes[target] ?? 0);
      if (isPlaying && activeAudio.paused) activeAudio.play().catch(() => {});
      return;
    }
    if (isPlaying) startSpeakingFrom(target);
  }

  playBtn.onclick = togglePlay;
  rewBtn.onclick = () => rewindWords(cfg.rewWords);

  readerEl.addEventListener("click", (e) => {
    if (dragMoved) return;
    if (e.target.classList && e.target.classList.contains("w")) return;
    togglePlay();
  });

  // Responsive keyboard controls with live HUD pop
  window.addEventListener("keydown", (e) => {
    if (document.activeElement === notesArea) return;
    if (e.code === "Space") { e.preventDefault(); togglePlay(); }
    else if (e.code === "ArrowRight") {
      e.preventDefault();
      setRate(rate + 0.15);
      showHud(`→ +0.15x  (${rate.toFixed(2)}x)`, "#34d399", "hintRight");
    } else if (e.code === "ArrowLeft") {
      e.preventDefault();
      setRate(rate - 0.15);
      showHud(`← -0.15x  (${rate.toFixed(2)}x)`, "#a5b4fc", "hintLeft");
    } else if (e.code === "ArrowDown") {
      e.preventDefault();
      rewindWords(cfg.rewWords);
    } else if (e.key === "m" || e.key === "M") {
      muteBtn.click();
    }
  });

  // Radial Compass Rubber-Band on LMB
  const DEADZONE = 18;
  let dragging = false, dragMoved = false;
  let anchorX = 0, anchorY = 0, curX = 0, curY = 0;
  let startRate = 1.0, axisLock = null, pendingAction = null;

  function drawCompass() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!dragging) return;
    const dx = curX - anchorX, dy = curY - anchorY, dist = Math.hypot(dx, dy);
    const a = cfg.alpha, rOuter = Math.max(cfg.pauseTh, cfg.rewTh);

    ctx.save();
    ctx.globalAlpha = a;
    ctx.fillStyle = "rgba(11, 15, 25, 0.58)";
    ctx.beginPath(); ctx.arc(anchorX, anchorY, rOuter, 0, Math.PI * 2); ctx.fill();

    ctx.strokeStyle = "rgba(148,163,184,0.42)";
    ctx.lineWidth = 1.5;
    ctx.setLineDash([5, 5]);
    ctx.beginPath(); ctx.arc(anchorX, anchorY, rOuter, 0, Math.PI * 2); ctx.stroke();
    ctx.setLineDash([]);
    ctx.strokeStyle = "rgba(148,163,184,0.3)";
    ctx.beginPath(); ctx.arc(anchorX, anchorY, DEADZONE, 0, Math.PI * 2); ctx.stroke();

    ctx.font = "600 11px Consolas, monospace";
    ctx.textAlign = "center";
    ctx.fillStyle = pendingAction === "pause" ? "#fb7185" : "rgba(203,213,225,0.65)";
    ctx.fillText(isPlaying ? "↑ PAUZA" : "↑ WZNÓW", anchorX, anchorY - rOuter - 8);
    ctx.fillStyle = pendingAction === "rewind" ? "#fde047" : "rgba(203,213,225,0.65)";
    ctx.fillText("↓ COFNIJ", anchorX, anchorY + rOuter + 16);
    ctx.textAlign = "right";
    ctx.fillStyle = (axisLock === "x" && dx < -DEADZONE) ? "#a5b4fc" : "rgba(203,213,225,0.55)";
    ctx.fillText("← WOLNIEJ", anchorX - rOuter - 8, anchorY + 4);
    ctx.textAlign = "left";
    ctx.fillStyle = (axisLock === "x" && dx > DEADZONE) ? "#34d399" : "rgba(203,213,225,0.55)";
    ctx.fillText("SZYBCIEJ →", anchorX + rOuter + 8, anchorY + 4);

    if (pendingAction === "pause") {
      ctx.fillStyle = "rgba(251,113,133,0.24)";
      ctx.beginPath(); ctx.moveTo(anchorX, anchorY); ctx.arc(anchorX, anchorY, rOuter, -Math.PI * 0.75, -Math.PI * 0.25); ctx.closePath(); ctx.fill();
    } else if (pendingAction === "rewind") {
      ctx.fillStyle = "rgba(253,224,71,0.24)";
      ctx.beginPath(); ctx.moveTo(anchorX, anchorY); ctx.arc(anchorX, anchorY, rOuter, Math.PI * 0.25, Math.PI * 0.75); ctx.closePath(); ctx.fill();
    }

    const endX = axisLock === "y" ? anchorX + dx * 0.2 : curX;
    const endY = axisLock === "x" ? anchorY + dy * 0.2 : curY;
    let color = "#38bdf8", label = "";
    if (pendingAction === "pause") { color = "#fb7185"; label = isPlaying ? "⏸ PUŚĆ = PAUZA" : "▶ PUŚĆ = WZNÓW"; }
    else if (pendingAction === "rewind") {
      color = "#fde047";
      const mult = Math.max(1, Math.floor(dy / cfg.rewTh));
      label = `↺ COFNIJ -${mult * cfg.rewWords} słów`;
    } else if (axisLock === "x") {
      const diff = rate - startRate;
      const sign = diff >= 0 ? "+" : "";
      color = diff >= 0 ? "#34d399" : "#a5b4fc";
      label = `${diff >= 0 ? "→" : "←"} ${sign}${diff.toFixed(2)}x  (${rate.toFixed(2)}x)`;
    }

    ctx.strokeStyle = color; ctx.lineWidth = dist > DEADZONE ? 4.5 : 2;
    ctx.beginPath(); ctx.moveTo(anchorX, anchorY); ctx.lineTo(endX, endY); ctx.stroke();
    ctx.fillStyle = "#38bdf8"; ctx.beginPath(); ctx.arc(anchorX, anchorY, 6, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = color; ctx.beginPath(); ctx.arc(endX, endY, 12, 0, Math.PI * 2); ctx.fill();

    if (label) {
      ctx.globalAlpha = Math.min(1, a + 0.25);
      ctx.font = "bold 13px Consolas, monospace";
      const tw = ctx.measureText(label).width + 20;
      ctx.fillStyle = "#0b0f19"; ctx.strokeStyle = color; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.roundRect(endX - tw / 2, endY - 44, tw, 28, 7); ctx.fill(); ctx.stroke();
      ctx.fillStyle = color; ctx.fillText(label, endX - tw / 2 + 10, endY - 25);
    }
    ctx.restore();
  }

  readerEl.addEventListener("mousedown", (e) => {
    if (e.button !== 0) return;
    dragging = true; dragMoved = false; axisLock = null; pendingAction = null;
    anchorX = curX = e.clientX; anchorY = curY = e.clientY;
    startRate = rate;
    readerEl.classList.add("dragging");
    drawCompass();
  });

  window.addEventListener("mousemove", (e) => {
    if (!dragging) return;
    curX = e.clientX; curY = e.clientY;
    const dx = curX - anchorX, dy = curY - anchorY;
    if (Math.hypot(dx, dy) < DEADZONE) { axisLock = null; pendingAction = null; clearPreviewRew(); drawCompass(); return; }
    dragMoved = true;
    if (!axisLock) axisLock = Math.abs(dx) >= Math.abs(dy) ? "x" : "y";
    if (axisLock === "x") {
      clearPreviewRew();
      pendingAction = "speed";
      const eff = dx > 0 ? dx - DEADZONE : dx + DEADZONE;
      setRate(startRate + eff / cfg.speedSens);
    } else {
      if (dy < -cfg.pauseTh) { clearPreviewRew(); pendingAction = "pause"; }
      else if (dy > cfg.rewTh) {
        pendingAction = "rewind";
        const mult = Math.max(1, Math.floor(dy / cfg.rewTh));
        setPreviewRew(Math.max(0, currentIdx - mult * cfg.rewWords));
      } else { clearPreviewRew(); pendingAction = null; }
    }
    drawCompass();
  });

  window.addEventListener("mouseup", () => {
    if (!dragging) return;
    const dy = curY - anchorY;
    dragging = false;
    readerEl.classList.remove("dragging");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    clearPreviewRew();

    if (pendingAction === "pause") togglePlay();
    else if (pendingAction === "rewind") rewindWords(Math.max(1, Math.floor(dy / cfg.rewTh)) * cfg.rewWords);
    else if (pendingAction === "speed") {
      const diff = rate - startRate;
      const sign = diff >= 0 ? "+" : "";
      statusText.textContent = `Prędkość: ${rate.toFixed(2)}x (${sign}${diff.toFixed(2)}x).`;
    }
    axisLock = null; pendingAction = null;
    setTimeout(() => { dragMoved = false; }, 50);
  });

  async function init() {
    const res = await fetch("/api/docs", { cache: "no-store" });
    const data = await res.json();
    docs = data.docs || [];
    neuralVoices = data.neural_voices || [];
    if (!neuralVoices.some(v => v.id === selectedVoiceId) && neuralVoices.length) {
      selectedVoiceId = neuralVoices[0].id;
    }
    renderVoiceButtons();

    const nRes = await fetch("/api/notes", { cache: "no-store" });
    notesArea.value = await nRes.text();

    docSelect.innerHTML = "";
    docs.forEach((d, i) => {
      const opt = document.createElement("option");
      opt.value = i;
      opt.textContent = d.label;
      docSelect.appendChild(opt);
    });
    if (docs.length) await loadDoc(0);
    else {
      renderMarkdown(notesArea.value);
      statusText.textContent = "Załadowano Notatnik — kliknij, aby rozpocząć.";
    }
  }

  async function loadDoc(index) {
    const d = docs[index];
    if (!d) return;
    currentDocIdx = index;
    setMode("reader");
    stopSpeaking(false);
    const res = await fetch(`/api/doc?idx=${index}`, { cache: "no-store" });
    renderMarkdown(await res.text());
    statusText.textContent = `Załadowano: ${d.label} — kliknij w tekst, aby rozpocząć.`;
    if (words.length && selectedVoiceId.startsWith("edge:")) {
      ensureFullEdgeAudio(selectedVoiceId.replace(/^edge:/, "")).catch(() => {});
    }
  }

  renderDesignChips();
  applyAppearance();
  docSelect.onchange = () => loadDoc(Number(docSelect.value));
  init();
})();
</script>
</body>
</html>
"""


def discover_docs(explicit_file: str | None = None) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    seen: set[Path] = set()

    if explicit_file:
        p = Path(explicit_file).resolve()
        if p.is_file():
            found.append({"label": f"[Wybrany] {p.name}", "path": str(p)})
            seen.add(p)

    if BRAIN_DIR.is_dir():
        md_files = sorted(
            [p for p in BRAIN_DIR.glob("*/*.md") if p.is_file()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for p in md_files[:20]:
            rp = p.resolve()
            if rp in seen:
                continue
            seen.add(rp)
            found.append({"label": f"{p.name} ({p.parent.name[:8]})", "path": str(rp)})

    return found


def start_server(docs: list[dict[str, str]], host: str = "127.0.0.1", port: int = 8766) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                self._send(200, HTML_APP.encode("utf-8"), "text/html; charset=utf-8")
                return
            if parsed.path == "/api/docs":
                payload = json.dumps(
                    {
                        "docs": [{"label": d["label"]} for d in docs],
                        "neural_voices": NEURAL_VOICES if HAS_EDGE_TTS else [],
                    }
                ).encode("utf-8")
                self._send(200, payload, "application/json; charset=utf-8")
                return
            if parsed.path == "/api/doc":
                qs = urllib.parse.parse_qs(parsed.query)
                idx = int((qs.get("idx") or ["0"])[0])
                if 0 <= idx < len(docs):
                    text = Path(docs[idx]["path"]).read_text(encoding="utf-8", errors="replace")
                    self._send(200, text.encode("utf-8"), "text/plain; charset=utf-8")
                    return
                self._send(404, b"Not found", "text/plain")
                return
            if parsed.path == "/api/notes":
                self._send(200, read_notes().encode("utf-8"), "text/plain; charset=utf-8")
                return
            if parsed.path.startswith("/api/audio/") and parsed.path.endswith(".mp3"):
                key = parsed.path[len("/api/audio/") : -4]
                if not key.isalnum():
                    self._send(400, b"invalid key", "text/plain")
                    return
                mp3 = CACHE_DIR / f"{key}.mp3"
                if mp3.is_file():
                    self._send(200, mp3.read_bytes(), "audio/mpeg")
                    return
                self._send(404, b"Not found", "text/plain")
                return
            self._send(404, b"Not found", "text/plain")

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/api/notes":
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                save_notes(body.get("content") or "")
                self._send(200, b'{"saved":true}', "application/json; charset=utf-8")
                return
            if parsed.path == "/api/popout":
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
                idx = int(body.get("idx", 0))
                doc_path = docs[idx]["path"] if 0 <= idx < len(docs) else None
                exe_candidates = [
                    Path(__file__).resolve().parent.parent / "bin" / "doc-reader-pad.exe",
                    Path(__file__).resolve().parent.parent / "doc-reader-pad.exe",
                    Path.home() / ".gemini" / "config" / "skills" / "doc-reader-pad" / "bin" / "doc-reader-pad.exe",
                ]
                exe = next((p for p in exe_candidates if p.is_file()), None)
                if not exe:
                    self._send(404, b"doc-reader-pad.exe not found", "text/plain")
                    return
                cmd = [str(exe)]
                if doc_path:
                    cmd.append(doc_path)
                flags = 0
                if os.name == "nt":
                    flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
                subprocess.Popen(cmd, creationflags=flags, close_fds=True)
                self._send(200, b'{"launched":true}', "application/json; charset=utf-8")
                return
            if parsed.path == "/api/tts":
                if not HAS_EDGE_TTS:
                    self._send(503, b"edge-tts not installed", "text/plain")
                    return
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                text = (body.get("text") or "").strip()
                voice = (body.get("voice") or "pl-PL-MarekNeural").strip()
                if not text:
                    self._send(400, b"empty text", "text/plain")
                    return
                try:
                    data = synth_edge_cached(text, voice)
                    self._send(200, json.dumps(data).encode("utf-8"), "application/json; charset=utf-8")
                except Exception as exc:
                    self._send(500, str(exc).encode("utf-8"), "text/plain")
                return
            self._send(404, b"Not found", "text/plain")

    return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    p = argparse.ArgumentParser(description="doc-reader-pad: live voice reader + scratchpad with LMB rubber-band control.")
    p.add_argument("file", nargs="?", default=None, help="Optional .md/.txt file to open first")
    p.add_argument("--port", type=int, default=8766, help="Local port (default: 8766)")
    p.add_argument("--no-open", action="store_true", help="Do not auto-open browser")
    p.add_argument("--clear-cache", action="store_true", help="Delete cached MP3/JSON files and exit")
    args = p.parse_args()

    if args.clear_cache:
        if CACHE_DIR.exists():
            shutil.rmtree(CACHE_DIR)
        print(json.dumps({"cleared": str(CACHE_DIR)}))
        return

    docs = discover_docs(args.file)
    srv = start_server(docs, port=args.port)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"[doc-reader-pad] Running at {url} ({len(docs)} docs, edge_tts={HAS_EDGE_TTS})")
    if not args.no_open:
        threading.Timer(0.3, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
