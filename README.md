# ◈ CipherScope

**CipherScope** is an open, modular cryptanalysis framework and CyberChef-inspired forensic workbench available in **four interfaces** out of the box:

1. **Native Desktop App** (`cipherscope desktop` / `CipherScope-Desktop.vbs` — frameless Windows WebView2 window, zero browser chrome)
2. **Interactive Terminal UI (TUI)** (`cipherscope tui` / `CipherScope-Terminal.bat` — full-screen 3-pane Textual workbench inside any terminal)
3. **Web Workbench** (`cipherscope serve` / `CipherScope-Web.bat` — React 18 + TypeScript + FastAPI SPA with Dark/Light themes, Command Palette `Ctrl+K`, and Gematria Primus Rune Pad)
4. **Rich Headless CLI** (`cipherscope magic`, `analyze`, `run`, `pipeline`, `inspect`, `stego`)

---

## Highlights & Capabilities (52 Built-in Operations + Plugins)

- **Encoders & Utilities** *(strictly separated from ciphers)*: Base64 (standard & URL-safe), Base32, Hex (`0x`, `\x`, `:` delimiters), Binary, Decimal ASCII, Unicode Escapes (`\uXXXX` & `U+XXXX`), URL, Morse (`EN` & `RU`), HTML Entities, Reverse, Case, Filter/Strip.
- **Classical Ciphers**: Caesar (`EN`, `RU`, `RU32`, custom alphabet), ROT13, ROT47, Atbash, Affine (coprime validation), Vigenère, Rail Fence, Simple Substitution, single/repeating-key XOR.
- **Advanced Historical & Matrix Ciphers**: Beaufort, Autokey, Playfair, Columnar Transposition, Polybius Square, Bifid, Hill (`2×2` & `3×3 mod 26` with modular matrix inverse), and **Enigma M3** (rotors `I–V`, reflectors `UKW-B/C`, ring settings, plugboard, authentic double-stepping).
- **Modern Crypto & Hashes**: OpenSSL-backed AES (`ECB`, `CBC`, `CTR`, `GCM` AEAD), ChaCha20, RC4 (`RC4-dropN`), MD5, SHA-1, SHA-256, SHA-512, BLAKE2b, HMAC.
- **Cicada 3301 / Liber Primus Module**: Canonical 29-rune *Gematria Primus* table (`ᚠ`..`ᛠ`, primes `2..109`), greedy digraph transliteration (`ING`, `TH`, `EO`, `OE`, `AE`, `IA`, `EA`), prime & word sum calculator, Rune Atbash, Rune Caesar, Rune Vigenère (with skip-runes), and Prime / Euler Totient `φ(p) = p − 1` shift.
- **Telemetry, Auto-Detection & Magic Cracker**: Shannon entropy, Index of Coincidence (`EN`/`RU`), Chi-Squared, n-grams, Kasiski examination + IC period ranking, and bounded multi-layer **Magic** hypothesis search (with coordinate-descent Vigenère key refinement and 1-click recipe loading).
- **Forensic File Inspector & Steganography**: Magic byte signatures, embedded file carving scan, PNG/EXIF/WAV metadata, block entropy chart, ASCII strings, structured 16-byte Hex Inspector, image LSB + 8 visual bit-planes, and WAV PCM LSB extraction.
- **Plugins & SQLite History**: Drop `.py` files into `plugins/` (see `plugins/example_tap_code.py`) and hot-reload without restarting; save experiments, notes, and recipe templates to SQLite or export/import JSON.

---

## Quick Start

### Installation

```powershell
git clone https://github.com/phant0mcyber01-hud/CipherScope.git
cd CipherScope
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 1. Native Desktop Application
Double-click **`CipherScope-Desktop.vbs`** (silent GUI launch) or **`CipherScope-Desktop.bat`**, or run:

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m cipherscope desktop
```

### 2. Interactive Terminal Workbench (TUI)
Double-click **`CipherScope-Terminal.bat`**, or run:

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m cipherscope tui
```

**TUI Shortcuts:** `F5` Bake · `F2` Magic · `F3` Analyze · `F4` Cycle Samples · `F6` Save Experiment · `F7` Output→Input · `Ctrl+L` RU/EN · `Ctrl+R` Clear · `Ctrl+Q` Quit.

### 3. Web Workbench
Double-click **`CipherScope-Web.bat`**, or run:

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m cipherscope serve --host 127.0.0.1 --port 8000
```

**Web / Desktop Shortcuts:** `Ctrl+K` Command Palette · `Ctrl+Enter` Bake · Sun/Moon button toggles **Obsidian Bench (Dark)** / **Archival Daylight (Light)**.

### 4. Headless CLI

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m cipherscope
.\.venv\Scripts\python.exe -m cipherscope list
.\.venv\Scripts\python.exe -m cipherscope magic -t "KHOOR ZRUOG"
.\.venv\Scripts\python.exe -m cipherscope analyze -t "ᚹᛖᛚᚳᚩᛗᛖ•ᛈᛁᛚᚷᚱᛁᛗ"
.\.venv\Scripts\python.exe -m cipherscope run caesar -t "KHOOR ZRUOG" -p mode=decrypt -p shift=3
.\.venv\Scripts\python.exe -m cipherscope inspect path\to\sample.png
.\.venv\Scripts\python.exe -m cipherscope stego path\to\sample.png --channels RGB --bit-plane 0
```

---

## Development & Testing

```powershell
# Run full backend + TUI + API test suite
.\.venv\Scripts\python.exe -m pytest -v

# Rebuild frontend assets (only needed when editing frontend/src)
cd frontend
npm install
npm run build
```

## Architecture

```
CipherScope/
├── CipherScope-Desktop.vbs      # Console-free Windows native desktop launcher
├── CipherScope-Desktop.bat      # Desktop app launcher
├── CipherScope-Terminal.bat     # Full-screen Terminal UI (TUI) launcher
├── CipherScope-Web.bat          # Local web server launcher
├── backend/cipherscope/
│   ├── core/                    # DataPayload, OperationSpec, alphabets, limits, registry
│   ├── encoders/                # Base64/32, Hex, Binary, ASCII, Unicode, URL, Morse, HTML
│   ├── ciphers/                 # classic.py, advanced.py (Enigma/Hill/...), modern.py (AES/ChaCha20/RC4)
│   ├── modules/liber_primus/    # Decoupled 29-rune Gematria Primus & Cicada operations
│   ├── analysis/                # EN/RU frequencies, stats, Kasiski, auto-detector, Magic
│   ├── pipeline/                # Step execution, breakpoints, JSON recipe import/export
│   ├── files/                   # Binary inspector & image/WAV LSB steganography
│   ├── plugins/                 # Safe dynamic plugin loader
│   ├── storage/                 # SQLite persistence for experiments & recipes
│   ├── api/                     # FastAPI server + static SPA hosting
│   ├── tui/                     # Textual + Rich interactive Terminal Workbench
│   ├── desktop/                 # PyWebView native window launcher
│   └── cli/                     # Rich CLI entrypoint
├── plugins/example_tap_code.py  # Working Tap Code plugin example
├── frontend/                    # React + TypeScript + Vite + Tailwind CSS workbench (with prebuilt dist/)
└── tests/                       # Pytest suite (encoders, ciphers, Liber Primus, Magic, TUI, files, API)
```
