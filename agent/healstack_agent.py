"""
HealStack agent: sends the CPU, memory and disk usage of this computer to a
HealStack server once a minute.

It only sends. The server can't run anything on this computer. Sent are the
three percentages and the names of the busiest programs, nothing else.

Needs Python 3.9 or newer and:  python -m pip install psutil

Set these two environment variables, then run  python healstack_agent.py
  HEALSTACK_URL    the address of HealStack, such as https://healstack.example
  HEALSTACK_TOKEN  the token shown when the computer was added
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from urllib.parse import urlsplit

import psutil

INTERVAL_SECONDS = 60


def program_name(process):
    name = (process.info["name"] or "unknown")[:100]
    return name[:-4] if name.lower().endswith(".exe") else name


def top_programs(usage):
    programs = [
        {
            "name": name,
            "percent": round(min(sum(values), 100), 1),
            "processes": len(values)
        }
        for name, values in usage.items()
    ]
    programs.sort(key=lambda program: program["percent"], reverse=True)
    return programs[:10]


def take_reading():
    # Process 0 on Windows is the idle time of the CPU, not a program.
    processes = [p for p in psutil.process_iter(["name"]) if p.pid != 0]

    for process in processes:
        try:
            process.cpu_percent(None)
        except psutil.Error:
            pass

    cpu_usage = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory()
    by_cpu, by_memory = defaultdict(list), defaultdict(list)

    for process in processes:
        try:
            name = program_name(process)
            by_cpu[name].append(
                process.cpu_percent(None) / psutil.cpu_count()
            )
            by_memory[name].append(
                process.memory_info().rss / memory.total * 100
            )
        except psutil.Error:
            pass  # it ended, or may not be read

    return {
        "cpu_usage": cpu_usage,
        "memory_usage": memory.percent,
        "disk_usage": psutil.disk_usage(os.path.abspath(os.sep)).percent,
        "programs_by_cpu": top_programs(by_cpu),
        "programs_by_memory": top_programs(by_memory)
    }


class NoRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the token to another address."""

    def redirect_request(self, *args, **kwargs):
        return None


def send(opener, url, token, reading):
    request = urllib.request.Request(
        f"{url}/api/v1/agent/readings",
        data=json.dumps(reading).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        },
        method="POST"
    )
    with opener.open(request, timeout=30):
        pass


def main():
    url = os.environ.get("HEALSTACK_URL", "").rstrip("/")
    token = os.environ.get("HEALSTACK_TOKEN", "")

    if not url or not token:
        sys.exit("Set HEALSTACK_URL and HEALSTACK_TOKEN first.")

    address = urlsplit(url)

    if address.scheme != "https" and address.hostname not in (
        "localhost", "127.0.0.1"
    ):
        sys.exit("Use an https:// address, so that nobody can read the token.")

    opener = urllib.request.build_opener(NoRedirects)
    print(f"Sending to {url} every {INTERVAL_SECONDS} seconds. "
          "Press Ctrl+C to stop.")

    while True:
        started = time.monotonic()

        try:
            send(opener, url, token, take_reading())
            print(time.strftime("%H:%M:%S"), "sent", flush=True)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                sys.exit("The server does not know this token. "
                         "Add the computer again.")
            print(time.strftime("%H:%M:%S"), f"server error {e.code}",
                  flush=True)
        except OSError as e:
            print(time.strftime("%H:%M:%S"), f"not sent: {e}", flush=True)

        time.sleep(max(INTERVAL_SECONDS - (time.monotonic() - started), 1))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
