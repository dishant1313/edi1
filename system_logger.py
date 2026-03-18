import csv
import os
import time
import streamlit as st
from datetime import datetime

class SystemLogger:
    def __init__(self, log_file="logs/system_events.csv"):
        self.log_file = log_file
        self._ensure_log_dir()
        self._ensure_session_state()

    def _ensure_log_dir(self):
        if not os.path.exists("logs"):
            os.makedirs("logs")
        if not os.path.exists(self.log_file):
            with open(self.log_file, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["Timestamp", "Level", "Component", "Message"])

    def _ensure_session_state(self):
        if "log_feed" not in st.session_state:
            st.session_state["log_feed"] = []

    def _log(self, level, component, message):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # 1. File Logging
        with open(self.log_file, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([timestamp, level, component, message])
            
        # 2. UI Logging (Keep last 50)
        log_entry = f"[{timestamp}] [{level}] [{component}] {message}"
        st.session_state["log_feed"].append(log_entry)
        if len(st.session_state["log_feed"]) > 50:
            st.session_state["log_feed"].pop(0)

    def log_info(self, component, message):
        self._log("INFO", component, message)

    def log_warning(self, component, message):
        self._log("WARNING", component, message)

    def log_critical(self, component, message):
        self._log("CRITICAL", component, message)

    def get_logs(self):
        if "log_feed" in st.session_state:
            return "\n".join(st.session_state["log_feed"])
        return ""
