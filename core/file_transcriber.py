"""Recognition layer: converts an audio file to text.

WAV, AIFF and FLAC are read directly. Anything else (MP3, M4A, OGG, odd WAV
types such as 24-bit) is converted to a plain WAV first with a bundled ffmpeg
(package imageio-ffmpeg), so no separate ffmpeg install is needed.
"""

import os
import subprocess
import sys
import tempfile

import speech_recognition as sr

from core import engines

CHUNK_SECONDS = 20  # short pieces work best with the recognizers
DIRECT_FORMATS = (".wav", ".aiff", ".aif", ".flac")


class TranscriptionError(Exception):
    """Raised with a message that is safe to show to the user."""


def _convert_to_wav(path):
    try:
        import imageio_ffmpeg
    except ImportError:
        raise TranscriptionError(
            "This audio type needs a converter. Run:  pip install imageio-ffmpeg"
        )
    handle, wav_path = tempfile.mkstemp(suffix=".wav")
    os.close(handle)
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        subprocess.run(
            [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", path, "-ac", "1", "-ar", "16000", wav_path],
            capture_output=True, check=True, creationflags=flags,
        )
    except (subprocess.CalledProcessError, OSError):
        os.remove(wav_path)
        raise TranscriptionError("This file could not be read as audio. Try another file.")
    return wav_path


def _transcribe_wav(path, language, engine):
    recognizer = sr.Recognizer()
    parts = []
    with sr.AudioFile(path) as source:
        while True:
            audio = recognizer.record(source, duration=CHUNK_SECONDS)
            if len(audio.frame_data) == 0:
                break
            try:
                parts.append(engines.transcribe(audio, engine, language))
            except engines.NotUnderstood:
                continue
    return parts


def transcribe_file(path, language="en-IN", engine=engines.GOOGLE):
    if not os.path.isfile(path):
        raise TranscriptionError("The selected file could not be found.")

    try:
        if path.lower().endswith(DIRECT_FORMATS):
            try:
                parts = _transcribe_wav(path, language, engine)
            except ValueError:  # unusual encoding: convert and retry
                parts = None
        else:
            parts = None

        if parts is None:
            wav_path = _convert_to_wav(path)
            try:
                parts = _transcribe_wav(wav_path, language, engine)
            except ValueError:
                raise TranscriptionError("This file could not be read as audio.")
            finally:
                os.remove(wav_path)
    except engines.EngineError as exc:
        raise TranscriptionError(str(exc))

    if not parts:
        raise TranscriptionError("No speech could be recognized in this file.")
    return " ".join(parts)
