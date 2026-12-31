# Demo script

A demonstration of about 6 minutes. The container crash is the most important part: if time is short, show only that.

## Before you start (10 minutes earlier)

1. Start Docker Desktop, then run `docker compose up -d`.
2. Start the backend and the frontend.
3. Sign in and open http://localhost:3000/containers. `healstack_demo` must say **Working**.
4. Under **This server**, open **Healing** and turn **Automatic healing** off.
5. Close incidents that are still open, so that the dashboard says **Everything is within limits**.
6. Close heavy programs such as games, and plug in the charger.

7. If you use alerts, press **Send a test message** under **Settings** and keep your phone at hand.
8. If you use AI summaries, write one now. The first takes longest, because the model has to load.

Do one full rehearsal on the same computer the day before.

## 1. The problem (30 seconds)

> When a server fails at night, monitoring sends an alert, and then a person has to wake up, find the cause and fix it. HealStack does the whole chain: it detects the problem, explains it, fixes what is safe to fix, and checks the result.

Open **This server**. Point out the live values, the dashed limits and the history.

## 2. Heal by hand (1 minute)

1. Go to **Healing** and press **Fill folder**.
2. Under **Needs healing**, point out the likely cause, then press **Heal**.
3. In **History**, show the three steps: detected, healed, fixed.

> It did not just delete the files. It measured the folder again before it said "fixed".

## 3. Heal automatically (1 to 2 minutes)

1. Turn **Automatic healing** on.
2. Press **Crash container**. This really kills a web server in Docker.
3. Wait 15 to 20 seconds without touching anything.

> Nobody is pressing a button now. HealStack checks the containers every 10 seconds, so it finds the crash by itself.

4. When **Fixed** appears, click the incident title. Show the likely cause, the evidence and the timeline.
5. Optional: show the two messages on your phone, then press **Write a summary with AI**.

> The language model only puts the facts below into words. It did not decide anything.

## 4. Explain a problem it must not fix (2 minutes)

1. Press **Start CPU test**, then go to **Overview**.
2. While you wait up to a minute, explain anomaly detection (see the questions below).
3. Show the red heading with the likely cause, and the yellow diamond on the CPU chart.

> There is no Heal button here, on purpose. Stopping a program could destroy someone's work, so HealStack explains the problem and leaves the decision to a person.

The test ends by itself after 90 seconds. The incident closes after three normal readings, about 3 minutes later.

## 5. Finish (30 seconds)

Show the numbers on the **Healing** page: problems fixed, attempts that did not help, and average recovery time.

## If something goes wrong

| What you see | What to do |
|---|---|
| "Backend offline" | Look at the backend terminal. Usually Docker, and with it the database, is not running |
| "Docker isn't answering" | Start Docker Desktop and wait. The page recovers by itself |
| "The demo container does not exist yet" | Run `docker compose up -d` |
| You forgot the password | Run `python scripts/create_user.py` with the same user name |
| The summary takes too long | Go on. The likely cause and the timeline show the same facts |
| The CPU incident does not appear | Readings are a minute apart. Wait, or continue and come back |
| Nothing works | Show the screenshots in `docs/images` and explain the steps with them |

## Questions you may get

**Where is the AI?**
In two places: anomaly detection, and the written summaries by a language model. An Isolation Forest, an unsupervised machine learning model from scikit-learn, learns from up to 2,000 past readings and gives each new one a score. A fixed limit only catches "above 80%". The model also catches "60%, although this computer is usually at 8%". The root cause is found with rules, not with machine learning.

**Why Isolation Forest?**
It needs no examples of failures, which a new system does not have. It separates points with random splits. Unusual points need fewer splits, so they get a higher score.

**What are its weaknesses?**
It can't judge values beyond anything it has seen. If memory was always near 80%, then 97% gets the same score as 82%. So there is an extra rule for values far above everything seen so far. A second rule ignores differences below 10 percentage points, to avoid false alarms on a quiet computer.

**Why not use a language model for the root cause?**
Rules always give the same answer for the same evidence, and they can be tested. A language model can invent a cause. So it only writes the summary, gets only the collected facts, and its text is marked as AI-written.

**How do you stop it from doing damage?**
It can only run a few fixed actions. A request can't contain a command or a path. It deletes files only in its own folder and restarts only containers with its label. After three failed attempts it stops.

**How is the login protected?**
Passwords are stored as scrypt hashes. The browser gets a random session token in a cookie that scripts can't read, and the database holds only its hash. Ten wrong attempts block an address for 15 minutes.

**Could someone take over the other computers through HealStack?**
No. The agent only sends readings and never accepts commands. That is also why those computers are watched but not healed.

**What if two people press Heal at the same time?**
The incident is locked in the database, and a unique index allows only one unfinished attempt per incident. The second request is refused. There is a test for this.

**What if HealStack itself crashes?**
At the next start it marks interrupted attempts as failed and opens their incidents again. If only the monitoring loop stops, a separate watchdog notices.

**Doesn't Docker restart containers already?**
Its restart policy reacts when a container exits. It does not react when a program is still running but fails its health check, and it does not record a cause, check recovery or keep a history.

**How is it tested?**
With 330 automated tests that run against a real PostgreSQL database. They cover crashes, failed repairs, simultaneous requests and Docker being off.

**What would you improve next?**
Healing on other computers, with a fixed list of actions in the agent, public status pages, and Kubernetes.

**Can users misuse the backend checks to attack your server?**
No. Every address behind a name is looked up first, and private ones are refused. The connection then goes to exactly the tested address, so a name that changes in between does not help. Redirects are tested again.
