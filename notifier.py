import smtplib
import ssl
import os
import email
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
import streamlit as st

def send_email_alert(to_email, subject, body, attachment_path):
    """
    Sends an email alert with a PDF attachment.
    """
    try:
        # Retrieve credentials
        smtp_config = st.secrets["smtp"]
        smtp_server = smtp_config["server"]
        smtp_port = smtp_config["port"]
        sender_email = smtp_config["email"]
        password = smtp_config["password"]

        # Create message
        msg = MIMEMultipart()
        msg["Subject"] = subject
        msg["From"] = sender_email
        msg["To"] = to_email
        
        # Attach body
        msg.attach(MIMEText(body, "plain"))
        
        # Attach PDF
        if attachment_path and os.path.exists(attachment_path):
            with open(attachment_path, "rb") as f:
                part = MIMEApplication(f.read(), Name=os.path.basename(attachment_path))
            part['Content-Disposition'] = f'attachment; filename="{os.path.basename(attachment_path)}"'
            msg.attach(part)
            
        # Send email
        context = ssl.create_default_context()
        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls(context=context)
            server.login(sender_email, password)
            server.send_message(msg)
            
        return True
    except Exception as e:
        print(f"Email Error: {e}")
        return False
