"""Automated tests. Run from the project root:  python -m unittest discover tests -v"""

import os
import queue
import tempfile
import threading
import unittest
import wave
from unittest.mock import patch

import speech_recognition as sr

from core import engines
from core.file_transcriber import TranscriptionError, transcribe_file
from core.recognizer import SpeechRecognizer
from utils.file_handler import default_filename, save_text


def make_wav(path, samples=b"\x00\x00" * 16000):
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(samples)


class FileHandlerTests(unittest.TestCase):
    def test_save_text_keeps_unicode(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "t.txt")
            save_text(path, "hello नमस्ते")
            with open(path, encoding="utf-8") as file:
                self.assertEqual(file.read(), "hello नमस्ते")

    def test_default_filename_format(self):
        name = default_filename()
        self.assertTrue(name.startswith("transcript_") and name.endswith(".txt"))


class EngineTests(unittest.TestCase):
    def test_google_unknown_value(self):
        with patch.object(sr.Recognizer, "recognize_google", side_effect=sr.UnknownValueError()):
            with self.assertRaises(engines.NotUnderstood):
                engines.transcribe("audio", engines.GOOGLE)

    def test_google_no_internet(self):
        with patch.object(sr.Recognizer, "recognize_google", side_effect=sr.RequestError("x")):
            with self.assertRaises(engines.EngineError):
                engines.transcribe("audio", engines.GOOGLE)

    def test_vosk_missing_model_or_package(self):
        with self.assertRaises(engines.EngineError):
            engines.transcribe(None, engines.VOSK, "en-IN")

    def test_vosk_model_path_by_language(self):
        self.assertIn("hi", engines.vosk_model_path("hi-IN"))
        self.assertIn("en-us", engines.vosk_model_path("en-GB"))


class FileTranscriberTests(unittest.TestCase):
    def test_missing_file(self):
        with self.assertRaises(TranscriptionError):
            transcribe_file("does_not_exist.wav")

    def test_unsupported_format(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "fake.wav")
            with open(path, "wb") as file:
                file.write(b"this is not audio")
            with self.assertRaises(TranscriptionError):
                transcribe_file(path)

    def test_successful_transcription(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "a.wav")
            make_wav(path)
            with patch("core.file_transcriber.engines.transcribe", return_value="hello"):
                self.assertEqual(transcribe_file(path), "hello")

    def test_no_speech_found(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "a.wav")
            make_wav(path)
            with patch("core.file_transcriber.engines.transcribe", side_effect=engines.NotUnderstood()):
                with self.assertRaises(TranscriptionError):
                    transcribe_file(path)

    def test_engine_error_becomes_transcription_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "a.wav")
            make_wav(path)
            with patch("core.file_transcriber.engines.transcribe", side_effect=engines.EngineError("offline")):
                with self.assertRaises(TranscriptionError):
                    transcribe_file(path)


class FakeMicrophone:
    def __init__(self, device_index=None):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class RecognizerTests(unittest.TestCase):
    def make(self):
        events = queue.Queue()
        recognizer = SpeechRecognizer(
            on_text=lambda t: events.put(("text", t)),
            on_status=lambda s: events.put(("status", s)),
            on_error=lambda e: events.put(("error", e)),
            on_stopped=lambda: events.put(("stopped", None)),
        )
        return recognizer, events

    @staticmethod
    def drain(events):
        items = []
        while not events.empty():
            items.append(events.get())
        return items

    def test_no_microphone_reports_error_and_stops(self):
        recognizer, events = self.make()
        with patch("core.recognizer.sr.Microphone", side_effect=OSError("no mic")):
            recognizer.start()
            recognizer._thread.join(timeout=5)
        items = self.drain(events)
        self.assertTrue(any(k == "error" and "microphone" in v.lower() for k, v in items))
        self.assertIn(("stopped", None), items)
        self.assertFalse(recognizer.is_running)

    def run_with_fake_audio(self, transcribe_effect):
        recognizer, events = self.make()

        def fake_listen_in_background(self_, source, callback, phrase_time_limit=None):
            threading.Thread(target=callback, args=(self_, "FAKE-AUDIO"), daemon=True).start()
            return lambda wait_for_stop=True: None

        with patch("core.recognizer.sr.Microphone", FakeMicrophone), \
             patch.object(sr.Recognizer, "adjust_for_ambient_noise", lambda *a, **k: None), \
             patch.object(sr.Recognizer, "listen_in_background", fake_listen_in_background), \
             patch("core.recognizer.engines.transcribe", side_effect=transcribe_effect):
            recognizer.start()
            import time
            time.sleep(1.0)
            recognizer.stop()
            recognizer._thread.join(timeout=5)
        return self.drain(events)

    def test_full_pipeline_delivers_text(self):
        items = self.run_with_fake_audio(lambda *a, **k: "hello world")
        self.assertIn(("text", "hello world"), items)
        self.assertIn(("stopped", None), items)

    def test_unclear_speech_reports_status_not_error(self):
        items = self.run_with_fake_audio(engines.NotUnderstood())
        self.assertTrue(any(k == "status" and "could not understand" in v for k, v in items))
        self.assertFalse(any(k == "error" for k, v in items))

    def test_engine_failure_reports_error(self):
        items = self.run_with_fake_audio(engines.EngineError("no internet"))
        self.assertIn(("error", "no internet"), items)


if __name__ == "__main__":
    unittest.main()
