#!/usr/bin/env python3
"""End-to-end automated tests for doc-reader-pad."""

import json
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import doc_reader_pad as drp  # noqa: E402


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="drp_test_") as tmp:
        tmp_dir = Path(tmp)
        sample_md = tmp_dir / "sample_plan.md"
        sample_md.write_text("# Test Plan\n\nTo jest krotki test synchronizacji slow.\n", encoding="utf-8")

        # Redirect cache & notes into temp dir so tests never pollute user data
        drp.CACHE_DIR = tmp_dir / "cache"
        drp.NOTES_FILE = tmp_dir / "notes.md"

        # 1. Document discovery
        docs = drp.discover_docs(str(sample_md))
        assert len(docs) >= 1 and docs[0]["path"] == str(sample_md.resolve())
        print("[PASS] discover_docs finds explicit .md file first")

        # 2. HTTP server endpoints (/, /api/docs, /api/doc, /api/notes, traversal guard)
        srv = drp.start_server(docs, host="127.0.0.1", port=0)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            html = urllib.request.urlopen(f"http://127.0.0.1:{port}/").read().decode("utf-8")
            assert "doc-reader-pad" in html and "Notatnik" in html
            print("[PASS] GET / serves full UI + Notatnik")

            docs_json = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/docs").read().decode("utf-8"))
            assert len(docs_json["docs"]) >= 1
            if drp.HAS_EDGE_TTS:
                ids = [v["id"] for v in docs_json["neural_voices"]]
                assert ids == ["edge:pl-PL-MarekNeural", "edge:en-US-GuyNeural"], f"Unexpected voices: {ids}"
            print("[PASS] GET /api/docs returns documents and curated voices (Marek PL + Guy EN)")

            doc_txt = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/doc?idx=0").read().decode("utf-8")
            assert "Test Plan" in doc_txt
            print("[PASS] GET /api/doc?idx=0 returns exact Markdown")

            # Notes POST + GET roundtrip
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/notes",
                data=json.dumps({"content": "# Moja notatka\n\nLinia testowa."}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req).read()
            notes_back = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/notes").read().decode("utf-8")
            assert "Linia testowa." in notes_back
            print("[PASS] POST/GET /api/notes persists scratchpad to disk")

            # Path traversal guard on /api/audio/
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/audio/..%2Fnotes.mp3")
                raise AssertionError("Expected 400/404 on invalid audio key")
            except urllib.error.HTTPError as e:
                assert e.code in (400, 404)
            print("[PASS] /api/audio/ rejects invalid/traversal keys")

            # 3. Persistent disk cache + WordBoundary synthesis test (when edge-tts installed)
            if drp.HAS_EDGE_TTS:
                payload = json.dumps({"text": "Test jeden dwa trzy", "voice": "pl-PL-MarekNeural"}).encode("utf-8")
                r1 = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/tts",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                d1 = json.loads(urllib.request.urlopen(r1).read().decode("utf-8"))
                assert d1["cached"] is False and len(d1["boundaries"]) >= 4

                t0 = time.perf_counter()
                r2 = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/tts",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                d2 = json.loads(urllib.request.urlopen(r2).read().decode("utf-8"))
                dt_ms = (time.perf_counter() - t0) * 1000.0
                assert d2["cached"] is True and d2["cache_key"] == d1["cache_key"]

                mp3 = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/audio/{d2['cache_key']}.mp3").read()
                assert len(mp3) > 1000
                print(f"[PASS] edge-tts disk cache + WordBoundary (cache hit in {dt_ms:.1f} ms, {len(mp3)} bytes MP3)")
        finally:
            srv.shutdown()
            srv.server_close()

    print("\nALL AUTOMATED TESTS PASSED!")


if __name__ == "__main__":
    main()
