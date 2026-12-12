"""Recognition layer: listens to the microphone and converts speech to text.

Knows nothing about the GUI; it reports back through callbacks.
Uses listen_in_background so the microphone keeps recording while the
previous phrase is being recognized (no clipped words).
"""

import queue
import threading

import speech_recognition as sr

from core import engines


class SpeechRecognizer:
    def __init__(self, on_text, on_status, on_error, on_stopped,
                 language="en-IN", engine=engines.GOOGLE, device_index=None):
        self.on_text = on_text
        self.on_status = on_status
        self.on_error = on_error
        self.on_stopped = on_stopped
        self.language = language
        self.engine = engine
        self.device_index = device_index
        self._stop_event = threading.Event()
        self._thread = None

    @property
    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        if self.is_running:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()

    def _run(self):
        stop_listening = None
        try:
            try:
                microphone = sr.Microphone(device_index=self.device_index)
                recognizer = sr.Recognizer()
                recognizer.dynamic_energy_threshold = True
                recognizer.pause_threshold = 0.8

                self.on_status("Calibrating for background noise (stay quiet for 1 second)...")
                with microphone as source:
                    recognizer.adjust_for_ambient_noise(source, duration=1)
            except (OSError, AttributeError) as exc:
                self.on_error(
                    f"Could not open the microphone ({exc}). Check that PyAudio is "
                    "installed, a microphone is selected, and Windows allows microphone "
                    "access (Settings > Privacy & security > Microphone)."
                )
                return

            audio_queue = queue.Queue()
            stop_listening = recognizer.listen_in_background(
                microphone, lambda _r, audio: audio_queue.put(audio), phrase_time_limit=10
            )
            self.on_status("Listening... speak now")

            while not self._stop_event.is_set():
                try:
                    audio = audio_queue.get(timeout=0.3)
                except queue.Empty:
                    continue

                self.on_status("Heard speech, recognizing...")
                try:
                    text = engines.transcribe(audio, self.engine, self.language)
                except engines.NotUnderstood:
                    self.on_status("Heard something but could not understand it. Speak clearly and try again.")
                    continue
                except engines.EngineError as exc:
                    self.on_error(str(exc))
                    return
                self.on_text(text)
                self.on_status("Listening... speak now")
        except Exception as exc:
            self.on_error(f"Unexpected error: {exc}")
        finally:
            if stop_listening:
                stop_listening(wait_for_stop=False)
            self.on_stopped()
