#!/usr/bin/env python3
"""
One-time helper — run this LOCALLY (not in the Claude Code environment) to
obtain a Gmail OAuth refresh token.

Prerequisites:
  1. Go to https://console.cloud.google.com/
  2. Create a project (or pick an existing one)
  3. Enable the Gmail API for the project
  4. Create OAuth 2.0 credentials:
       - Application type: Desktop app
       - Download the JSON and note the client_id and client_secret
  5. Run this script:
       python3 get_gmail_token.py --client-id <id> --client-secret <secret>
  6. A browser window opens — sign in as joe.houghton@gmail.com and grant access
  7. Copy the three values printed at the end into your Claude Code environment
     settings as GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN

The refresh token does not expire unless access is revoked.
"""

import argparse
import json
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

AUTH_URL  = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE     = "https://www.googleapis.com/auth/gmail.send"
REDIRECT  = "http://localhost:8765"

auth_code = None


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        global auth_code
        params = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
        auth_code = params.get("code")
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"<h2>Authorised. You can close this tab.</h2>")

    def log_message(self, *_):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--client-id",     required=True)
    parser.add_argument("--client-secret", required=True)
    args = parser.parse_args()

    url = (
        f"{AUTH_URL}?response_type=code"
        f"&client_id={urllib.parse.quote(args.client_id)}"
        f"&redirect_uri={urllib.parse.quote(REDIRECT)}"
        f"&scope={urllib.parse.quote(SCOPE)}"
        f"&access_type=offline"
        f"&prompt=consent"
    )
    print("Opening browser for Google sign-in…")
    webbrowser.open(url)

    server = HTTPServer(("localhost", 8765), _Handler)
    server.handle_request()

    if not auth_code:
        raise SystemExit("No auth code received.")

    data = urllib.parse.urlencode({
        "code":          auth_code,
        "client_id":     args.client_id,
        "client_secret": args.client_secret,
        "redirect_uri":  REDIRECT,
        "grant_type":    "authorization_code",
    }).encode()
    req = urllib.request.Request(TOKEN_URL, data=data,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req) as resp:
        tokens = json.loads(resp.read())

    print("\n✅  Add these to your Claude Code environment settings:\n")
    print(f"  GMAIL_CLIENT_ID      = {args.client_id}")
    print(f"  GMAIL_CLIENT_SECRET  = {args.client_secret}")
    print(f"  GMAIL_REFRESH_TOKEN  = {tokens['refresh_token']}")
    print()


if __name__ == "__main__":
    main()
