# Deployment

Steward's deployment model: **the application is public; your instance and
data are private.** Any Linux distribution, macOS, or Windows; amd64 or
arm64. An ARM VPS (~€4/mo) or a Raspberry Pi are first-class targets.

## The rule that matters most

**Never expose the app port directly to the internet.** Phase 1 serves Fava,
which has no authentication. Put it behind an authenticating proxy:

1. **Cloudflare Tunnel + Cloudflare Access** (recommended; free ≤ 50 users):
   the origin is never publicly reachable, and board members sign in with
   Google or an emailed one-time PIN — no client installs.
2. **Tailscale**: excellent for admin/SSH access; awkward for a board
   (requires client installs on every device).
3. Your own reverse proxy with SSO (oauth2-proxy, Authelia).

## Docker (recommended)

```bash
git clone https://github.com/tmhastings-org/steward.git
cd steward
LEDGER_DIR=~/my-org-ledger docker compose up -d --build
# App on 127.0.0.1:5000 — reachable only through your tunnel/proxy
```

Images are multi-arch; the same compose file works on an x86 VPS, an ARM
VPS (Hetzner CAX, AWS Graviton), or a Raspberry Pi 4/5.

## Bare Python

```bash
python3 -m venv .venv
.venv/bin/pip install steward-nonprofit   # or: pip install -e . from a clone
.venv/bin/fava ~/my-org-ledger/main.beancount
```

## Backups

Layer 1 is the private git repo itself (`git push` after every session).
Layer 2 is an encrypted offsite snapshot:

```bash
restic -r b2:your-bucket:steward backup ~/my-org-ledger
```

Schedule it nightly (systemd timer or cron) and **test restores quarterly** —
an untested backup is a hope, not a backup. Financial records retention:
7 years standard practice; the Schedule A rolling window plus a multi-year
grant means donor-level data should stay queryable for at least 9.

## Checklist

- [ ] App port bound to localhost or private network only
- [ ] Cloudflare Access (or equivalent) in front, with role-appropriate policies
- [ ] Private ledger repo on GitHub (2FA enforced on the org)
- [ ] Nightly restic backup + quarterly restore test
- [ ] Secrets in environment/config outside the public repo
