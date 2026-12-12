"""Run this first if the app does not hear you:  python diagnose.py
It checks every step and tells you what is wrong."""

import socket
import sys

print("Python:", sys.version.split()[0])

try:
    import speech_recognition as sr
    print("SpeechRecognition:", sr.__version__)
except ImportError:
    sys.exit("FAIL: SpeechRecognition missing. Run: pip install SpeechRecognition")

try:
    import pyaudio  # noqa: F401
    print("PyAudio: installed")
except ImportError:
    sys.exit("FAIL: PyAudio missing. Run: pip install pyaudio")

from core import diagnostics

try:
    devices = [(d["index"], f'{d["name"]} ({d["kind"]})') for d in diagnostics.list_input_devices()]
except diagnostics.MicrophoneError as exc:
    sys.exit(f"FAIL: {exc}")
print(f"\nInput devices found: {len(devices)}")
for index, name in devices:
    print(f"  [{index}] {name}")
if not devices:
    sys.exit("FAIL: no input devices. Plug in a microphone and enable it in Windows sound settings.")

choice = input("\nDevice number to test (Enter = default): ").strip()
index = int(choice) if choice.isdigit() else None
print("Recording 3 seconds... speak normally now")
try:
    level, message = diagnostics.test_microphone(index)
except diagnostics.MicrophoneError as exc:
    sys.exit(f"FAIL: {exc}")
print(message)

try:
    socket.create_connection(("www.google.com", 443), timeout=5).close()
    print("Internet: OK (Google engine can be used)")
except OSError:
    print("Internet: NOT reachable. Use the offline Vosk engine.")

try:
    import vosk  # noqa: F401
    print("Vosk: installed (offline engine available after download_vosk_model.py)")
except ImportError:
    print("Vosk: not installed (optional, pip install vosk)")
