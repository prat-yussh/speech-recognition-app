# Likely viva questions and short answers

1. What does your project do? Converts speech from a microphone or audio file into text in a desktop app.
2. How does speech recognition work? Audio, then features, acoustic model, language model, decoder, text.
3. Which library did you use and why? SpeechRecognition: one simple interface to several engines.
4. Does the library recognize speech itself? No. It records audio and sends it to an engine (Google Web Speech API); it returns text.
5. Why PyAudio? SpeechRecognition needs it to read the microphone.
6. Why Tkinter? Built into Python, no install, simple to explain.
7. Why a background thread? Recognition takes seconds; on the main thread the window would freeze.
8. Why a queue between thread and GUI? Tkinter is not thread-safe, so only the main thread may update widgets.
9. What is `adjust_for_ambient_noise`? It measures background noise to set the energy threshold for detecting speech.
10. What does `phrase_time_limit` do? Cuts a phrase after 10 seconds so one long phrase does not block the loop.
11. What errors do you handle? No mic (OSError), speech not understood (UnknownValueError), no internet (RequestError), bad or missing files.
12. Why separate GUI, core and utils? Separation of concerns: the engine can change without touching the GUI.
13. Why UTF-8 when saving? So Hindi and other scripts are not corrupted.
14. Why chunk audio files? The free API suits short audio; chunks of 20 s are safer.
15. Limitations? Needs internet, depends on noise and accent, free service may be rate limited.
16. How could it work offline? Replace the recognition call with Vosk and a downloaded model; only `core/` changes.
17. Why not Whisper? Heavy downloads and slow without a GPU; not needed for this scope.
18. How did you test it? Eight automated unit tests, plus a manual test plan and accuracy experiment.
19. What is a virtual environment? A private copy of Python packages for one project.
20. Future scope? Vosk offline, MP3 support, timestamps, speaker labels, web or mobile version.
