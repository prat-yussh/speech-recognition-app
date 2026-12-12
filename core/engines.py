"""Recognition engines: Google (online) and Vosk (offline).

Both engines are hidden behind one function, transcribe(), so the rest of the
app does not care which one is used.
"""

import json
import os

import speech_recognition as sr

GOOGLE = "google"
VOSK = "vosk"
VOSK_LARGE = "vosk-large"

MODELS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
VOSK_MODELS = {
    "en": "vosk-model-small-en-us-0.15",
    "hi": "vosk-model-small-hi-0.22",
}


# Large models are far more accurate but big (en-IN 1 GB, en-US lgraph 128 MB, hi 1.5 GB).
VOSK_LARGE_MODELS = {
    "en-in": "vosk-model-en-in-0.5",
    "en-us": "vosk-model-en-us-0.22-lgraph",
    "hi": "vosk-model-hi-0.22",
}


def large_model_name(language):
    """en-IN -> Indian English, hi-IN -> Hindi, any other English -> US lgraph."""
    code = language.lower()
    if code.startswith("hi"):
        return VOSK_LARGE_MODELS["hi"]
    if code == "en-in":
        return VOSK_LARGE_MODELS["en-in"]
    return VOSK_LARGE_MODELS["en-us"]


class NotUnderstood(Exception):
    """Audio was captured but no words were recognized."""


class EngineError(Exception):
    """Engine problem. The message is safe to show to the user."""


_vosk_cache = {}


def vosk_model_path(language, large=False):
    if large:
        return os.path.join(MODELS_DIR, large_model_name(language))
    return os.path.join(MODELS_DIR, VOSK_MODELS.get(language.split("-")[0], VOSK_MODELS["en"]))


def _load_vosk_model(language, large=False):
    try:
        from vosk import Model, SetLogLevel
    except ImportError:
        raise EngineError("Vosk is not installed. Run: pip install vosk")
    path = vosk_model_path(language, large)
    if not os.path.isdir(path):
        command = "python download_vosk_model.py large" if large else "python download_vosk_model.py"
        raise EngineError(f"Vosk model not found. Run:  {command}")
    if path not in _vosk_cache:
        SetLogLevel(-1)
        _vosk_cache[path] = Model(path)
    return _vosk_cache[path]


def _transcribe_vosk(audio, language, large=False):
    model = _load_vosk_model(language, large)  # raises a friendly EngineError if Vosk or the model is missing
    from vosk import KaldiRecognizer

    recognizer = KaldiRecognizer(model, 16000)
    recognizer.AcceptWaveform(audio.get_raw_data(convert_rate=16000, convert_width=2))
    text = json.loads(recognizer.FinalResult()).get("text", "").strip()
    if not text:
        raise NotUnderstood()
    return text


def _transcribe_google(audio, language):
    try:
        return sr.Recognizer().recognize_google(audio, language=language)
    except sr.UnknownValueError:
        raise NotUnderstood()
    except sr.RequestError:
        raise EngineError(
            "Could not reach Google's speech service. Check your internet "
            "connection, or switch to the offline Vosk engine."
        )


def transcribe(audio, engine=GOOGLE, language="en-IN"):
    if engine in (VOSK, VOSK_LARGE):
        return _transcribe_vosk(audio, language, large=(engine == VOSK_LARGE))
    return _transcribe_google(audio, language)
