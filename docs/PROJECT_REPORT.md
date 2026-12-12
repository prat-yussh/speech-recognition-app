# Speech Recognition Using Python: Project Report

Course: Smart Engineering Project (G2M), CUTM 1023
Faculty: Dr. Sudhansu Kumar Samal
University: Centurion University of Technology and Management
Category: Software-Based Project (Projects in Track)
Team: <add names and registration numbers>

## 1. Abstract
This project is a desktop application in Python that converts spoken words into written text. Users speak into a microphone or load an audio file, and the recognized text appears in a graphical window where it can be cleared or saved as a TXT file. The application uses the SpeechRecognition library with Google's Web Speech API and a Tkinter interface, with background threading and clear error handling.

## 2. Problem statement
Typing is slow and unavailable to some users. Speech-to-text helps note-taking, accessibility and hands-free work. The aim is to build a reliable, easy-to-use application, not just a script.

## 3. Objectives
1. Capture speech from the microphone and convert it to text.
2. Provide Start, Stop, Clear and Save controls in a clean GUI.
3. Transcribe audio files (WAV, AIFF, FLAC).
4. Support several languages (English variants and Hindi).
5. Handle errors (no microphone, no internet, unclear speech) without crashing.

## 4. How speech recognition works
1. Capture: the microphone samples sound (16,000 samples per second).
2. Feature extraction: audio is cut into ~25 ms slices and converted to frequency features (spectrogram / MFCC).
3. Acoustic model: a neural network maps features to sounds.
4. Language model: scores which word sequences are likely, resolving ambiguity ("their" vs "there").
5. Decoder: combines both scores into the most probable sentence.

## 5. Technology stack
| Component | Choice | Reason |
|---|---|---|
| Language | Python 3.12 | Team knows it, rich libraries |
| Recognition | SpeechRecognition + Google Web Speech API | Free, accurate, many languages |
| Microphone | PyAudio | Required by SpeechRecognition |
| GUI | Tkinter | Built in, simple to explain |
| Packaging | PyInstaller | Optional .exe for demo |

## 6. System architecture
```
GUI layer (gui/app_window.py)
   | calls, and receives events through a thread-safe queue
Recognition layer (core/recognizer.py, core/file_transcriber.py)
   | uses
Utility layer (utils/file_handler.py)
```
Design decisions:
- The GUI never calls the speech library directly, so the engine can be swapped (for example, to Vosk) by changing only `core/`.
- Listening runs in a background thread so the window does not freeze.
- Tkinter is not thread-safe, so worker threads send results to the GUI through a queue that the main thread polls every 100 ms.
- Callbacks (`on_text`, `on_status`, `on_error`, `on_stopped`) keep the recognizer independent of the interface.

## 7. Modules
- `main.py`: starts the app.
- `gui/app_window.py`: window, buttons, status, queue processing.
- `core/recognizer.py`: microphone loop (listen_in_background), noise calibration, error handling.
- `core/engines.py`: one `transcribe()` function hiding the Google (online) and Vosk (offline) engines.
- `core/diagnostics.py`: lists microphones and measures the input level.
- `core/file_transcriber.py`: reads audio in 20-second chunks and joins the results.
- `utils/file_handler.py`: default file name and UTF-8 saving.

## 8. Implementation phases
| Phase | Work | Status |
|---|---|---|
| 0 | Environment, libraries, Git | Done |
| 1-2 | Microphone recognition and error handling | Done |
| 3 | Reusable recognizer class | Done |
| 4-5 | GUI and threaded connection | Done |
| 6 | Clear and Save TXT | Done |
| 7 | Audio file upload, language selection | Done |
| 8 | Tests, documentation, .exe script | Done |
| 9 | Offline mode with Vosk, microphone selection and diagnostics | Done |

## 9. Testing
Fifteen automated tests (`python -m unittest discover tests -v`) cover saving with Unicode, missing and invalid files, successful transcription, no speech found, no internet and no microphone. Microphone and GUI behavior are covered by the manual test plan in `docs/TEST_PLAN.md`. <Add your accuracy results here.>

## 10. Challenges and solutions
| Challenge | Solution |
|---|---|
| Window froze while listening | Background thread plus queue |
| Background noise | `adjust_for_ambient_noise()` before listening |
| Network or service failure | Catch `RequestError`, show a clear message |
| Missing microphone | Catch `OSError`, show a clear message |
| App seemed deaf with no feedback | Activity log, mic selection, Test mic button, diagnose.py |
| Long audio files | Process in 20-second chunks |
| Hindi text corrupted on save | Save files as UTF-8 |

## 11. Limitations
- Needs internet (Google's free service) and may be rate limited.
- Accuracy depends on microphone, noise and accent.
- MP3 is not read directly.

## 12. Future scope
MP3 support through ffmpeg, timestamps, speaker labels, more languages, mobile or web version.

## 13. Conclusion
The project meets its objectives: a working, documented desktop application with a layered design, threaded recognition and tested error handling.

## 14. References
- SpeechRecognition library documentation (pypi.org/project/SpeechRecognition)
- Python Tkinter documentation (docs.python.org/3/library/tkinter.html)
- PyAudio documentation
- Vosk documentation (alphacephei.com/vosk)
