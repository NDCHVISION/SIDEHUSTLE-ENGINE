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
    scopes=["https://www.googleapis.com/auth/youtube.upload"],
)
creds = flow.run_local_server(port=0)
print("Refresh token:", creds.refresh_token)
