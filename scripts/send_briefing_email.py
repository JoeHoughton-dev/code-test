#!/usr/bin/env python3
"""
Send the daily briefing via Gmail REST API.

Required environment variables:
  GMAIL_CLIENT_ID      – OAuth 2.0 client ID from Google Cloud Console
  GMAIL_CLIENT_SECRET  – OAuth 2.0 client secret
  GMAIL_REFRESH_TOKEN  – Long-lived refresh token (run get_gmail_token.py once to obtain)

Usage:
  python3 send_briefing_email.py --html /tmp/daily-briefing.html \
      --to joe.houghton@gmail.com \
      --subject "Daily Briefing — Friday 25 July 2026"
"""

import argparse
import base64
import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
GMAIL_SEND_URL  = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"

PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
CA_BUNDLE = "/root/.ccr/ca-bundle.crt"


def _build_opener():
    """Return a urllib opener that honours the session proxy and CA bundle."""
    ctx = ssl.create_default_context()
    if os.path.exists(CA_BUNDLE):
        ctx.load_verify_locations(CA_BUNDLE)

    handlers = [urllib.request.HTTPSHandler(context=ctx)]
    if PROXY:
        host = PROXY.replace("http://", "").replace("https://", "")
        handlers.append(urllib.request.ProxyHandler({"https": f"http://{host}"}))

    return urllib.request.build_opener(*handlers)


def get_access_token(client_id, client_secret, refresh_token):
    """Exchange a refresh token for a short-lived access token."""
    opener = _build_opener()
    data = urllib.parse.urlencode({
        "client_id":     client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type":    "refresh_token",
    }).encode()
    req = urllib.request.Request(OAUTH_TOKEN_URL, data=data,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with opener.open(req, timeout=15) as resp:
            payload = json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")
        sys.exit(f"Token exchange failed ({exc.code}): {body}")

    if "access_token" not in payload:
        sys.exit(f"No access_token in response: {payload}")
    return payload["access_token"]


def send_email(access_token, to_addr, subject, html_body):
    """Send an HTML email via the Gmail REST API."""
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = "me"
    msg["To"]      = to_addr
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    payload = json.dumps({"raw": raw}).encode()

    opener = _build_opener()
    req = urllib.request.Request(
        GMAIL_SEND_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type":  "application/json",
        },
    )
    try:
        with opener.open(req, timeout=20) as resp:
            result = json.loads(resp.read())
        print(f"Gmail send OK — message id: {result.get('id')}")
        return result
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")
        sys.exit(f"Gmail send failed ({exc.code}): {body}")


def main():
    parser = argparse.ArgumentParser(description="Send daily briefing via Gmail API")
    parser.add_argument("--html",    required=True, help="Path to HTML file")
    parser.add_argument("--to",      required=True, help="Recipient email address")
    parser.add_argument("--subject", required=True, help="Email subject line")
    args = parser.parse_args()

    client_id     = os.environ.get("GMAIL_CLIENT_ID")
    client_secret = os.environ.get("GMAIL_CLIENT_SECRET")
    refresh_token = os.environ.get("GMAIL_REFRESH_TOKEN")

    missing = [k for k, v in {
        "GMAIL_CLIENT_ID": client_id,
        "GMAIL_CLIENT_SECRET": client_secret,
        "GMAIL_REFRESH_TOKEN": refresh_token,
    }.items() if not v]
    if missing:
        sys.exit(
            f"Missing environment variables: {', '.join(missing)}\n"
            "Run scripts/get_gmail_token.py locally to set these up."
        )

    with open(args.html) as fh:
        html_body = fh.read()

    print("Obtaining Gmail access token...")
    token = get_access_token(client_id, client_secret, refresh_token)

    print(f"Sending to {args.to}...")
    send_email(token, args.to, args.subject, html_body)


if __name__ == "__main__":
    main()
