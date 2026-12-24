# ◈ CipherScope

**CipherScope** is an open, modular cryptanalysis framework and forensic workbench built primarily as a **standalone Native Desktop Application** and an **interactive Terminal Application (TUI)**, sharing a single C/Rust-accelerated engine.

---

## Primary Modes

### 1. Native Desktop Application (Zero-HTTP Direct IPC)
Runs as a native Windows GUI process (`cipherscope-desktop.exe` / Edge WebView2) communicating **directly in-process** with the Python/OpenSSL/Rust core via `window.pywebview.api` — **no localhost HTTP/Uvicorn server required**, instant startup, and native Windows Explorer Open/Save file dialogs.

- **Console-free GUI launch**: double-click **`CipherScope-Desktop.vbs`** or **`CipherScope-Desktop.bat`**
- **Executable entrypoint**:
  ```powershell
  .\.venv\Scripts\cipherscope-desktop.exe
  ```

### 2. Interactive Terminal Application (TUI)
Full-screen 3-pane terminal workbench built with **Textual + Rich**, including debounced live pipeline execution, automated hypothesis cracking, signal telemetry charts, **binary File Inspector & Image/WAV LSB Steganography (`F8`)**, undoable pipeline edits (`Ctrl+Z`), and SQLite experiment history.

- **Double-click**: **`CipherScope-Terminal.bat`**
- **Executable entrypoint**:
  ```powershell
  .\.venv\Scripts\cipherscope-tui.exe
  ```
- **TUI Keybindings**: `F5` Execute · `F2` Auto-Crack (`Enter` applies pipeline) · `F3` Telemetry · `F4` Samples · `F8` Files & Stego · `F6` Save Experiment · `F7` Output→Input · `Ctrl+Z` Undo Clear · `Ctrl+L` RU/EN · `Ctrl+Q` Quit.

### 3. Headless CLI (& Optional Local API Server)

```powershell
.\.venv\Scripts\cipherscope.exe list
.\.venv\Scripts\cipherscope.exe magic -t "KHOOR ZRUOG"
.\.venv\Scripts\cipherscope.exe analyze -t "ᚹᛖᛚᚳᚩᛗᛖ•ᛈᛁᛚᚷᚱᛁᛗ"
.\.venv\Scripts\cipherscope.exe run caesar -t "KHOOR ZRUOG" -p mode=decrypt -p shift=3
.\.venv\Scripts\cipherscope.exe inspect path\to\sample.png
.\.venv\Scripts\cipherscope.exe stego path\to\sample.png --channels RGB --bit-plane 0
```

*(Optional headless HTTP API / browser server remains available via `cipherscope serve --port 8000`.)*

---

## Installation

```powershell
git clone https://github.com/phant0mcyber01-hud/CipherScope.git
cd CipherScope
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install --no-deps --no-build-isolation -e .
```

---

## Multi-Layer Engine & Optimizations (52 Operations + Plugins)

- **C-Accelerated Classical Ciphers & Bitstreams**: Cached `str.translate` tables for monoalphabetic shifts/substitutions (`Caesar`, `ROT13`, `ROT47`, `Atbash`, `Affine`, `Substitution`), `bytes.translate` for single-byte XOR, and 16 KB phase-aligned C big-int chunks for repeating-key XOR (`>100 MB/s`).
- **Rust + OpenSSL Modern Crypto**: `AES` (`ECB`, `CBC`, `CTR`, `GCM`), `ChaCha20`, `RC4-dropN`, `SHA-2`, `BLAKE2b`, `HMAC`.
- **Advanced Historical & Matrix Ciphers**: `Enigma M3` (rotors `I–V`, reflectors `UKW-B/C`, rings, plugboard, authentic double-stepping), `Hill` (`2×2` & `3×3 mod 26`), `Playfair`, `Bifid`, `Beaufort`, `Autokey`, `Columnar`, `Polybius`.
- **Cicada 3301 / Liber Primus Module**: Canonical 29-rune *Gematria Primus* (`ᚠ`..`ᛠ`, primes `2..109`), greedy digraph transliteration, prime word sums, Rune Atbash/Caesar/Vigenère, and Euler Totient `φ(p) = p − 1` shift.
- **Off-Thread Telemetry & Magic Cracker**: Dedicated TypeScript Web Worker (`telemetry.worker.ts`) for zero-lag entropy/IC stream metrics in GUI + C-backed `bytes.count` Shannon entropy, pre-filtered Kasiski examination, and integer-histogram Vigenère coordinate-descent solver.
- **Forensic File Inspector & Steganography**: Magic signatures, embedded file carving scan, PNG/EXIF/WAV metadata, block entropy chart, strings, 3-column Hex Inspector, image LSB + 8 visual bit-planes (`libpng`/`Pillow`), and WAV PCM LSB.

## Testing

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
