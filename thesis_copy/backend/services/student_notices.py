"""Configured delivery for approved student notices."""

import json
import os
import re
import smtplib
from email.message import EmailMessage
from urllib.parse import urlparse
from urllib.request import Request, urlopen


def send_missing_grade_notice(appraisal, channel):
    missing = appraisal.missing_grades()
    if not missing:
        raise ValueError("There are no outstanding grade requirements to send.")
    subject = "Outstanding grade requirements"
    lines = [f"{course.code} ({course.status})" for course in missing]
    message = f"Good day, {appraisal.name}. Please contact the Computer Studies Department about: " + ", ".join(lines) + "."
    if channel == "Email":
        host = os.environ.get("APPRAISAL_SMTP_HOST")
        sender = os.environ.get("APPRAISAL_SMTP_FROM")
        username = os.environ.get("APPRAISAL_SMTP_USER")
        password = os.environ.get("APPRAISAL_SMTP_PASSWORD")
        if not host or not sender or bool(username) != bool(password):
            raise ValueError("Configure the SMTP host and sender, and both login settings if authentication is required.")
        if not appraisal.email or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", appraisal.email):
            raise ValueError("This student has no valid email address.")
        email = EmailMessage()
        email["From"] = sender
        email["To"] = appraisal.email
        email["Subject"] = subject
        email.set_content(message)
        with smtplib.SMTP(host, int(os.environ.get("APPRAISAL_SMTP_PORT", "587")), timeout=10) as server:
            server.starttls()
            if username:
                server.login(username, password)
            server.send_message(email)
    elif channel == "SMS":
        url = os.environ.get("APPRAISAL_SMS_URL", "")
        if urlparse(url).scheme != "https" or not urlparse(url).netloc:
            raise ValueError("Configure an HTTPS SMS gateway URL first.")
        phone = re.sub(r"[^\d+]", "", appraisal.phone)
        if re.fullmatch(r"9\d{9}", phone):
            phone = "+63" + phone
        if not re.fullmatch(r"\+[1-9]\d{7,14}", phone):
            raise ValueError("This student has no valid mobile number in international format.")
        token = os.environ.get("APPRAISAL_SMS_TOKEN")
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(url, data=json.dumps({"to": phone, "message": message}).encode(), headers=headers, method="POST")
        with urlopen(request, timeout=10) as response:
            if not 200 <= response.status < 300:
                raise RuntimeError("The SMS gateway rejected the request.")
    else:
        raise ValueError("Select Email or SMS.")

