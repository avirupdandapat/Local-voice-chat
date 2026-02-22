from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from fastrtc import KokoroTTSOptions, ReplyOnPause, Stream, get_stt_model, get_tts_model

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", os.getenv("BASE_URL", "http://localhost:11434"))
CHAT_URL = f"{OLLAMA_BASE_URL.rstrip('/')}/api/chat"
TAGS_URL = f"{OLLAMA_BASE_URL.rstrip('/')}/api/tags"
MODEL = os.getenv("OLLAMA_MODEL", os.getenv("MODEL", "smollm2"))
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "256"))
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.7"))
HEALTHCHECK_TIMEOUT = int(os.getenv("LLM_HEALTHCHECK_TIMEOUT", "15"))
HEALTHCHECK_AT_STARTUP = os.getenv("LLM_HEALTHCHECK_AT_STARTUP", "1") == "1"

stt = get_stt_model(model="moonshine/base")
tts = get_tts_model(model="kokoro")
tts_options = KokoroTTSOptions(
    voice=os.getenv("KOKORO_VOICE", "af_heart"),
    speed=float(os.getenv("KOKORO_SPEED", "1.0")),
    lang=os.getenv("KOKORO_LANG", "en-us"),
)


def ask_llm(prompt: str) -> str:
    body = json.dumps(
        {
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {
                "num_predict": MAX_TOKENS,
                "temperature": TEMPERATURE,
            },
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        CHAT_URL,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        return f"Ollama request failed ({exc.code}): {details}"
    except urllib.error.URLError as exc:
        return f"Could not reach Ollama at {CHAT_URL}: {exc}"

    message = payload.get("message", {})
    text = message.get("content", "")
    return text.strip() or "Ollama returned an empty response."


def _list_ollama_models() -> list[str]:
    request = urllib.request.Request(TAGS_URL, method="GET")
    with urllib.request.urlopen(request, timeout=HEALTHCHECK_TIMEOUT) as response:
        payload = json.loads(response.read().decode("utf-8"))
    models = payload.get("models", [])
    return [m.get("name", "") for m in models if m.get("name")]


def _model_available(installed_models: list[str], model: str) -> bool:
    return any(name == model or name.startswith(f"{model}:") for name in installed_models)


def check_llm_health() -> tuple[bool, str]:
    try:
        installed_models = _list_ollama_models()
    except urllib.error.URLError as exc:
        return False, f"Ollama is unreachable at {OLLAMA_BASE_URL}: {exc}"
    except Exception as exc:
        return False, f"Failed to query Ollama models: {exc}"

    if not _model_available(installed_models, MODEL):
        if installed_models:
            return False, f"Model '{MODEL}' is not installed. Available models: {', '.join(installed_models)}"
        return False, f"Model '{MODEL}' is not installed and Ollama returned an empty model list."

    probe_answer = ask_llm("Reply with exactly: OK")
    lower_probe = probe_answer.lower()
    error_markers = (
        "could not reach ollama",
        "ollama request failed",
        "empty response",
    )
    if any(marker in lower_probe for marker in error_markers):
        return False, f"LLM probe failed: {probe_answer}"

    return True, f"LLM health check passed for model '{MODEL}'. Probe response: {probe_answer[:80]}"


def voice_chat_handler(audio):
    user_text = stt.stt(audio).strip()
    if not user_text:
        for chunk in tts.stream_tts_sync("I did not catch that. Please try again.", options=tts_options):
            yield chunk
        return

    assistant_text = ask_llm(user_text)
    for chunk in tts.stream_tts_sync(assistant_text, options=tts_options):
        yield chunk


stream = Stream(
    handler=ReplyOnPause(voice_chat_handler),
    modality="audio",
    mode="send-receive",
)

if __name__ == "__main__":
    if HEALTHCHECK_AT_STARTUP:
        ok, message = check_llm_health()
        status = "PASS" if ok else "FAIL"
        print(f"[LLM Health Check] {status}: {message}", flush=True)
        if not ok:
            print(f"[LLM Health Check] Try: ollama serve && ollama pull {MODEL}", flush=True)

    stream.ui.launch(server_name="127.0.0.1", server_port=int(os.getenv("PORT", "7860")))
