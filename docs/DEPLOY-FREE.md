# Put HealStack online for free

No domain and no server needed. HealStack runs at three services, which all have a free plan:

| Part | Service | What it does |
|---|---|---|
| Website | [Vercel](https://vercel.com) | The pages people see, at an address like `your-name.vercel.app` |
| Backend | [Render](https://render.com) | Checks the backends every minute and sends alerts |
| Database | [Supabase](https://supabase.com) | Users, backends and history |

Vercel alone is not enough: it runs code only while someone opens a page, but the checks must run all the time.

Checking other people's backends works completely. Healing containers and watching the server are switched off here, because the machines belong to the hosting services. For those, see [DEPLOY.md](DEPLOY.md).

Keep a private note open while you work. You will collect a few secret values. Never put them in the code or on GitHub.

## 1. GitHub

Everything must be merged into the branch `main`.

## 2. Database: Supabase

1. Sign in at https://supabase.com with GitHub and create a **New project**.
2. For the database password, press **Generate a password**, and note it.
3. Choose the region closest to you. Remember it for step 5.
4. When the project is ready, press **Connect** at the top and choose **Session pooler**. Not "Direct connection": Render can't use that one.
5. Copy the address and replace `[YOUR-PASSWORD]`, brackets included, with your password. Note the result as **database address**. It looks like this:

   `postgresql://postgres.abcdefgh:PASSWORD@aws-0-ap-south-1.pooler.supabase.com:5432/postgres`

## 3. Your own account

On your computer, in the project folder with `venv` active:

```powershell
python scripts/create_user.py --cloud
```

Paste the database address (it stays invisible), then choose a user name and password. Use your **email address** as the user name, so that alerts about your own backends reach you.

"Account created" also means that the database works.

## 4. Email: Brevo

New users have to confirm their email address, so the site must be able to send email.

1. Create a free account at https://www.brevo.com. Brevo may take a while to approve it.
2. Under **Settings > Senders, domains**, add your Gmail address as a sender and confirm it with the code you receive.
3. Under **Settings > SMTP & API > SMTP**, note the **Login**, and generate an **SMTP key**. Use the SMTP key, not an API key.

## 5. Backend: Render

1. Open https://render.com/deploy?repo=https://github.com/KumarSambhav01/HealStack-AI and sign in with GitHub.
2. Render reads `render.yaml` and asks for these values:

   | Name | Value |
   |---|---|
   | `DATABASE_URL` | The database address from step 2 |
   | `ALLOWED_ORIGINS` | `https://example.com` for now. You change it in step 7 |
   | `SMTP_USER` | The Brevo login from step 4 |
   | `SMTP_PASSWORD` | The Brevo SMTP key |
   | `ALERT_EMAIL_FROM` | The sender address you confirmed at Brevo |
   | `CONTACT_EMAIL` | An address for visitors with questions. Everyone can see it |

3. Start it. The first time takes several minutes.
4. Open the service `healstack-backend` and note its address at the top, such as `https://healstack-backend-ab12.onrender.com`. Add `/health` to it in the browser: you should see `"status":"healthy"`.
5. Under **Environment**, copy the value of `PROXY_SECRET`.

## 6. Website: Vercel

1. Open https://vercel.com/new, sign in with GitHub and import **HealStack-AI**.
2. Set **Root Directory** to `frontend`. This is important.
3. Under **Environment Variables**, add:

   | Name | Value |
   |---|---|
   | `BACKEND_URL` | The Render address, without a slash at the end |
   | `BACKEND_SECRET` | The `PROXY_SECRET` from Render |

4. Press **Deploy**. Afterwards, note the address of your website under **Domains**.

## 7. Tell the backend where the website is

At Render, under **Environment**, set `ALLOWED_ORIGINS` to the address of your website, such as `https://healstack-ai.vercel.app`, and save. Render restarts the backend. Without this step, signing in is refused.

## 8. Keep it awake

Render puts a free service to sleep after 15 minutes without a visitor. A sleeping HealStack checks nothing. So let another free service open it regularly:

1. Create an account at https://uptimerobot.com or https://cron-job.org.
2. Add an HTTP check of your Render address with `/health` at the end, every 5 minutes.

This also tells you when HealStack itself is down.

## 9. Test it

1. Sign in with your account from step 3. Add `https://api.github.com`. It should work within a minute.
2. In a private window, sign up with a different email address. Look in the spam folder too.
3. Under **Users**, you see both accounts.

## Alerts by Telegram

They are free and more reliable than email from a Gmail sender. Create a bot with @BotFather and add its token at Render as `TELEGRAM_BOT_TOKEN`. Every user can then connect it under **Account**.

## Limits of the free plans

- Without an own domain, Brevo sends in the name of a Gmail address. Some of these emails land in spam or are refused.
- Brevo's free plan sends up to 300 emails a day.
- Render gives 750 free hours a month, which is just enough for one service that never sleeps. Don't run a second free service in the same workspace. Render may also restart free services at any time, so a few checks can be missing.
- Supabase holds 500 MB for free, enough for about 50 backends with 30 days of history. There are no automatic backups.
- Vercel's free plan is for personal use that earns no money.

Limits change. Look at the services' own pages before you rely on them.

## If something doesn't work

| What you see | What to do |
|---|---|
| "Use the website" when you sign in | `BACKEND_SECRET` at Vercel and `PROXY_SECRET` at Render differ. Correct it, then **redeploy** at Vercel |
| "Requests from … are not allowed" | `ALLOWED_ORIGINS` at Render must be exactly the address in the browser |
| "Can't reach the backend" | Is `BACKEND_URL` right? A sleeping backend needs about a minute to wake up |
| Render: "No database is set" or a connection error | Check `DATABASE_URL`. It must be the **Session pooler** address with your real password |
| Vercel can't find Next.js | The Root Directory must be `frontend` |
| No email arrives | Look at **Logs** at Render for `[EMAIL ERROR]`, and in Brevo whether your account is approved and allows unknown IP addresses |

New versions go online by themselves whenever you merge into `main`.
