# HealStack AI

[![Tests](https://github.com/KumarSambhav01/HealStack-AI/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/KumarSambhav01/HealStack-AI/actions/workflows/tests.yml)

HealStack AI watches a computer and its Docker containers, notices when something goes wrong, works out the likely cause, fixes what it safely can, and checks that the fix worked.

![A healed incident, with its likely cause and timeline](docs/images/incident.png)

In this example a container crashed. HealStack noticed it, restarted it and confirmed that it was healthy again within 10 seconds of detecting the problem. Nobody pressed a button.

## What it does

| Step | How |
|---|---|
| **Monitor** | Saves CPU, memory and disk usage every minute, and checks Docker containers every 10 seconds |
| **Detect** | Opens one incident per problem when a limit is crossed, a container goes down or monitoring itself stops |
| **Find anomalies** | An Isolation Forest model learns what is normal and marks unusually high readings, even below the limits |
| **Explain** | Rules look at the busiest programs, container exit codes, recent changes and related events, then name a likely cause with its evidence and a confidence level |
| **Heal** | Runs one of a few approved actions, by hand or automatically |
| **Verify** | Collects new evidence after the action. "It ran" is never reported as "it worked" |
| **Record** | Keeps a history of every attempt, including the failed ones |

### What it can heal

| Incident | Action | How recovery is checked |
|---|---|---|
| A managed container is down or unhealthy | Restart the container | It passes its health check, or keeps running if it has none |
| Too many temporary files | Delete old files from HealStack's own folder | The folder is below its limit |
| Disk usage above the limit | Delete old files from HealStack's own folder | Three new disk readings |
| Monitoring has stopped | Restart the monitoring loop | A new reading is saved |

High CPU and memory are detected and explained, but not healed. Fixing them would mean stopping other people's programs, and that decision belongs to a person.

## Screenshots

| Dashboard | Healing |
|---|---|
| ![Dashboard](docs/images/dashboard.png) | ![Healing](docs/images/healing.png) |

The screenshots show test data.

## Architecture

```mermaid
flowchart LR
    Browser --> Next["Next.js frontend<br>port 3000"]
    Browser -->|reads data| API["FastAPI backend<br>port 8000"]
    Next -->|healing requests<br>with secret key| API

    subgraph Backend loops
        Monitor["Monitoring<br>every minute"]
        Watchdog["Watchdog<br>every 30 s"]
        Containers["Container watcher<br>every 10 s"]
        Healer["Automatic healer<br>every 5 s"]
    end

    API --- DB[(PostgreSQL)]
    Monitor --> Anomaly["Anomaly detection"] --> DB
    Monitor --> Incidents
    Watchdog --> Incidents
    Containers --> Incidents
    Incidents --> Cause["Root cause rules"] --> DB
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

Open `.env` and replace both `change-me` values.

**2. Install the backend and create the healing key**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements-dev.txt
python scripts/create_healing_key.py
```

**3. Start the database and the demo container**

```powershell
docker compose up -d
```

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

Open http://localhost:3000.

On macOS and Linux, use `cp .env.example .env` and `source venv/bin/activate` instead.

## Try it

The **Healing** page has four tests that cause a real but harmless problem: a busy CPU, a crashed container, a full temporary folder and a stopped monitoring loop. [docs/DEMO.md](docs/DEMO.md) is a script for showing them to others.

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

## How it stays safe

- A request names an incident and an action from a fixed list. It can't contain a command, a path or a container name.
- Files are deleted only from `runtime/temp`. Links that lead out of it are never followed.
- Containers without the label are never restarted, and the label is checked again right before each restart.
- PostgreSQL itself refuses two unfinished healing attempts for the same incident.
- After three attempts that did not help, HealStack stops and leaves the incident to a person.
- Healing needs a secret key, which stays on the server and never reaches the browser.

## Tests

```powershell
python -m pytest backend/tests
```

The tests need the database from step 3. They use a separate database called `healstack_test` and a stand-in for Docker, so your data and containers are not touched. GitHub also runs them after every push.

## Project structure

```text
backend/
  app/
    ai_engine/     Anomaly detection and root cause rules
    api/           Routes
    core/          Settings, database connection, healing key
    healing/       Approved actions, recovery checks, automatic healer
    models/        Database tables
    monitoring/    Background loops and checks
    schemas/       Request and response formats
    services/      Business logic
  migrations/      Database changes, applied at every start
  tests/
frontend/src/
  app/             Pages: dashboard, containers, healing, incidents
  components/      Charts, tables, controls
docs/              Demo script and screenshots
scripts/           Healing key setup
docker-compose.yml PostgreSQL and the demo container
```

## Known limits

- It watches the one computer it runs on.
- There is no login. Apart from healing, anyone who can reach the API can read and change incidents, so keep it on your own computer.
- It can't heal its own database, because it needs the database to work.
- The root cause is found with rules, not with a language model. It names the likely cause, not a proven one.
- The anomaly model needs at least 30 saved readings before it starts.

## Ideas for later

- Written incident summaries by a language model, based on the collected evidence
- Notifications by email or chat
- Kubernetes: restarting pods and scaling deployments
- Watching several computers, with Prometheus as the source of metrics

## Author

**Kumar Sambhav**, B.Tech in Computer Science and Engineering. [GitHub](https://github.com/KumarSambhav01)

Released under the [MIT License](LICENSE).
