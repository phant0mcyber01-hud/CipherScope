"""Tests for pipeline execution, breakpoints, recipe JSON, plugins, files, stego, DB, and API."""

import io
import wave
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from cipherscope.api.app import create_app
from cipherscope.core.registry import initialize_registry
from cipherscope.core.types import DataPayload
from cipherscope.files.inspector import inspect_file
from cipherscope.files.stego import analyze_stego
from cipherscope.pipeline.engine import export_recipe, import_recipe, run_pipeline
from cipherscope.storage.db import StorageDB


def test_pipeline_breakpoints_and_recipe_json():
    initialize_registry()
    steps = [
        {"op_id": "base64_encode", "params": {}},
        {"op_id": "reverse_text", "params": {"mode": "chars"}, "enabled": False},
        {"op_id": "base64_decode", "params": {}, "breakpoint": True},
        {"op_id": "rot13", "params": {}},
    ]
    res = run_pipeline(DataPayload.from_text("CipherScope"), steps)
    assert res["stopped_at_breakpoint"] == 2
    assert res["steps"][1]["status"] == "skipped"
    assert res["output"]["text"] == "CipherScope"

    raw_json = export_recipe(steps, name="Demo")
    name, loaded = import_recipe(raw_json)
    assert name == "Demo" and len(loaded) == 4


def test_plugin_tap_code_loaded():
    reg = initialize_registry()
    assert reg.has("plugin_tap_code_encode")
    assert reg.has("plugin_tap_code_decode")
    enc = reg.get("plugin_tap_code_encode").fn(DataPayload.from_text("HELLO"), {"style": "digits", "symbol": "."}).payload
    dec = reg.get("plugin_tap_code_decode").fn(enc, {}).payload
    assert dec.as_text() == "HELLO"


def test_file_inspector_and_png_wav_stego():
    # Create synthetic PNG with LSB-encoded message "HIDDEN_FLAG!" in RGB channel LSBs
    img = Image.new("RGB", (64, 64), (100, 120, 140))
    secret = b"HIDDEN_FLAG!\x00"
    bits = []
    for byte in secret:
        for shift in range(7, -1, -1):
            bits.append((byte >> shift) & 1)
    pixels = list(img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata())
    new_pixels = []
    bi = 0
    for r, g, b in pixels:
        if bi < len(bits):
            r = (r & ~1) | bits[bi]; bi += 1
        if bi < len(bits):
            g = (g & ~1) | bits[bi]; bi += 1
        if bi < len(bits):
            b = (b & ~1) | bits[bi]; bi += 1
        new_pixels.append((r, g, b))
    img.putdata(new_pixels)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    # Append fake embedded ZIP header to test embedded signature scanner
    png_bytes = buf.getvalue() + b"PK\x03\x04embedded_test_payload"

    insp = inspect_file(png_bytes, filename="stego.png")
    assert insp["file_type"] == "PNG"
    assert any("ZIP" in s["signature"] for s in insp["embedded_signatures"])
    assert any("embedded_test_payload" in s["value"] for s in insp["strings"])

    st = analyze_stego(png_bytes, filename="stego.png", channels="RGB", bit_plane=0, max_bytes=64, include_planes=True)
    assert st["lsb"]["ascii_head"] == "HIDDEN_FLAG!"
    assert len(st["bit_planes"]) == 8

    # Synthetic WAV LSB test
    wav_secret = b"WAV_OK\x00"
    wbits = [(byte >> shift) & 1 for byte in wav_secret for shift in range(7, -1, -1)]
    samples = bytearray()
    for i in range(128):
        val = 128 & ~1
        if i < len(wbits):
            val |= wbits[i]
        samples.append(val)
    wbuf = io.BytesIO()
    with wave.open(wbuf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(8000)
        w.writeframes(bytes(samples))
    wst = analyze_stego(wbuf.getvalue(), filename="test.wav", max_bytes=32, include_planes=False)
    assert wst["lsb"]["ascii_head"] == "WAV_OK"


def test_sqlite_storage_and_api_end_to_end(tmp_path: Path):
    db_file = tmp_path / "test_cs.db"
    db = StorageDB(db_path=db_file)
    exp = db.create_experiment("Test Exp", [{"op_id": "rot13", "params": {}}], input_text="Hello", output_preview="Uryyb", notes="note1", tags="ctf")
    assert db.list_experiments(search="note1")[0]["id"] == exp["id"]
    updated = db.update_experiment(exp["id"], notes="note2")
    assert updated and updated["notes"] == "note2"
    assert db.delete_experiment(exp["id"]) is True

    app = create_app(db_path=db_file)
    client = TestClient(app)

    assert client.get("/api/health").status_code == 200
    ops = client.get("/api/operations").json()["operations"]
    assert any(o["id"] == "enigma" for o in ops)
    assert any(o["id"] == "lp_prime_totient_shift" for o in ops)
    assert any(o["id"] == "plugin_tap_code_encode" for o in ops)

    pipe = client.post("/api/pipeline/run", json={"input_text": "KHOOR", "steps": [{"op_id": "caesar", "params": {"mode": "decrypt", "shift": 3}}]})
    assert pipe.status_code == 200
    assert pipe.json()["output"]["text"] == "HELLO"

    mag = client.post("/api/magic", json={"input_text": "KHOOR ZRUOG"})
    assert mag.status_code == 200
    assert any("HELLO WORLD" in r["output_preview"].upper() for r in mag.json()["results"])

    created = client.post("/api/experiments", json={"title": "API Exp", "input_text": "KHOOR", "recipe": [{"op_id": "caesar", "params": {"shift": 3}}], "output_preview": "HELLO"})
    assert created.status_code == 200
    eid = created.json()["id"]
    assert len(client.get("/api/experiments").json()["experiments"]) == 1
    assert client.delete(f"/api/experiments/{eid}").status_code == 200

    # Verify static SPA path traversal protection
    traversal = client.get("/..%2f..%2fpyproject.toml")
    assert "[build-system]" not in traversal.text


def test_corrupted_png_chunk_bounds_safety():
    # Craft a PNG header with a tEXt chunk claiming 999999 bytes length on a 32-byte buffer
    malformed_png = b"\x89PNG\r\n\x1a\n\x00\x0f\x42\x3ftEXtTitle\x00Truncated"
    insp = inspect_file(malformed_png, filename="corrupt.png")
    assert insp["file_type"] == "PNG"
    assert "PNG:Title" not in insp["metadata"]
