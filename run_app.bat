@echo off
echo Installing dependencies...
pip install -r requirements.txt

echo Attempting to install PyAudio...
pip install pyaudio
if %errorlevel% neq 0 (
    echo PyAudio installation failed. Trying pipwin...
    pip install pipwin
    pipwin install pyaudio
)

echo Starting CrowdGuardAI...
streamlit run app.py
pause
