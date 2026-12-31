# Put HealStack on a server

HealStack watches the machine it runs on and restarts that machine's containers. So it needs a whole Linux server.

**Only want to check people's backends?** That works for free and without a domain at Vercel, Render and Supabase. See [DEPLOY-FREE.md](DEPLOY-FREE.md).

You need:

- A server (VPS) with **Ubuntu 24.04**, at least 2 GB of memory and 20 GB of disk space
- A domain or subdomain whose DNS **A record** points to the server's IP address

No domain? Do steps 1 to 5, leave `.env` with the default addresses, and use [the private way](#without-a-domain) at the end.

## 1. Install the programs

Connect with `ssh`, then run:

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y git python3-venv docker.io docker-compose-v2 caddy ufw
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs
```

With 2 GB of memory, add 2 GB of swap space, so that building the website can't run out of memory:

```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## 2. Close everything except SSH and the website

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80,443/tcp
sudo ufw enable
```

## 3. Get the code

HealStack runs as its own user. This user may control Docker, which is almost as powerful as an administrator, so don't use the account for anything else.

```bash
sudo useradd --system --create-home --home-dir /var/lib/healstack --shell /bin/bash healstack
sudo usermod -aG docker healstack
sudo git clone https://github.com/KumarSambhav01/HealStack-AI.git /opt/healstack
sudo chown -R healstack:healstack /opt/healstack
```

## 4. Fill in the settings

```bash
sudo -iu healstack
cd /opt/healstack
cp .env.example .env
chmod 600 .env
nano .env
```

- Replace `change-me` with a long random password, for example from `openssl rand -hex 24`. Do this before the database starts for the first time.
- With a domain, also add these two lines:

```ini
ALLOWED_ORIGINS=["https://healstack.example.com"]
COOKIE_SECURE=true
```

## 5. Install and start HealStack

Still as the user `healstack`:

```bash
docker compose up -d
python3 -m venv backend/venv
backend/venv/bin/python -m pip install -r backend/requirements.txt
backend/venv/bin/python scripts/create_user.py
cd frontend && npm ci && npm run build
exit
```

Then, as your own user, let the server start both parts now and after every reboot:

```bash
sudo cp /opt/healstack/deploy/healstack-*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now healstack-backend healstack-frontend
```

## 6. Turn on HTTPS

```bash
sudo cp /opt/healstack/deploy/Caddyfile /etc/caddy/Caddyfile
sudo nano /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

In the editor, replace `healstack.example.com` with your domain. Caddy gets the certificate by itself. Open `https://` and your domain, then sign in. Until step 7, nobody else can create an account.

Keep Caddy as the only way in. Never open ports 3000, 8000 or 5432 to the internet.

## 7. Let other people sign up

**First: email.** New users must confirm their address, so the site has to send email reliably. A Gmail account is fine for a first test, but it allows only a few hundred emails a day and is not meant for this. For a real site use a sending service such as Brevo, Resend or Amazon SES, and add the DNS records (SPF and DKIM) it shows you. Without them your emails land in spam folders.

As the user `healstack`, add to `/opt/healstack/.env`:

```ini
SIGN_UP_OPEN=true
CONTACT_EMAIL=you@example.com
SMTP_HOST=
SMTP_PORT=2525
SMTP_USER=
SMTP_PASSWORD=
ALERT_EMAIL_FROM=alerts@your-domain.example
ALERT_EMAIL_TO=you@example.com
# Optional, for alerts by Telegram. The README explains how to get a bot.
TELEGRAM_BOT_TOKEN=
```

Use port 2525 if your email service offers it: some server companies, DigitalOcean among them, block the usual ports 25, 465 and 587. For Brevo the host is `smtp-relay.brevo.com`.

Then restart: `sudo systemctl restart healstack-backend`

**Then check, before you tell anyone about it:**

1. Sign up with another email address of yours. The email should arrive in the inbox, not in the spam folder.
2. Add a backend. Try `http://127.0.0.1:8000` too: it must be refused.
3. Signed in with that account, open `/server`. You must land on **Backends**.
4. Read `/privacy`. It describes what HealStack stores. Laws differ between countries, and many also require your name and address on the site, so check what applies to you.
5. Set up the backup below.

**When it runs:** under **This server > Settings** you see who signed up, and can block someone. `SIGN_UP_OPEN=false` closes the site to new users at any time.

One small server (2 GB) is meant for the first few hundred backends. Every backend is about 1,440 checks a day.

## Watch your other computers

Open **Computers**, add one, and follow the steps shown there.

## Update

```bash
sudo -iu healstack
cd /opt/healstack && git pull && docker compose up -d
backend/venv/bin/python -m pip install -r backend/requirements.txt
cd frontend && npm ci && npm run build
exit
sudo systemctl restart healstack-backend healstack-frontend
```

Database changes are applied when the backend starts. Make a backup first.

## Back up

```bash
sudo -iu healstack
cd /opt/healstack
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > ~/healstack-$(date +%F).sql
```

Copy the file to another computer. A backup on the same server is lost with it.

## If something doesn't work

| What you see | What to do |
|---|---|
| The page doesn't open | `sudo journalctl -u caddy -n 50`. Usually the domain doesn't point to the server yet |
| "Can't reach the backend" | `sudo journalctl -u healstack-backend -n 50` |
| "Requests from … are not allowed" | `ALLOWED_ORIGINS` must be exactly the address in the browser, without a slash at the end. Restart the backend |
| No email arrives | `sudo journalctl -u healstack-backend \| grep EMAIL` |
| You sign in and land on the login page again | `COOKIE_SECURE=true` only works with an `https://` address |

## Without a domain

Skip step 6 and don't add the two lines in step 4. HealStack then can't be reached from the internet at all. On your own computer, open a private tunnel and leave the window open:

```bash
ssh -L 3000:127.0.0.1:3000 you@your-server-ip
```

Then open http://localhost:3000.
