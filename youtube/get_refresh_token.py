import argparse, json
from google_auth_oauthlib.flow import InstalledAppFlow
SCOPES = ["https://www.googleapis.com/auth/youtube.upload","https://www.googleapis.com/auth/youtube","https://www.googleapis.com/auth/youtube.force-ssl"]
parser = argparse.ArgumentParser()
parser.add_argument("--channel", required=True)
args = parser.parse_args()
flow = InstalledAppFlow.from_client_secrets_file("client_secrets.json", SCOPES)
creds = flow.run_local_server(port=0)
data = {"token": creds.token, "refresh_token": creds.refresh_token, "client_id": creds.client_id, "client_secret": creds.client_secret}
f = f"youtube/token_{args.channel}.json"
with open(f, "w") as fh: json.dump(data, fh, indent=2)
print(f"\nRefresh token for {args.channel}: {creds.refresh_token}")
print(f"Saved to {f}")
