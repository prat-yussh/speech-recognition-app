"""Manual check of microphone + recognition, without the GUI.
Run:  python tests/manual_mic_test.py
Speak one sentence after 'Listening...'. Useful for debugging setup problems."""

import speech_recognition as sr

recognizer = sr.Recognizer()
print("Microphones found:", sr.Microphone.list_microphone_names())

with sr.Microphone() as source:
    print("Calibrating for background noise...")
    recognizer.adjust_for_ambient_noise(source, duration=1)
    print("Listening... speak now")
    audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)

print("Recognizing...")
try:
    print("You said:", recognizer.recognize_google(audio, language="en-IN"))
except sr.UnknownValueError:
    print("Could not understand the audio.")
except sr.RequestError as error:
    print("Service problem (check internet):", error)
