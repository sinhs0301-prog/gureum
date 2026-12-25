# Gureum for macOS (Apple Silicon & Intel)

Gureum runs natively on macOS — with **Apple Silicon Unified Memory detection**, **macOS Keychain + AES-256-GCM secret encryption**, **zero-open-port Chrome pipe**, and **4-language Voice & Text UI**.

## Quick Start (macOS)

1. Install Python 3.11+ (e.g., `brew install python@3.11`) and dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install pipecat-ai fastapi uvicorn httpx openai loguru cryptography
   ```
   *(Optional for documents & attachments: `pip install pypdfium2 openpyxl xlrd python-pptx python-hwpx olefile lxml Pillow`)*
2. Allow double-click execution once:
   ```bash
   chmod +x 켜기_mac.command
   ```
3. Double-click **`켜기_mac.command`** in Finder (or run `python3 -X utf8 구름_본체.py --열기`).
4. Connect your local Mac AI (**LM Studio**, **Ollama**, **llama.cpp**, or **MLX server**) or your own cloud API key!

## Optional: Build a Native `Gureum.app` Icon

```bash
python3 macos/make_mac_app.py --out ~/Applications
```
This creates a double-clickable **`Gureum.app`** bundle (with app icon and microphone permission description) that launches Gureum straight into your browser.

## macOS Storage & Security

- **User Data**: `~/Library/Application Support/Gureum` (override with `GUREUM_DATA`)
- **Secret Storage (`보호저장.py`)**: Uses your macOS login **Keychain** (`kr.gureum.local.masterkey`) + **AES-256-GCM** — API keys, mail app passwords, and device pairing credentials are never written in plaintext.
- **Zero-Open-Port Chrome (`크롬통로.py`)**: Detects Chrome / Edge / Chromium in `/Applications` and talks exclusively over `--remote-debugging-pipe` (fd 3/4, zero network ports).
- **Direct Phone Pairing (`기기관문.py`)**: Works over your home Wi-Fi or macOS Tailscale (`/Applications/Tailscale.app`) with self-signed EC P-256 TLS fingerprint pinning.
