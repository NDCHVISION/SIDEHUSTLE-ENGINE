"""
get_token.py
Local helper to generate a YouTube OAuth refresh token.

Fill in your credentials from Google Cloud Console, run once locally,
then copy the printed refresh_token into your GitHub Secrets.

This file is in .gitignore — never commit real credentials.
"""

from google_auth_oauthlib.flow import InstalledAppFlow

flow = InstalledAppFlow.from_client_config(
    {"installed": {
        "client_id": "YOUR_CLIENT_ID.apps.googleusercontent.com",
        "client_secret": "YOUR_CLIENT_SECRET",
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "redirect_uris": ["http://localhost"],
    }},
    # Full scope set: upload + manage titles + read view counts + Analytics.
    # An upload-only token silently breaks A/B tests and analytics.
    scopes=[
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube",
        "https://www.googleapis.com/auth/youtube.force-ssl",
        "https://www.googleapis.com/auth/yt-analytics.readonly",
    ],
)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
print("Refresh token:", creds.refresh_token)
