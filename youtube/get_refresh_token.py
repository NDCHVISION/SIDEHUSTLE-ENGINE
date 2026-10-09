import argparse, json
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
parser.add_argument("--channel", required=True)
args = parser.parse_args()
flow = InstalledAppFlow.from_client_secrets_file("client_secrets.json", SCOPES)
# prompt="consent" forces Google to issue a NEW refresh token with the full scope set.
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
data = {"token": creds.token, "refresh_token": creds.refresh_token, "client_id": creds.client_id, "client_secret": creds.client_secret}
f = f"youtube/token_{args.channel}.json"
with open(f, "w") as fh: json.dump(data, fh, indent=2)
print(f"\nRefresh token for {args.channel}: {creds.refresh_token}")
print(f"Saved to {f}")
