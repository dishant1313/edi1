import streamlit as st
import cv2
import numpy as np
import pandas as pd
import tempfile
import time
import matplotlib.pyplot as plt
import seaborn as sns
from ultralytics import YOLO
import streamlit.components.v1 as components
import os
import base64
import pyttsx3
import platform
import threading

# Custom Modules
from utils import detect_people, get_zone_id, draw_zone_grid
from audio_sentinel import AudioSentinel
from geometry_utils import get_default_matrix, map_points
from crowd_simulator import CrowdSimulator

# -------------------- CONFIG --------------------
GRID_ROWS, GRID_COLS = 3, 3
PANIC_THRESHOLD = 0.6  # Audio panic level threshold (0-1)

# -------------------- INITIALIZATION --------------------
@st.cache_resource
def load_model():
    return YOLO("yolov8n.pt")

model = load_model()

@st.cache_resource
def start_audio_sentinel():
    sentinel = AudioSentinel()
    sentinel.start()
    return sentinel

# Start Audio Sentinel in background
audio_sentinel = start_audio_sentinel()

@st.cache_resource
def load_simulator():
    return CrowdSimulator()

crowd_sim = load_simulator()

# -------------------- UTILS --------------------
def speak(text):
    if platform.system() == "Windows":
        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', 160)
            engine.say(text)
            engine.runAndWait()
        except Exception as e:
            # print(f"Speech error: {e}")
            pass

# -------------------- UI SETUP --------------------
st.set_page_config(page_title="CrowdGuardAI Pro", layout="wide")
st.title("🛡️ CrowdGuardAI Pro - Advanced Monitoring")

# Init session state
for key, val in {
    "source_mode": None, "last_beep": 0, "LOG": [],
    "peak_count": 0, "start_time": time.time(), "zone_beep_timers": {},
    "last_sim_time": 0, "sim_alert": False
}.items():
    if key not in st.session_state:
        st.session_state[key] = val

# Sidebar
st.sidebar.header("⚙️ Settings")
alert_threshold = st.sidebar.slider("Crowd Alert Threshold", 1, 50, 5)
conf_thresh = st.sidebar.slider("Detection Confidence", 0.1, 1.0, 0.5)
enable_audio = st.sidebar.checkbox("Enable Audio Panic Detection", value=True)
enable_sim = st.sidebar.checkbox("Enable Future-Cast Simulation", value=True)

if st.sidebar.button("▶️ Start Webcam"):
    st.session_state.source_mode = "webcam"
if st.sidebar.button("⏹️ Stop"):
    st.session_state.source_mode = None

FRAME_WINDOW = st.empty()
METRIC_CONTAINER = st.empty()

# -------------------- PROCESSING --------------------
def process_video(cap):
    st.success("✅ System Active")
    
    # Perspective Matrix (for simulation)
    # In a real app, we would calibrate this. Here we use a default.
    frame_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    # Fallback if 0
    if frame_w == 0: frame_w, frame_h = 640, 480
    
    perspective_matrix = get_default_matrix(frame_w, frame_h)

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            st.warning("Video ended or failed.")
            break

        frame = cv2.flip(frame, 1)
        
        # 1. Audio Panic Check
        panic_level = audio_sentinel.get_panic_level() if enable_audio else 0.0
        is_panic = panic_level > PANIC_THRESHOLD
        
        # 2. Visual Detection
        detections = detect_people(model, frame, conf=conf_thresh)
        
        # 3. Zone Analysis
        zone_counts = [0] * (GRID_ROWS * GRID_COLS)
        draw_zone_grid(frame, GRID_ROWS, GRID_COLS)
        
        current_points = [] # For simulation
        
        for det in detections:
            x1, y1, x2, y2, conf = det
            xc, yc = (x1 + x2) // 2, (y1 + y2) // 2
            
            # Collect points for simulation
            # We use the bottom center of the bounding box for better ground plane mapping
            current_points.append((xc, y2)) 
            
            zone_id = get_zone_id(xc, yc, frame_w, frame_h, GRID_ROWS, GRID_COLS)
            zone_counts[zone_id] += 1
            
            color = (0, 255, 0)
            if is_panic:
                color = (0, 0, 255) # Red boxes during panic
            
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.circle(frame, (xc, yc), 3, (0, 0, 255), -1)

        total_count = sum(zone_counts)
        
        # 4. Future-Cast Simulation (Every 2 seconds)
        if enable_sim and time.time() - st.session_state.last_sim_time > 2.0:
            st.session_state.last_sim_time = time.time()
            # Map points to meters
            mapped_points = map_points(current_points, perspective_matrix)
            # Run prediction
            danger, density = crowd_sim.predict_crowd_crush(mapped_points)
            st.session_state.sim_alert = danger
            
        # 5. Overlays & Alerts
        
        # Audio Alert Overlay
        if is_panic:
            cv2.rectangle(frame, (0, 0), (frame_w, frame_h), (0, 0, 255), 10)
            cv2.putText(frame, f"AUDIO PANIC DETECTED! Level: {panic_level:.2f}", (50, 50), 
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)
            
        # Simulation Alert Overlay
        if st.session_state.sim_alert:
            cv2.putText(frame, "PREDICTION: CROWD CRUSH RISK!", (50, 100), 
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 165, 255), 3)

        # Zone Alerts
        for i, count in enumerate(zone_counts):
            if count >= alert_threshold:
                cv2.putText(frame, f"Zone {i} HIGH", (10, 150 + i * 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

        # Render Frame
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        FRAME_WINDOW.image(frame, channels="RGB")
        
        # Metrics
        with METRIC_CONTAINER.container():
            c1, c2, c3 = st.columns(3)
            c1.metric("People Count", total_count)
            c2.metric("Panic Level", f"{panic_level:.2f}", delta_color="inverse")
            c3.metric("Future Risk", "HIGH" if st.session_state.sim_alert else "LOW", 
                      delta_color="inverse" if st.session_state.sim_alert else "normal")

        time.sleep(0.01)

    cap.release()

# -------------------- MAIN LOGIC --------------------
if st.session_state.source_mode == "webcam":
    cap = cv2.VideoCapture(0)
    if cap.isOpened():
        process_video(cap)
    else:
        st.error("Webcam not found")
        st.session_state.source_mode = None
else:
    st.info("Select 'Start Webcam' from the sidebar to begin monitoring.")