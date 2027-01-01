<div align="center">

# Gureum (구름) — Local-First Personal AI Assistant

**English** | [한국어](README.ko.md) | [简体中文](README.zh.md) | [日本語](README.ja.md)

A personal AI assistant that runs entirely on your own PC — with **zero vendor cloud relay**, **bring-your-own AI** (local GPU or your own API key), **direct QR-paired Android app**, and **built-in safety confirmation cards**.

`v0.2.5` · MIT License · Local-First · Tool Diet (`tool_search`) & Hallucination Guardrails · Fast 4-Role Screen Control & Guide Mode · LLM-First Briefing & Triage · Voice & Text · Audio/Video Streaming · Multi-Language (`한국어` · `English` · `中文` · `日本語`)

<br>

![Gureum Demo](docs/demo.gif)

</div>

---

## Why Gureum?

- **100% Local-First, Zero Relay Servers**: Runs on `127.0.0.1` on your PC. When you pair your Android phone or a second PC, they connect **directly** to your main PC over self-signed HTTPS with **certificate fingerprint pinning** — never through a third-party server.
- **Proactive Personal Assistant — LLM-First Synthesis + Code Guardrail**: Your connected AI synthesizes daily briefings and scans emails with full local context — grouping related events (e.g., booking confirmation + payment receipt), catching customs/delivery milestones, filtering ads & promo LIVE noise, and verifying every amount/number against source data to block hallucinations (with automatic rule fallback when offline). Stored 100% locally on your own PC.
- **Bring Your Own AI**: Connect any OpenAI-compatible local AI server (LM Studio, Ollama, llama.cpp, vLLM) on this PC or your LAN, or plug in your own Claude / GPT / Gemini API key. Keys are encrypted with OS credential protection (Windows DPAPI) and never leave your PC except to the provider you chose.
- **Tool Diet (`도구다이어트.py` · `tool_search`) & Safety Guardrails**: Keeps only essential core tools loaded upfront and discovers/loads specialized tools on demand across 4 languages (`ko`/`en`/`zh`/`ja`) to cut prompt overhead and tool misfires; blocks hallucinated product/model codes not present in user prompts, strips raw Markdown from notification cards, and recognizes multilingual correction/cancel phrases.
- **Fast Screen-Control Planner (`화면고속.py`)**: 4-role latency routing (`motor(low)` → `decide(high)` → `brain(high)` + sub-ms OS/UI state-diff verify), zero-vision instant shortcuts for safe app launch/navigation, up to 4-step safe action batches, non-destructive **Guide Mode** (highlights only, zero clicks), and instant human-input yield + payment/password guardrails.
- **Ask Before Acting (Safety Gate)**: Actions with external impact — sending/deleting mail, creating/deleting calendar events, clearing memory, deleting subscriptions, pairing a new device, clicking/submitting on websites — always display a clear confirmation card before execution. AI cannot bypass confirmation.
- **4 Languages Built-In**: Switch seamlessly between **Korean (`한국어`), English, Simplified Chinese (`中文`), and Japanese (`日本語`)** in both the PC web UI and the Android app. Changing language also guides Gureum's replies automatically.
- **Voice Conversation (Zero-Setup + Local Server)**: Click the mic button to talk hands-free in Korean, English, Chinese, or Japanese using built-in browser speech, or connect your own local Whisper STT & OpenAI-compatible TTS server (Kokoro, Piper, CosyVoice, etc.) with speed control (`1.0x / 1.2x / 1.4x`) and instant barge-in.
- **Direct Phone App & Multi-PC Bridge**:
  - **Android App (`android/`)**: Pair via QR code or pairing link, certificate-pinned HTTPS WebView, biometric/PIN app lock, optional 15-minute local update polling (no push server).
  - **Another PC (`붙는다리.py`)**: Use your main PC's Gureum from a lightweight laptop without configuring AI twice.

---

## Quick Start (3 Steps)

### Requirements
- Python 3.11+
- Core packages: `pipecat-ai`, `fastapi`, `uvicorn`, `httpx`, `openai`, `loguru`
- Optional for documents & attachments: `pypdfium2`, `openpyxl`, `xlrd`, `python-pptx`, `python-hwpx`, `olefile`, `lxml`, `Pillow`
- Optional for Phone/Multi-PC Pairing: `cryptography`

### Launch
1. **Windows**: Double-click `켜기.bat` — **macOS (Apple Silicon & Intel)**: Double-click `켜기_mac.command` (or build a native app icon via `python3 macos/make_mac_app.py --out ~/Applications`; see [`macos/README.md`](macos/README.md)) — or run:
   ```bash
   python -X utf8 구름_본체.py --열기
   ```
2. Your browser opens `http://127.0.0.1:29100/`.
3. Pick your language (`English / 한국어 / 中文 / 日本語`) at the top of the setup screen, connect a running local AI or enter your cloud API key, run **Test Connection**, and start chatting!

