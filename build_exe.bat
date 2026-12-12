@echo off
REM Builds a single-file Windows app. Run from the project folder with the venv active.
pip install pyinstaller
pyinstaller --onefile --windowed --name SpeechRecognitionApp main.py
echo.
echo Done. Your app is in the dist folder: dist\SpeechRecognitionApp.exe
pause
