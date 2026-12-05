"""Run ONCE on your own computer to get a YouTube refresh token.

    pip install google-auth-oauthlib
    python get_youtube_token.py client_secret.json

A browser opens. Log in with the Google account that owns the YouTube channel.
The script prints the refresh token. Put it into GitHub Secrets as
NITYA_YT_REFRESH_TOKEN. Never paste it in chat.
"""
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

if len(sys.argv) != 2:
    sys.exit("Usage: python get_youtube_token.py client_secret.json")
flow = InstalledAppFlow.from_client_secrets_file(sys.argv[1], SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
print("\nREFRESH TOKEN (keep secret):\n" + creds.refresh_token)
