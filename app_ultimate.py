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
from reporting import generate_incident_report
from behavior import BehaviorAnalyzer
from system_logger import SystemLogger
from notifier import send_email_alert

# Initialize Logger
logger = SystemLogger()
logger.log_info("SYSTEM", "CrowdGuard AI System Initialized")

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

@st.cache_resource
def load_behavior_analyzer():
    return BehaviorAnalyzer()

behavior_analyzer = load_behavior_analyzer()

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
    else:
        # print(f"TTS skipped on non-Windows system: {text}")
        pass

# -------------------- UI SETUP --------------------
# -------------------- UI SETUP --------------------
st.set_page_config(page_title="CrowdGuard SOC", layout="wide", page_icon="🛡️")

# Custom CSS for SOC Theme
st.markdown("""
    <style>
    /* Main Background */
    .stApp {
        background-color: #0E1117;
        color: #00FF00;
        font-family: 'Consolas', 'Courier New', monospace;
    }
    
    /* Hide Streamlit Elements */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    
    /* Metrics Styling */
    div[data-testid="stMetricValue"] {
        font-size: 24px;
        color: #00FF00;
    }
    
    /* Terminal Styling */
    .terminal-box {
        background-color: #000000;
        color: #00FF00;
        padding: 10px;
        border: 1px solid #333;
        border-radius: 5px;
        height: 400px;
        overflow-y: scroll;
        font-family: 'Consolas', monospace;
        font-size: 12px;
        white-space: pre-wrap;
    }
    </style>
    """, unsafe_allow_html=True)

st.markdown("<h1 style='text-align: center; color: #00FF00;'>🛡️ CROWDGUARD SECURITY OPS CENTER</h1>", unsafe_allow_html=True)


# Init session state
for key, val in {
    "source_mode": None, "last_beep": 0, "LOG": [],
    "peak_count": 0, "start_time": time.time(), "zone_beep_timers": {},
    "last_sim_time": 0, "sim_alert": False, "sim_density": 0.0
}.items():
    if key not in st.session_state:
        st.session_state[key] = val

# Sidebar controls
st.sidebar.header("⚙️ Control Settings")
alert_threshold = st.sidebar.slider("Overcrowding Alert Threshold (per zone)", 1, 50, 5)
detection_confidence = st.sidebar.slider("Detection Confidence", 0.1, 1.0, 0.5)

st.sidebar.markdown("---")
st.sidebar.header("🚀 Advanced Features")
enable_audio = st.sidebar.checkbox("Enable Audio Panic Detection", value=True)
enable_sim = st.sidebar.checkbox("Enable Future-Cast Simulation", value=True)
admin_email = st.sidebar.text_input("Admin Email for Alerts")

st.sidebar.markdown("---")
if st.sidebar.button("▶️ Start Webcam"):
    st.session_state.source_mode = "webcam"
if st.sidebar.button("⏹️ Stop Webcam"):
    st.session_state.source_mode = None
if st.sidebar.button("📁 Upload Video"):
    st.session_state.source_mode = "video"
if st.sidebar.button("💾 Export Logs"):
    st.session_state.source_mode = "export"
if st.sidebar.button("🔙 Back to Home"):
    st.session_state.source_mode = None

st.sidebar.markdown("---")
if "latest_report" in st.session_state and st.session_state.latest_report:
    st.sidebar.download_button(
        label="📄 Download Incident Report",
        data=st.session_state.latest_report,
        file_name="incident_report.pdf",
        mime="application/pdf"
    )

# KPI Cards
kpi1, kpi2, kpi3 = st.columns(3)
kpi1.metric("Active Cameras", "1 (Local)", delta_color="normal")
kpi_density = kpi2.empty()
kpi_threat = kpi3.empty()

kpi_density.metric("Crowd Density", "0", delta_color="off")
kpi_threat.metric("Threat Level", "LOW", delta_color="off")

# Main Layout
col_video, col_terminal = st.columns([0.7, 0.3])

with col_video:
    FRAME_WINDOW = st.empty()

with col_terminal:
    st.markdown("**SYSTEM TERMINAL**")
    TERMINAL_PLACEHOLDER = st.empty()

