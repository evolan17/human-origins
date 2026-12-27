"""Host-side Compose health checks and bounded worker scaling. No Docker socket in the app."""

import argparse
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ["docker", "compose", "-f", "compose.yaml"]
SERVICES = {
    "api",
    "reader",
    "postgres",
    "rabbitmq",
    "redis",
    "nginx",
    "agent-worker",
    "outbox-relay",
    "web",
}


def compose(*args):
    return subprocess.run(
        [*BASE, *args],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=260,
    ).stdout.strip()


def desired(workers, ready, unacked, idle, limit):
    if ready > 0 and workers < limit:
        return min(limit, workers + max(1, (ready + 2) // 3))
    if workers > 1 and idle >= 10 and not (ready or unacked):
        return workers - 1
    return max(workers, 1)


def snapshot():
    services = [
        json.loads(line) for line in compose("ps", "--format", "json").splitlines()
    ]
    live = [
        x["Service"]
        for x in services
        if x["State"] == "running" and x["Health"] in ("", "healthy")
    ]
    unhealthy = sorted(SERVICES - set(live))
    workers = sum(x["Service"] == "agent-worker" for x in services)
    if workers > live.count("agent-worker") and "agent-worker" not in unhealthy:
        unhealthy.append("agent-worker")
    queues = compose(
        "exec",
        "-T",
        "rabbitmq",
        "rabbitmqctl",
        "list_queues",
        "--quiet",
        "name",
        "messages_ready",
        "messages_unacknowledged",
    )
    counts = next(
        (
            [int(n) for n in line.split()[1:]]
            for line in queues.splitlines()
            if line.split()[:1] == ["agent"]
        ),
        [0, 0],
    )
    return {
        "unhealthy": unhealthy,
        "workers": workers,
        "queued": counts[0],
        "busy": counts[1],
    }


def publish(report):
    print(json.dumps(report), flush=True)
    url = os.getenv("ORIGINS_ALERT_WEBHOOK", "")
    if not url.startswith("https://"):
        return
    request = urllib.request.Request(
        url,
        data=json.dumps(report).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=8) as response:
        response.read(100)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--production", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--limit", type=int, choices=range(1, 17), default=4)
    opts = parser.parse_args()
    if opts.production:
        BASE.extend(["-f", "infra/production.yaml"])
    if opts.apply and not opts.production:
        parser.error("--apply requires --production")
    idle = 0
    previous = None
    last = 0
    while True:
        try:
            report = snapshot()
            idle = idle + 1 if not report["queued"] and not report["busy"] else 0
            target = desired(
                report["workers"], report["queued"], report["busy"], idle, opts.limit
            )
            report["target"] = target
            if opts.apply and not report["unhealthy"] and target != report["workers"]:
                compose(
                    "up",
                    "-d",
                    "--no-deps",
                    "--no-recreate",
                    "--scale",
                    f"agent-worker={target}",
                    "agent-worker",
                )
                idle = 0
                report["applied"] = True
            alert = bool(report["unhealthy"] or report["queued"] >= opts.limit * 3)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError, IndexError):
            report = {"unhealthy": ["probe"]}
            alert = True
        report["alert"] = alert
        if (alert and (not previous or time.monotonic() - last >= 600)) or (
            previous and not alert
        ):
            try:
                publish(report)
                last = time.monotonic()
            except (ValueError, OSError):
                print("alert delivery failed", flush=True)
                last = 0
        else:
            print(json.dumps(report), flush=True)
        previous = alert
        if not opts.watch:
            return int(alert)
        time.sleep(30)


if __name__ == "__main__":
    raise SystemExit(main())
