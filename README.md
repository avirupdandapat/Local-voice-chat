# Local Voice Chat

A local, browser-based voice assistant built with **FastRTC + Ollama + Kokoro TTS**.

The app captures your speech in the browser, transcribes it locally, sends text to a local LLM, and streams spoken responses back to you in real time.

## Architecture Diagram

![Local Voice Chat Architecture](architecture-diagram.svg)

## Features

- Fully local voice loop (speech -> text -> LLM -> speech)
- Browser UI hosted on `http://127.0.0.1:7860`
- Local STT using `moonshine/base` (via FastRTC)
- Local LLM inference through Ollama (`smollm2` by default)
- Local TTS using Kokoro with configurable voice/speed/language
- Startup LLM health check (connectivity, model availability, probe response)
- Simple environment-variable-based configuration

## Tech Stack and Libraries

Core runtime:

- Python `>=3.10`
- `fastrtc[vad,stt,tts]>=0.0.34`

Speech/ML dependencies:

- `transformers>=4.46.0`
- `torch>=2.2.0`
- `accelerate>=0.34.0`
- `safetensors>=0.4.0`
- `sentencepiece>=0.2.0`

External service:

- [Ollama](https://ollama.com/) running locally (default endpoint: `http://localhost:11434`)
- Default LLM: `smollm2`

## How It Works (Code-Level Flow)

Implementation is in `main.py`.

1. `stt = get_stt_model(model="moonshine/base")`
1. `tts = get_tts_model(model="kokoro")`
1. Browser sends audio to FastRTC stream (`modality="audio"`, `mode="send-receive"`)
1. `voice_chat_handler(audio)` transcribes audio using `stt.stt(audio)`
1. Transcribed text is sent to Ollama via `POST /api/chat` in `ask_llm(prompt)`
1. LLM response text is converted to streaming speech with `tts.stream_tts_sync(...)`
1. Audio chunks are streamed back to the browser

If STT returns empty text, the app responds with: `I did not catch that. Please try again.`

## Product UI and What It Looks Like

The app launches FastRTC's built-in web UI on `127.0.0.1:7860`.

UI behavior:

- Minimal single-page voice chat interface
- Microphone-based interaction in the browser
- Real-time send/receive audio streaming
- Speak, pause, and receive synthesized voice response

Notes:

- This project currently uses FastRTC's default UI (no custom frontend files in this repository)
- UI appearance and controls come from FastRTC's generated interface

## Installation

### 1) Prerequisites

- Python 3.10+
- Ollama installed and running locally

### 2) Create environment and install deps

```bash
uv python install 3.10
uv venv --clear --seed --python 3.10 .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
# In one terminal (if Ollama is not already running)
ollama serve

# Pull default model once
ollama pull smollm2

# Run app
python3 main.py
```

Then open:

- `http://127.0.0.1:7860`

## Configuration (Environment Variables)

| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama base URL |
| `BASE_URL` | fallback alias | Alternative base URL variable |
| `OLLAMA_MODEL` | `smollm2` | Model name used in chat calls |
| `MODEL` | fallback alias | Alternative model variable |
| `MAX_TOKENS` | `256` | Max tokens (`num_predict`) |
| `TEMPERATURE` | `0.7` | Sampling temperature |
| `LLM_HEALTHCHECK_TIMEOUT` | `15` | Timeout (seconds) for model list check |
| `LLM_HEALTHCHECK_AT_STARTUP` | `1` | `1` enables startup health check |
| `KOKORO_VOICE` | `af_heart` | Kokoro voice id |
| `KOKORO_SPEED` | `1.0` | TTS speed |
| `KOKORO_LANG` | `en-us` | TTS language |
| `PORT` | `7860` | Local web server port |

Example:

```bash
export OLLAMA_BASE_URL=http://127.0.0.1:11434
export OLLAMA_MODEL=smollm2
export MAX_TOKENS=192
export TEMPERATURE=0.7
export LLM_HEALTHCHECK_AT_STARTUP=1
export LLM_HEALTHCHECK_TIMEOUT=15
export KOKORO_VOICE=af_heart
export KOKORO_SPEED=1.0
export KOKORO_LANG=en-us
export PORT=7860
```

## LLM Health Check

When startup health check is enabled, the app validates:

- Ollama is reachable
- Target model is installed (`/api/tags`)
- Probe call to `/api/chat` returns usable text

Console output format:

- `[LLM Health Check] PASS: ...`
- `[LLM Health Check] FAIL: ...`

On failure, the app prints a recovery hint:

- `ollama serve && ollama pull <MODEL>`

## API Interaction Details

`ask_llm(prompt)` sends:

- Endpoint: `POST {OLLAMA_BASE_URL}/api/chat`
- Payload fields:
  - `model`
  - `messages` (single user message)
  - `stream: false`
  - `options.num_predict`
  - `options.temperature`

Error handling:

- HTTP errors return detailed status/body text
- URL/connectivity failures return explicit Ollama reachability errors
- Empty model responses return a fallback message

## Project Structure

```text
.
├── main.py            # App entry point and voice pipeline
├── README.md          # Project documentation
├── requirements.txt   # Python dependencies
├── requirement.txt    # Duplicate dependency file
└── pyproject.toml     # Basic project metadata
```

## Benefits

- Privacy-first: speech and generation run locally on your machine
- Low latency: no cloud round trips for core interaction
- Easy to customize: model, decoding params, voice, and port are configurable
- Lightweight architecture: single Python entry point with clear flow
- Fast local prototyping for voice AI features

## Troubleshooting

### Ollama unreachable

Symptoms:

- Health check fails with unreachable URL
- Replies contain `Could not reach Ollama...`

Fix:

```bash
ollama serve
```

### Model not installed

Symptoms:

- Health check indicates model missing

Fix:

```bash
ollama pull smollm2
```

Or set a different model:

```bash
export OLLAMA_MODEL=<your_model>
ollama pull <your_model>
```

### No/empty transcription

Symptoms:

- Assistant says it did not catch speech

Fixes:

- Check microphone permissions in browser
- Speak clearly and pause briefly after speaking
- Reduce background noise

## Notes

- `requirements.txt` and `requirement.txt` currently contain the same dependencies.
- `pyproject.toml` metadata exists but dependency installation in this project is driven by `requirements.txt`.
