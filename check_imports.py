try:
    import streamlit
    print("Streamlit: OK")
except ImportError as e:
    print(f"Streamlit: FAIL - {e}")

try:
    import pyaudio
    print("PyAudio: OK")
except ImportError as e:
    print(f"PyAudio: FAIL - {e}")

try:
    import cv2
    print("OpenCV: OK")
except ImportError as e:
    print(f"OpenCV: FAIL - {e}")
