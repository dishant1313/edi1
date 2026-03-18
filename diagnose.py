import sys
import os
import time

def log(msg):
    with open("diagnosis.txt", "a") as f:
        f.write(msg + "\n")

log("Diagnosis started at " + time.strftime("%Y-%m-%d %H:%M:%S"))
log(f"Python version: {sys.version}")

modules = [
    "streamlit", "cv2", "numpy", "pandas", "tempfile", "time", "matplotlib",
    "seaborn", "ultralytics", "streamlit.components.v1", "base64", "pyttsx3",
    "platform", "threading"
]

for mod in modules:
    try:
        __import__(mod)
        log(f"[OK] {mod}")
    except ImportError as e:
        log(f"[FAIL] {mod} - {e}")
    except Exception as e:
        log(f"[ERROR] {mod} - {e}")

# Check local files
files = ["yolov8n.pt", "Beep2.m4a", "utils.py", "audio_sentinel.py", "geometry_utils.py", 
         "crowd_simulator.py", "reporting.py", "behavior.py", "system_logger.py", "notifier.py"]

for f in files:
    if os.path.exists(f):
        log(f"[FOUND] {f}")
    else:
        log(f"[MISSING] {f}")

log("Diagnosis complete.")
