# HealStack AI

[![Tests](https://github.com/KumarSambhav01/HealStack-AI/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/KumarSambhav01/HealStack-AI/actions/workflows/tests.yml)

HealStack AI watches your computers and Docker containers, notices when something goes wrong, works out the likely cause, fixes what it safely can, and checks that the fix worked.

It does two jobs:

- **For everyone who signs up:** it opens their backend's address every minute and tells them when it goes down, with the likely cause.
- **For the owner:** it watches the server it runs on and heals problems there.

![A healed incident, with its likely cause and timeline](docs/images/incident.png)

In this example a container crashed. HealStack noticed it, restarted it and confirmed that it was healthy again within 10 seconds of detecting the problem. Nobody pressed a button.

## Checking backends

A user adds an address such as `https://api.example.com/health`. HealStack then

- opens it every minute, and again after 20 seconds if that failed. Two failures in a row are an outage.
- names the likely cause: a missing domain, an expired certificate, a stopped program, an overloaded one, and more.
- writes by email or Telegram when the backend goes down and when it works again.
- shows how much of the time it worked, how fast it answered and all past outages.

If HealStack's own server loses its internet connection, no outages are reported.

![The front page](docs/images/front.png)
![A backend that is down](docs/images/backend.png)

Sign-up is closed at first. `SIGN_UP_OPEN=true` in `.env` opens it; [docs/DEPLOY.md](docs/DEPLOY.md) explains what else a public site needs.

## What it does on its own server

| Step | How |
|---|---|
| **Monitor** | Saves CPU, memory and disk usage every minute, and checks Docker containers every 10 seconds |
| **Detect** | Opens one incident per problem when a limit is crossed, a container goes down or monitoring itself stops |
| **Find anomalies** | An Isolation Forest model learns what is normal and marks unusually high readings, even below the limits |
| **Explain** | Rules look at the busiest programs, container exit codes, recent changes and related events, then name a likely cause with its evidence and a confidence level |
| **Heal** | Runs one of a few approved actions, by hand or automatically |
| **Verify** | Collects new evidence after the action. "It ran" is never reported as "it worked" |
| **Tell** | Writes to you by Telegram or email when an incident opens, is fixed, or could not be healed |
| **Summarize** | On request, a language model describes an incident in a few sentences, using only the collected facts |
| **Record** | Keeps a history of every attempt, including the failed ones |

### What it can heal

| Incident | Action | How recovery is checked |
|---|---|---|
| A managed container is down or unhealthy | Restart the container | It passes its health check, or keeps running if it has none |
| Too many temporary files | Delete old files from HealStack's own folder | The folder is below its limit |
| Disk usage above the limit | Delete old files from HealStack's own folder | Three new disk readings |
| Monitoring has stopped | Restart the monitoring loop | A new reading is saved |

A small agent can report other computers too. Their problems are detected and explained, but never healed.

High CPU and memory are detected and explained, but not healed. Fixing them would mean stopping other people's programs, and that decision belongs to a person.

## Screenshots

| Dashboard | Healing |
|---|---|
| ![Dashboard](docs/images/dashboard.png) | ![Healing](docs/images/healing.png) |

![Computers](docs/images/computers.png)

The screenshots show test data.

## Architecture

```mermaid
flowchart LR
    Browser --> Next["Next.js frontend<br>port 3000"]
    Next -->|passes on<br>API requests| API["FastAPI backend<br>port 8000"]
    Agents["Agents on other<br>computers"] -->|readings| Next

    subgraph Backend loops
        Monitor["Monitoring<br>every minute"]
        Watchdog["Watchdog<br>every 30 s"]
        Containers["Container watcher<br>every 10 s"]
        Healer["Automatic healer<br>every 5 s"]
        Sender["Alert sender<br>every 5 s"]
        Checker["Backend checker<br>every minute"]
    end

    API --- DB[(PostgreSQL)]
    Monitor --> Anomaly["Anomaly detection"] --> DB
    Monitor --> Incidents
    Watchdog --> Incidents
    Containers --> Incidents
    Incidents --> Cause["Root cause rules"] --> DB
    Checker -->|opens| Others["Backends of users"]
    Checker --> Sender
    Incidents --> Sender --> Out["Telegram, email"]
    API -->|facts, on request| Model["Language model"]
    Healer --> Actions["Approved actions"] --> Verify["Recovery check"] --> DB
    Containers --> Docker
    Actions --> Docker
```

**Built with:** Python 3.12, FastAPI, SQLAlchemy, Alembic, PostgreSQL 16, scikit-learn, pandas, psutil, Docker, Next.js 16, React 19 and TypeScript. The charts are drawn as SVG without a chart library.

## Set it up

You need [Python 3.12](https://www.python.org/), [Node.js 20.9 or newer](https://nodejs.org/) and [Docker Desktop](https://www.docker.com/products/docker-desktop/). The commands are for Windows PowerShell.

**1. Get the code and create the settings file**

```powershell
git clone https://github.com/KumarSambhav01/HealStack-AI.git
cd HealStack-AI
Copy-Item .env.example .env
```

Open `.env` and replace `change-me` with a password of your choice for the database.

**2. Install the backend**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements-dev.txt
```

**3. Start the database and the demo container, then create your account**

```powershell
docker compose up -d
python scripts/create_user.py
```

The script asks for a user name and a password. Accounts made with it are owners. Run it again to replace a forgotten password.

**4. Start the backend**

```powershell
python -m uvicorn backend.app.main:app --reload --reload-dir backend
```

The database tables are created and updated by themselves. The API documentation is at http://127.0.0.1:8000/docs.

**5. Start the frontend** in a second terminal

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:3000 and sign in. **Backends** holds the addresses you have checked, **This server** everything about the computer HealStack runs on.

On macOS and Linux, use `cp .env.example .env` and `source venv/bin/activate` instead.

## Try it

The **Healing** page has four tests that cause a real but harmless problem: a busy CPU, a crashed container, a full temporary folder and a stopped monitoring loop. [docs/DEMO.md](docs/DEMO.md) is a script for showing them to others.

## Get alerts

Fill in one or both in `.env` and restart the backend. The **Settings** page shows what is active and can send a test message.

**Telegram**

1. In Telegram, message **@BotFather**, send `/newbot` and follow the steps. Put the token it gives you in `TELEGRAM_BOT_TOKEN`.
2. Send any message to your new bot.
3. Open `https://api.telegram.org/bot<token>/getUpdates` in a browser. Put the number after `"chat":{"id":` in `TELEGRAM_CHAT_ID`.

**Email**, for example with Gmail

1. Turn on 2-step verification in your Google account, then create an app password at https://myaccount.google.com/apppasswords.
2. Fill in `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` (the app password) and `ALERT_EMAIL_TO`.

## Get AI summaries

[Ollama](https://ollama.com/download) runs a language model on your own computer, for free and without an account. Install it, run `ollama pull llama3.2:3b`, and add this to `.env`:

```ini
AI_BASE_URL=http://localhost:11434/v1
AI_MODEL=llama3.2:3b
```

Restart the backend. Every incident page now has a **Write a summary with AI** button. While it writes, the model uses a lot of CPU, which can open an incident of its own.

Any service with an OpenAI-compatible API works too, with its address, model name and `AI_API_KEY`. That service then receives the facts about the incident, such as program and container names.

## Watch other computers

Open **Computers**, add one, and follow the steps shown there. The agent, [agent/healstack_agent.py](agent/healstack_agent.py), only sends readings: it accepts no commands. Computers elsewhere need HealStack on a server with HTTPS.

## Put it on a server

- **Free, without a domain:** [docs/DEPLOY-FREE.md](docs/DEPLOY-FREE.md) uses Vercel, Render and Supabase. It checks the backends of users, but heals nothing.
- **On your own server, with everything:** [docs/DEPLOY.md](docs/DEPLOY.md) explains it step by step for Ubuntu. The files it uses are in `deploy/`.

## Look after your own containers

HealStack only touches containers that carry its label. Add it to a service in that project's `docker-compose.yml`, then run `docker compose up -d` there:

```yaml
labels:
  healstack.managed: "true"
```

## Settings

All of these are optional and go in `.env`.

| Name | Default | Meaning |
|---|---|---|
| `CPU_THRESHOLD` | 80 | Open an incident above this percentage |
| `MEMORY_THRESHOLD` | 90 | Open an incident above this percentage |
| `DISK_THRESHOLD` | 90 | Open an incident above this percentage |
| `MONITORING_INTERVAL_SECONDS` | 60 | Time between readings |
| `RECOVERY_READINGS` | 3 | Normal readings in a row before an incident is resolved |
| `TEMP_FOLDER_LIMIT_MB` | 50 | Limit for HealStack's own temporary folder |
| `TEMP_FILE_MIN_AGE_SECONDS` | 3600 | Only delete temporary files older than this |
| `HEALING_TIMEOUT_SECONDS` | 30 | Stop clearing files or restarting the monitoring loop after this long |
| `KEEP_READINGS_DAYS` | 90 | Delete readings older than this. Incidents are kept |
| `ALLOWED_ORIGINS` | localhost | Addresses at which you open the website |
| `COOKIE_SECURE` | false | Set to `true` when the website uses HTTPS |
| `DATABASE_URL` | | Address of a cloud database, instead of the `POSTGRES_` lines |
| `MONITOR_THIS_SERVER` | true | Set to `false` at a hosting service |
| `PROXY_SECRET` | | Needed when the website runs at another service |
| `SIGN_UP_OPEN` | false | Let other people create accounts |
| `MAX_BACKENDS_PER_USER` | 5 | Limit for people who signed up |
| `KEEP_CHECKS_DAYS` | 30 | Delete checks of backends after this time |
| `CONTACT_EMAIL` | | Shown to visitors |
| `ALLOW_PRIVATE_ADDRESSES` | false | Also check addresses in your own network. Never on a public site |

The settings for alerts and summaries are in [.env.example](.env.example).

## How it stays safe

- A request names an incident and an action from a fixed list. It can't contain a command, a path or a container name.
- Files are deleted only from `runtime/temp`. Links that lead out of it are never followed.
- Containers without the label are never restarted, and the label is checked again right before each restart.
- PostgreSQL itself refuses two unfinished healing attempts for the same incident.
- After three attempts that did not help, HealStack stops and leaves the incident to a person.
- People who sign up see only their own backends. Everything about the server is for owners.
- Checks can't be used to look into the server's own network: private addresses are refused, also behind domain names and redirects.
- New accounts need a confirmed email address.
- Everything else needs a login. Passwords are stored only as scrypt hashes, and ten wrong attempts block an address for 15 minutes.
- Other websites can't use your login: changes are accepted only from the addresses in `ALLOWED_ORIGINS`.
- Each agent has its own token, which can send readings and nothing else.
- The language model only writes text. It never decides or starts a healing action.

## Tests

```powershell
python -m pytest backend/tests
```

The tests need the database from step 3. They use a separate database called `healstack_test` and a stand-in for Docker, so your data and containers are not touched. GitHub also runs them after every push.

## Project structure

```text
agent/             Sends readings from another computer
backend/
  app/
    ai_engine/     Anomaly detection, cause rules, summaries
    api/           Routes
    core/          Settings, database connection, login checks
    healing/       Approved actions, recovery checks, automatic healer
    models/        Database tables
    monitoring/    Background loops and checks
    schemas/       Request and response formats
    services/      Business logic
  migrations/      Database changes, applied at every start
  tests/
frontend/src/
  app/             Pages
  components/      Charts, tables, controls
deploy/            Services and HTTPS setup for a server
docs/              Demo script, server guide, screenshots
scripts/           Account setup
docker-compose.yml PostgreSQL and the demo container
```

## Known limits

- It heals only the computer it runs on. Other computers and backends are watched.
- Checks come from one place. A backend that is unreachable only from other countries looks fine.
- If HealStack or its server goes down, nobody is told. Watch an important one from outside.
- It can't heal its own database, because it needs the database to work.
- The root cause is found with rules, also when a language model writes the summary. It names the likely cause, not a proven one.
- The anomaly model needs at least 30 saved readings before it starts.

## Ideas for later

- Healing on other computers, with a fixed list of actions in the agent
- Kubernetes: restarting pods and scaling deployments
- A public status page for each backend

## Author

**Kumar Sambhav**, B.Tech in Computer Science and Engineering. [GitHub](https://github.com/KumarSambhav01)

Released under the [MIT License](LICENSE).