def update_terminal():
    logs = logger.get_logs()
    TERMINAL_PLACEHOLDER.markdown(f"<div class='terminal-box'>{logs}</div>", unsafe_allow_html=True)

# Display metrics (Updated)
def render_stats(current_total, panic_level=0.0):
    kpi_density.metric("Crowd Density", f"{current_total} ppl")
    
    threat = "LOW"
    if panic_level > 0.5 or current_total > 10:
        threat = "MEDIUM"
    if panic_level > 0.8 or current_total > 20:
        threat = "HIGH"
        
    kpi_threat.metric("Threat Level", threat)
    update_terminal()


# Core processing loop
def process_video(cap):
    st.success("✅ Source connected! Monitoring started...")
    
    # Perspective Matrix (for simulation)
    frame_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if frame_w == 0: frame_w, frame_h = 640, 480
    perspective_matrix = get_default_matrix(frame_w, frame_h)

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            st.warning("📴 Video source ended or disconnected.")
            break

        frame = cv2.flip(frame, 1)
        incident_triggered = False
        report_details = ""
        fallen_people = []
        
        # 1. Audio Panic Check
        panic_level = audio_sentinel.get_panic_level() if enable_audio else 0.0
        is_panic = panic_level > 0.8 # Higher threshold for critical alert
        if is_panic:
             msg = f"AUDIO: High frequency scream detected (Confidence: {panic_level*100:.1f}%)"
             report_details += msg + "\n"
             logger.log_warning("AUDIO_SENTINEL", msg)
        
        # 2. Visual Detection & Tracking
        # Use track() instead of predict() for ID persistence
        results = model.track(frame, persist=True, conf=detection_confidence, verbose=False)
        
        # 3. Zone Analysis & Behavioral Analytics
        zone_counts = [0] * (GRID_ROWS * GRID_COLS)
        draw_zone_grid(frame, GRID_ROWS, GRID_COLS)
        
        current_points = [] # For simulation
        current_centroids = [] # For fight detection
        current_ids = [] # For fight detection
        
        # Extract tracks
        if results and results[0].boxes and results[0].boxes.id is not None:
            boxes = results[0].boxes.xyxy.cpu().numpy().astype(int)
            ids = results[0].boxes.id.cpu().numpy().astype(int)
            
            # Update behavior tracks
            behavior_analyzer.update_tracks(ids)
            
            for box, track_id in zip(boxes, ids):
                x1, y1, x2, y2 = box
                xc, yc = (x1 + x2) // 2, (y1 + y2) // 2
                
                # Collect data
                current_points.append((xc, y2))
                current_centroids.append((xc, yc))
                current_ids.append(track_id)
                
                # Zone Counting
                zone_id = get_zone_id(xc, yc, frame_w, frame_h, GRID_ROWS, GRID_COLS)
                zone_counts[zone_id] += 1
                
                # Behavioral: Fall Detection
                is_fall = behavior_analyzer.detect_fall(track_id, (x1, y1, x2, y2))
                
                # Behavioral: Skeleton
                behavior_analyzer.draw_skeleton(frame, (x1, y1, x2, y2))
                
                # Drawing
                color = (0, 255, 0)
                label = f"ID: {track_id}"
                
                if is_panic:
                    color = (0, 0, 255)
                
                if is_fall:
                    color = (0, 0, 255)
                    label = f"FALL! ID: {track_id}"
                    cv2.putText(frame, "FALL DETECTED", (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
                    fallen_people.append(track_id)
                
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(frame, label, (x1, y1 - 30 if is_fall else y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
                cv2.circle(frame, (xc, yc), 3, (0, 0, 255), -1)

        # Behavioral: Fight Detection
        is_fight = behavior_analyzer.detect_fight(current_centroids, current_ids)
        if is_fight:
            cv2.putText(frame, "FIGHT / CONGESTION RISK!", (50, 150), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)
            incident_triggered = True

        total = sum(zone_counts)
        
        # 4. Future-Cast Simulation (Every 2 seconds)
        if enable_sim and time.time() - st.session_state.last_sim_time > 2.0:
            st.session_state.last_sim_time = time.time()
            mapped_points = map_points(current_points, perspective_matrix)
            danger, density = crowd_sim.predict_crowd_crush(mapped_points)
            st.session_state.sim_alert = danger
            if danger:
                 st.session_state.sim_density = density

        # 5. Overlays & Alerts
        # incident_triggered is now initialized earlier or accumulates
        # We need to ensure it's False at start of loop if not already
        # But wait, we used it in the loop above. 
        # Let's move initialization to before the loop or handle it.
        # Actually, let's initialize it at start of frame processing.
        
        # 5. Overlays & Alerts
        
        # Aggregate Fall Alerts
        if fallen_people:
            msg = f"VISION: Fall detected ({len(fallen_people)} person(s) down)"
            report_details += msg + "\n"
            logger.log_warning("VISION_AI", msg)
            
        # Aggregate Prediction Alerts
        if st.session_state.sim_alert:
            density = st.session_state.get("sim_density", 0.0)
            if density > 4:
                msg = f"PREDICTION: Crowd Crush Risk (Density: {density:.2f}/m²)"
                report_details += msg + "\n"
                logger.log_warning("PREDICTION_ENGINE", msg)
            


        # Zone Alerts
        for i, count in enumerate(zone_counts):
            if count >= alert_threshold:
                cv2.putText(frame, f"Zone {i} OVERCROWDED!", (10, 30 + i * 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                
                # Audio Beep Logic
                last_time = st.session_state.zone_beep_timers.get(i, 0)
                if time.time() - last_time > 3:
                    if os.path.exists("Beep2.m4a"):
                        with open("Beep2.m4a", "rb") as f:
                            audio_base64 = base64.b64encode(f.read()).decode()
                            components.html(f"""
                            <audio autoplay>
                            <source src=\"data:audio/mp3;base64,{audio_base64}\" type=\"audio/mp3\">
                            </audio>
                            """, height=0)
                    speak(f"Alert! Overcrowding in zone {i}")
                    st.session_state.zone_beep_timers[i] = time.time()
                incident_triggered = True
                report_details += f"ZONE: Overcrowding in Zone {i} (Count: {count})\n"

        # Check for Aggregated Alert
        if report_details:
            incident_triggered = True
            
            # Red Border
            cv2.rectangle(frame, (0, 0), (frame_w, frame_h), (0, 0, 255), 30)
            
            # Display Alert on Screen
            y_off = 50
            for line in report_details.strip().split('\n'):
                cv2.putText(frame, line, (50, y_off), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                y_off += 40
            
            # Generate Report
            last_report = st.session_state.get("last_report_time", 0)
            if time.time() - last_report > 10: # 10 seconds cooldown
                st.session_state.last_report_time = time.time()
                report_bytes = generate_incident_report(
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                    panic_level,
                    total,
                    frame,
                    alert_type="CRITICAL ALERT",
                    details=report_details
                )
                st.session_state.latest_report = report_bytes
                st.toast("🚨 Critical Incident Report Generated!", icon="📄")
                logger.log_critical("REPORTING", "Critical Incident Report Generated")
                
                if admin_email:
                    try:
                        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_pdf:
                            tmp_pdf.write(report_bytes)
                            tmp_pdf_path = tmp_pdf.name
                        
                        email_body = f"CRITICAL INCIDENT REPORT\n\nDetails:\n{report_details}\n\nPlease find the forensic report attached."
                        if send_email_alert(admin_email, "CrowdGuard Alert: Critical Incident", email_body, tmp_pdf_path):
                            st.toast("📧 Email Alert Sent!", icon="✅")
                            logger.log_info("NOTIFIER", f"Email alert sent to {admin_email}")
                        else:
                            st.toast("❌ Email Failed (Check Logs)", icon="⚠️")
                            logger.log_warning("NOTIFIER", "Email alert failed to send")
                            
                        os.remove(tmp_pdf_path)
                    except Exception as e:
                        st.error(f"Email Error: {e}")

        if total >= alert_threshold:
            st.error(f"🚨 Total crowd too high: {total}")
        else:
            st.success("🟢 Normal density")
            
        render_stats(total, panic_level)

        log_row = {"timestamp": time.strftime("%H:%M:%S")}
        for i, c in enumerate(zone_counts):
            log_row[f"Zone_{i}"] = c
        st.session_state.LOG.append(log_row)

        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        FRAME_WINDOW.image(frame, width=640, channels="RGB")
        time.sleep(0.03)

    cap.release()

# ------------------ MODES ------------------
if st.session_state.source_mode is None:
    st.markdown("""
    This tool uses YOLOv8 for:
    - ✅ Real-time people detection from webcam or video
    - 🧶 Dynamic crowd density analysis using a 3x3 zone grid
    - 🚨 Intelligent alerts with customizable thresholds and audio warnings
    - 📈 Visual heatmaps (live, cumulative, average) and trend graphs
    - 💾 Exportable CSV logs for analysis and record keeping
    - 🔊 **Echo-Visual Panic Detection** (New)
    - 🔮 **Future-Cast Crowd Simulation** (New)
    
    👉 Choose an option from the sidebar to start!
    """)

elif st.session_state.source_mode == "webcam":
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        st.error("❌ Could not open webcam.")
        st.session_state.source_mode = None
    else:
        process_video(cap)

elif st.session_state.source_mode == "video":
    uploaded_file = st.file_uploader("Upload a video", type=["mp4", "avi"])
    if uploaded_file:
        tmp = tempfile.NamedTemporaryFile(delete=False)
        tmp.write(uploaded_file.read())
        cap = cv2.VideoCapture(tmp.name)
        st.success("🎥 Video loaded.")
        process_video(cap)

elif st.session_state.source_mode == "export":
    st.markdown("## 📊 Crowd Log Viewer")

    if st.session_state.LOG:
        df = pd.DataFrame(st.session_state.LOG)

        with st.expander("📄 Raw Log Table"):
            st.dataframe(df, use_container_width=True, height=300)

        with st.expander("📈 Crowd Trend Graph"):
            try:
                df_numeric = df.copy()
                df_numeric["timestamp"] = pd.to_datetime(df_numeric["timestamp"])
                st.line_chart(df_numeric.set_index("timestamp"), height=300)
            except Exception as e:
                st.warning(f"Trend graph couldn't be rendered: {e}")

        with st.expander("🔥 Heatmap of Last Frame"):
            try:
                last_counts = pd.to_numeric(df.iloc[-1].drop("timestamp"), errors='coerce').astype(float).values.reshape(GRID_ROWS, GRID_COLS)
                fig1, ax1 = plt.subplots(figsize=(4, 3))
                sns.heatmap(last_counts, annot=True, cmap="YlOrRd", cbar=True, ax=ax1)
                st.pyplot(fig1)
            except Exception as e:
                st.warning(f"Heatmap render failed: {e}")

        with st.expander("🔁 Cumulative Heatmap (Sum Over Time"):
            try:
                df_numeric = df.drop("timestamp", axis=1).apply(pd.to_numeric, errors="coerce")
                sum_counts = df_numeric.sum().values.reshape(GRID_ROWS, GRID_COLS)
                fig2, ax2 = plt.subplots(figsize=(4, 3))
                sns.heatmap(sum_counts, annot=True, cmap="YlOrRd", cbar=True, ax=ax2)
                st.pyplot(fig2)
            except Exception as e:
                st.warning(f"Cumulative heatmap failed: {e}")

        with st.expander("📊 Average Heatmap (Mean Over Time"):
            try:
                avg_counts = df_numeric.mean().values.reshape(GRID_ROWS, GRID_COLS)
                fig3, ax3 = plt.subplots(figsize=(4, 3))
                sns.heatmap(avg_counts, annot=True, cmap="YlGnBu", cbar=True, ax=ax3)
                st.pyplot(fig3)
            except Exception as e:
                st.warning(f"Average heatmap failed: {e}")

        st.download_button(
            "⬇️ Download Log as CSV",
            df.to_csv(index=False),
            file_name="crowd_log.csv",
            mime="text/csv"
        )
    else:
        st.info("No log data available yet. Try starting webcam or uploading a video.")
