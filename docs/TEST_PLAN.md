# Manual test plan

Run `python main.py`, test each case, and tick the result. Screenshot each for the report.

| # | Test | Steps | Expected | Pass |
|---|---|---|---|---|
| 1 | Basic recognition | Start, say "Hello, my name is ..." | Sentence appears | [ ] |
| 2 | Stop | Click Stop while listening | Status shows stopped, Start re-enabled | [ ] |
| 3 | Clear | Click Clear | Text box empties | [ ] |
| 4 | Save | Click Save as TXT, choose a place | File saved, status shows path | [ ] |
| 5 | Save empty | Clear, then Save | "Nothing to save" message | [ ] |
| 6 | Hindi | Choose Hindi, speak Hindi | Hindi text, saved correctly | [ ] |
| 7 | Audio file | Open a WAV file with speech | Transcript appears | [ ] |
| 8 | Bad file | Open a renamed non-audio file | Clear error message, no crash | [ ] |
| 9 | No internet | Disconnect Wi-Fi, Start, speak | Internet error message, no crash | [ ] |
| 10 | No microphone | Disable the mic in Device Manager, Start | No microphone message, no crash | [ ] |
| 11 | Silence | Start and stay quiet | Keeps listening, no error | [ ] |
| 12 | Close while listening | Close the window | App exits cleanly | [ ] |
| 13 | Test mic | Click Test mic, speak | Level above 5% and a working message | [ ] |
| 14 | Mic selection | Pick another device, Test mic | Result reflects that device | [ ] |
| 15 | Offline engine | Install Vosk and model, disconnect internet, choose Vosk, speak | Text appears without internet | [ ] |

## Accuracy experiment (for the report)
Pick 5 sentences. For each condition, say them and count correctly recognized words.
Accuracy = correct words / total words x 100.

| Speaker | Environment | Accuracy |
|---|---|---|
| Member 1 | Quiet room | |
| Member 2 | Quiet room | |
| Member 1 | Noisy room | |
| Member 2 | Noisy room | |