Environment variables:
- `GUREUM_PORT`: HTTP port (default `29100`)
- `GUREUM_DATA`: User data directory (default `%LOCALAPPDATA%\Gureum` on Windows, `~/Library/Application Support/Gureum` on macOS)

---

## Current Capabilities (`v0.2.5`)

| Area | What Works Today |
|---|---|
| **Chat & Multi-Language** | Real-time streaming text chat, 4-language UI & reply switcher (`ko`/`en`/`zh`/`ja`), Light/Dark theme, shared conversation across paired devices |
| **AI Model Connection** | Auto-detect local AI servers (Ollama, LM Studio, llama.cpp), LAN IP scan, Claude/GPT/Gemini API keys, real round-trip connection test |
| **Memory & Diary** | Long-term facts (`remember`/`forget` with confirmation), automatic daily conversation summaries saved locally, automatic secret masking |
| **Proactive Life Assistant** | **LLM-first event-grouped daily briefing & smart email scanner** (merges booking + receipt pairs, catches customs/delivery milestones, filters ads/promo LIVE/SNS stories, blocks fabricated amounts/numbers via code guardrail, automatic rule fallback), life routines, multi-step long-term plans, saved taste/place course planner, subscription renewal tracker, parcel vault, recent alerts context memory & `recent_alerts` lookup |
| **Multi-AI Group Room** | Ask multiple connected AIs (local & cloud) the same question simultaneously in the Room tab (`단톡방`) or via `ai_council`, compare side by side, and hand off answers to chat |
| **Voice Conversation** | Hands-free 4-language voice chat (`목소리.py` / `화면/voice.js`): zero-setup browser STT+TTS out of the box, or connect your own local Whisper STT & TTS servers with speed control & instant barge-in |
| **Tools & Files** | 42 built-in tools with **on-demand `tool_search` (`도구다이어트.py`)** + hallucinated model-code guardrail & plain-text alert sanitization, web search, page reader, YouTube search, weather, air quality, calculator, FX rates, Excel/PPTX/HWPX document generator, **universal file upload up to 100MB (audio/video/images/ZIP/Office/PDF/3D, executables blocked) & Discord-style in-app HTTP 206 audio/video streaming (`send_file`, `/api/media/{id}`)** |
| **Google Calendar & Mail** | Direct Google OAuth card, IMAP/SMTP mail (read-only inbox + confirm-before-send/move/trash, prompt-injection warnings) |
| **Browser & Site Actions** | Zero-open-port Chrome pipe (`--remote-debugging-pipe`), SSRF/LAN blocking, isolated in-app login window, approval-level site actions that stop at CAPTCHAs & passwords |
| **Phone App & Multi-PC** | Direct QR pairing, EC P-256 cert fingerprint pinning, Android biometric lock, optional local update alerts (`android/`) |
| **Coming Next** | Desktop screen control, signed installers (`아직_안_붙인_것.md`) |

---

## Screenshots

| Daily Briefing & Local Life Assistant | Ask-Before-Acting Safety Card |
|---|---|
| ![Daily Briefing](docs/demo_chat_briefing.png) | ![Safety Card](docs/demo_safety_card.png) |
| **Multi-AI Group Room (Side-by-Side)** | **4-Language · Voice · QR Phone Pairing** |
| ![Multi-AI Room](docs/demo_multi_ai_room.png) | ![Voice & Settings](docs/demo_voice_settings.png) |

---

## Security & Privacy Architecture

- **Loopback Only by Default**: Main server binds exclusively to `127.0.0.1`. Device Gateway (`기기관문.py`) is **OFF by default** and only listens on LAN/Tailscale interfaces when explicitly enabled.
- **No Plaintext Secrets**: API keys, mail app passwords, and device tokens are locked via Windows DPAPI (`보호저장.py`) / Android Keystore (`Store.kt`). If OS encryption fails, Gureum refuses to save.
- **Prompt Injection Defense**: Content read from web pages, emails, or uploaded files is strictly marked as untrusted data; any outbound action triggered after reading external content requires an explicit button click on the confirmation card.
- **Google Calendar Privacy Guard**: Calendar data is never sent to AI providers that may train on user inputs, and is excluded from conversation diaries.

---

## Running Tests

All tests run offline against local mock servers (zero external network calls):

```bash
python -X utf8 tools/전체검사.py      # Full security, allowlist, private-word, and 17 unit test suites
python -X utf8 시험/돌려보기.py        # End-to-end integration test suite (250+ checks)
python -X utf8 시험/test_다국어.py     # 4-language backend, UI, README, and Android resource checks
```

Android phone app build & unit tests (`android/README.md`):
```bash
python android/build_apk.py --offline
```

---

## License & Notices

Released under the **MIT License** — see [`LICENSE`](LICENSE), [`NOTICE.md`](NOTICE.md), and [`배포전_확인목록.md`](배포전_확인목록.md).
