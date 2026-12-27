# KaamCall on EC2

The Mumbai deployment runs one systemd service under the dedicated kcsarvam account. One Python process shares the booking lock, web sessions and call queues across both loopback listeners. Caddy terminates TLS. The root page offers browser-scoped guest accounts and phone sign-in. The 8018 dashboard and 8378 voice listener do not need public security group rules.

## Release layout

| Path | Contents |
| --- | --- |
| `/opt/kaam-sarvam/app` | Release files, owned by root |
| `/opt/kaam-sarvam/venv` | Python 3.12 virtual environment |
| `/var/lib/kaam-sarvam/kaamcall-in.db` | Persistent INR database owned by the service |
| `/etc/kaam-sarvam.env` | Root-only systemd environment file |
| `/etc/caddy/Caddyfile` | Reverse proxy and route restrictions |

Use a dedicated hostname, phone number, Twilio Verify service and random APP_SECRET. On a shared Caddy server, import only the project’s site block from a separate file. Keep existing virtual hosts intact. Use the service file in this directory. Set the hostname in the Caddy template before validation. Point `DASHBOARD_ORIGIN` and `VOICE_GATEWAY_URL` at the same public HTTPS origin with no trailing slash. Use `MODE=sim`, `HOSTED_GUESTS=true` and `PHONE_CALLBACKS=false`. Keep local and test fixture flags off. These settings disable paid outbound dispatch while allowing browser conversations and signed inbound calls. The Twilio number should use POST to `/incoming`. Twilio Verify handles SMS sign-in. Anonymous demos never require OTP.

## Operational checks

Before switching releases, preserve the previous service, proxy configuration and database. Install dependencies in a separate environment. Check loopback health at both ports. Run synthetic requests against a disposable database. Validate Caddy and reload after active phone calls end. Confirm the public homepage, guest isolation, WebSocket audio and unsigned webhook rejection. Operator and reset endpoints should be inaccessible from the public internet.

```bash
sudo systemctl is-active kaam-sarvam caddy
curl -fsS http://127.0.0.1:8018/health
curl -fsS http://127.0.0.1:8378/health
sudo caddy validate --config /etc/caddy/Caddyfile
sudo journalctl -u kaam-sarvam -n 30 --no-pager
```

A restart expires active login and call sessions. For rollback, start the prior service on its own ports and verify readiness, restore its saved Caddyfile, validate and reload the proxy. Keep the two databases separate. Avoid copying any credentials or databases into the release archive.

The public demo uses an eight-hour secure browser cookie. Each browser has its own set of demo roles. Demo records remain in SQLite beyond cookie expiry. Use fictional details only. This is a single-instance hackathon deployment. Monitor model usage, disk space and response errors. Set usage limits on the provider account before high-traffic promotion.
