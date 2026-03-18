from fpdf import FPDF
import tempfile
import os
import cv2
import uuid
from datetime import datetime

class ForensicReport(FPDF):
    def __init__(self):
        super().__init__()
        self.case_id = str(uuid.uuid4())
        self.report_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def header(self):
        # Logo or Branding Line
        self.set_font("Arial", "B", 16)
        self.cell(0, 10, "SECURITY INCIDENT REPORT", ln=True, align="C")
        
        # Subtitle
        self.set_font("Arial", "", 10)
        self.set_text_color(128, 128, 128) # Grey
        self.cell(0, 5, "AUTOMATED SURVEILLANCE LOG", ln=True, align="C")
        self.ln(5)
        
        # Generated Metadata (Right Aligned)
        self.set_font("Arial", "", 9)
        self.set_text_color(0, 0, 0)
        self.cell(0, 5, f"Case ID: {self.case_id}", ln=True, align="R")
        self.cell(0, 5, f"Date: {self.report_date.split(' ')[0]}", ln=True, align="R")
        self.ln(5)
        
        # Line separator
        self.set_draw_color(0, 0, 0)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(10)

    def footer(self):
        self.set_y(-15)
        self.set_font("Arial", "I", 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, "CONFIDENTIAL - CROWDGUARD AI SYSTEM - DO NOT DISTRIBUTE", align="C")

def generate_incident_report(timestamp, panic_level, crowd_count, frame_image, alert_type="General Alert", details=""):
    """
    Generates a Professional Forensic PDF report.
    """
    pdf = ForensicReport()
    pdf.add_page()
    
    # 1. Metadata Table
    pdf.set_font("Arial", "B", 12)
    pdf.set_text_color(0, 0, 0)
    
    # Row 1: Incident Type | Severity
    pdf.set_font("Arial", "B", 11)
    pdf.cell(40, 10, "Incident Type:", border=1)
    pdf.set_font("Arial", "", 11)
    pdf.cell(55, 10, alert_type, border=1)
    
    pdf.set_font("Arial", "B", 11)
    pdf.cell(40, 10, "Severity:", border=1)
    pdf.set_font("Arial", "B", 11)
    if "ALERT" in alert_type.upper() or "CRITICAL" in alert_type.upper():
        pdf.set_text_color(255, 0, 0)
        severity = "CRITICAL"
    else:
        pdf.set_text_color(0, 128, 0)
        severity = "NORMAL"
    pdf.cell(55, 10, severity, border=1, ln=True)
    pdf.set_text_color(0, 0, 0)

    # Row 2: Camera ID | Crowd Count
    pdf.set_font("Arial", "B", 11)
    pdf.cell(40, 10, "Camera ID:", border=1)
    pdf.set_font("Arial", "", 11)
    pdf.cell(55, 10, "CAM-01", border=1)
    
    pdf.set_font("Arial", "B", 11)
    pdf.cell(40, 10, "Crowd Count:", border=1)
    pdf.set_font("Arial", "", 11)
    pdf.cell(55, 10, str(crowd_count), border=1, ln=True)

    # Row 3: Location | Status
    pdf.set_font("Arial", "B", 11)
    pdf.cell(40, 10, "Location:", border=1)
    pdf.set_font("Arial", "", 11)
    pdf.cell(55, 10, "Main Hall", border=1)
    
    pdf.set_font("Arial", "B", 11)
    pdf.cell(40, 10, "Status:", border=1)
    pdf.set_font("Arial", "", 11)
    pdf.cell(55, 10, "Active Alert", border=1, ln=True)
    
    pdf.ln(10)
    
    # 2. Visual Evidence Section
    pdf.set_font("Arial", "B", 13)
    pdf.cell(0, 10, "VISUAL EVIDENCE SNAPSHOT", ln=True)
    pdf.ln(2)
    
    if frame_image is not None:
        # Save temp image
        with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
            cv2.imwrite(tmp.name, frame_image)
            # Center image: Page width 210mm, margins 10mm -> 190. Image 170mm. x = (210-170)/2 = 20
            pdf.image(tmp.name, x=20, y=pdf.get_y(), w=170)
            tmp_path = tmp.name
        
        # Cleanup temp image
        try:
            os.remove(tmp_path)
        except:
            pass
    
    pdf.ln(95) # Adjust based on image height (approx w=160 -> h=120 for 4:3)
    
    # 3. Forensic Log Section
    pdf.set_font("Arial", "B", 13)
    pdf.cell(0, 10, "SENSOR TELEMETRY", ln=True)
    pdf.ln(5)
    
    # Log Box
    pdf.set_font("Courier", "", 10)
    pdf.set_fill_color(245, 245, 245) # Light grey
    pdf.set_text_color(50, 50, 50)
    
    # Prepare log content
    log_content = f"TIMESTAMP: {timestamp}\n"
    log_content += f"PANIC_LEVEL: {panic_level:.4f}\n"
    if details:
        log_content += "-" * 50 + "\n"
        log_content += details
    
    pdf.multi_cell(0, 6, log_content, fill=True, border=1)
    
    # Output
    return pdf.output(dest="S").encode("latin-1")
