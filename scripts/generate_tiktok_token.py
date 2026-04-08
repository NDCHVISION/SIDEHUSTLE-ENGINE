"""
scripts/generate_tiktok_token.py
One-time helper to obtain TikTok OAuth2 access tokens for each channel.

Usage:
  1. Set TIKTOK_CLIENT_KEY and TIKTOK_CLIENT_SECRET env vars
  2. Run: python scripts/generate_tiktok_token.py
  3. Open the printed URL in your browser
  4. Authorize the app for each TikTok account
  5. Copy the access_token and add to GitHub Secrets:
     TIKTOK_ACCESS_TOKEN_FINANCE
     TIKTOK_ACCESS_TOKEN_TECH
     TIKTOK_ACCESS_TOKEN_LUXURY
"""
import os
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

import requests

CLIENT_KEY = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
CLIENT_SECRET = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()
REDIRECT_URI = "http://localhost:8585/callback"
SCOPES = "user.info.basic,video.upload,video.publish"

if not CLIENT_KEY or not CLIENT_SECRET:
    print("ERROR: Set TIKTOK_CLIENT_KEY and TIKTOK_CLIENT_SECRET env vars.")
    sys.exit(1)


class CallbackHandler(BaseHTTPRequestHandler):
    """Handles the OAuth callback from TikTok."""

    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        code = params.get("code", [None])[0]

        if not code:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b"No code received.")
            return

        # Exchange code for access token
        resp = requests.post(
            "https://open.tiktokapis.com/v2/oauth/token/",
            data={
                "client_key": CLIENT_KEY,
                "client_secret": CLIENT_SECRET,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": REDIRECT_URI,
            },
            timeout=15,
        )
        data = resp.json()
        access_token = data.get("access_token", "")
        open_id = data.get("open_id", "")
        refresh_token = data.get("refresh_token", "")

        if access_token:
            print(f"\n{'='*60}")
            print("  ACCESS TOKEN OBTAINED")
            print(f"  Open ID:       {open_id}")
            print(f"  Access Token:  {access_token[:20]}...")
            print(f"  Refresh Token: {refresh_token[:20]}...")
            print(f"{'='*60}")
            print("\nAdd this as a GitHub Secret:")
            print(f"  TIKTOK_ACCESS_TOKEN_<CHANNEL> = {access_token}")
            print()

            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Token obtained! Check terminal.")
        else:
            print(f"ERROR: {data}")
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b"Token exchange failed. Check terminal.")

    def log_message(self, format, *args):
        pass


def main():
    auth_url = (
        f"https://www.tiktok.com/v2/auth/authorize/"
        f"?client_key={CLIENT_KEY}"
        f"&scope={SCOPES}"
        f"&response_type=code"
        f"&redirect_uri={REDIRECT_URI}"
    )

    print(f"\n{'='*60}")
    print("  TIKTOK OAUTH TOKEN GENERATOR")
    print(f"{'='*60}")
    print("\nOpen this URL in your browser:")
    print(f"\n  {auth_url}")
    print(f"\nWaiting for callback on {REDIRECT_URI}...")

    server = HTTPServer(("localhost", 8585), CallbackHandler)
    server.handle_request()
    print("\nDone. Repeat for each channel's TikTok account.")


if __name__ == "__main__":
    main()
