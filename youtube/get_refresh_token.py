import argparse
from google_auth_oauthlib.flow import InstalledAppFlow
# Upload + manage (title A/B updates) + read stats + YouTube Analytics.
# All four are needed: ab_test.py reads view counts and updates titles, and
# analytics_loop.py reads YouTube Analytics. A token minted with
# youtube.upload alone can upload but can't read anything back.
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
parser = argparse.ArgumentParser()
parser.add_argument("--channel", required=True, choices=["finance", "tech", "luxury"])
args = parser.parse_args()
print(f"\nA browser will open. Sign in with your main Google account, then when it asks")
print(f"'Choose an account or brand account', pick the NDCH {args.channel.upper()} channel.")
print("The token is bound to whichever channel you choose there.\n")
flow = InstalledAppFlow.from_client_secrets_file("client_secrets.json", SCOPES)
# prompt="consent" forces Google to issue a NEW refresh token with the full scope set.
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
# Print only — never write the token to disk. youtube/token_<channel>.json used
# to be written here, but those paths were tracked by git, so a routine
# `git add` could have committed a live refresh token.
print()
print(f"Refresh token for {args.channel} (paste into GitHub secret YOUTUBE_REFRESH_TOKEN_{args.channel.upper()}):")
print(creds.refresh_token)
