# Third-Party Notices & Attributions

Gureum is released under the **MIT License** (`LICENSE`).
This repository uses or interoperates with the following third-party open-source components and public data sources:

## 1. Python Dependencies (installed separately by the user)

| Package | Usage | License |
|---|---|---|
| `pipecat-ai` | Conversation & tool pipeline | BSD-2-Clause |
| `fastapi` / `starlette` | Local HTTP API & web UI serving | MIT / BSD-3-Clause |
| `uvicorn` | ASGI server | BSD-3-Clause |
| `httpx` | HTTP client | BSD-3-Clause |
| `openai` | OpenAI-compatible client | Apache-2.0 |
| `pydantic` | Data validation | MIT |
| `loguru` | Local logging | MIT |
| `cryptography` | Self-signed TLS certificates for direct device pairing | Apache-2.0 / BSD-3-Clause |
| `pypdfium2` | Local PDF reading (replaces AGPL PDF libraries) | BSD-3-Clause / Apache-2.0 |
| `openpyxl` | Excel (`.xlsx`) reading & generation | MIT |
| `xlrd` | Legacy Excel (`.xls`) reading | BSD |
| `python-pptx` | PowerPoint (`.pptx`) generation | MIT |
| `python-hwpx` | Hangul (`.hwpx`) generation | Apache-2.0 |
| `olefile` | Legacy Hangul (`.hwp`) reading | BSD-2-Clause |
| `lxml` | XML parsing for Office/Hangul files | BSD-3-Clause |
| `Pillow` | Image resizing | MIT-CMU (HPND) |

## 2. Vendored File

| File | Source | License |
|---|---|---|
| `qrcodegen.py` | QR Code generator library by Project Nayuki (`https://www.nayuki.io/page/qr-code-generator-library`) | MIT (original header preserved unmodified) |

## 3. Android Phone App (`android/`)

Built from source using Gradle; dependencies are fetched at build time:

| Package | Version | License |
|---|---|---|
| `com.journeyapps:zxing-android-embedded` & ZXing Core | 4.3.0 | Apache-2.0 |
| `androidx.core:core` & transitive AndroidX libraries | 1.15.0 | Apache-2.0 |
| Kotlin Standard Library | Build Kotlin version | Apache-2.0 |

## 4. Public Data Sources (accessed directly from the user's PC, never through a vendor server)

- **Open-Meteo** (`https://open-meteo.com/`): Weather, geocoding, and air-quality forecasts (CC BY 4.0 attribution link included in responses; non-commercial free tier).
- **Frankfurter / Open ER-API**: Reference FX rates (attribution included in responses).
- **Optional WSL Work PC downloads**: When explicitly consented by the user, the user's PC downloads official Ubuntu 24.04 LTS, Google Chrome, and Noto CJK fonts (SIL OFL 1.1) directly from their respective upstream sources; none of those binaries are bundled in this repository.
