# Labelling from a phone (remote access)

The labelling server binds to `127.0.0.1` only. Label data stays on this Mac (`logs/12-judge/labels/`) and every change autosaves there, so a phone is just a remote screen: if the connection drops, nothing is lost (the browser also keeps a local backup and resyncs).

## Turn on a password first (needed for any public URL)
```
LABEL_UI_PASSWORD='<long random string>' [LABEL_UI_USER=mark] uv run python scripts/judge/label_server.py
```
This enables HTTP Basic Auth for every route (any username unless `LABEL_UI_USER` is set). Basic Auth sends the password on each request, so only use it behind HTTPS (all three options below are).

## Options
| | Setup | Pros | Cons |
|---|---|---|---|
| **Tailscale** (recommended) | Install on Mac and phone, same account | Private network, nothing public, no extra auth needed, stable URL | Needs the app on the phone; Mac must be awake |
| **Cloudflare Tunnel + Access** | Needs a Cloudflare account and a domain | Public hostname gated by your identity (email OTP/Google) before the request reaches the server; free tier | Most setup; a domain is required for named tunnels |
| **ngrok + basic auth** | ngrok account and authtoken | Fastest to try; random HTTPS URL | URL is public, so the password is the only gate; free URLs change per run |
### Tailscale
```
brew install --cask tailscale        # sign in on the Mac and the phone
tailscale serve --bg 7581            # HTTPS inside your tailnet: https://<mac-name>.<tailnet>.ts.net
tailscale serve reset                # stop sharing
```
Never use `tailscale funnel` for this (that makes it public).
### Cloudflare Tunnel with Access
```
brew install cloudflared && cloudflared tunnel login
cloudflared tunnel create labelling
cloudflared tunnel route dns labelling labels.<your-domain>
cloudflared tunnel run --url http://127.0.0.1:7581 labelling
```
Then in Zero Trust > Access > Applications, add a self-hosted app for `labels.<your-domain>` with a policy allowing only your email.
### ngrok with basic auth
```
brew install ngrok && ngrok config add-authtoken <token>
ngrok http 7581 --basic-auth 'mark:<long random string>'
```
Also set `LABEL_UI_PASSWORD` on the server so it is protected twice (the browser will ask for both; use the same value).

Stop the tunnel when done. Use a different labeller name per device: two tabs on the same labeller overwrite each other.
