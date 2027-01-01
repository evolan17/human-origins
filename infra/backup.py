"""Create private PostgreSQL snapshots. Restore drills only touch a new, random database."""

import argparse
import os
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def snapshot(compose, folder, verify=True):
    def pg(*args, **kw):
        return subprocess.run(
            [*compose, "exec", "-T", "postgres", *args], cwd=ROOT, check=True, **kw
        )

    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:12]
    destination = folder / ("origins-" + stamp + ".dump")
    staging = destination.with_suffix(".partial")
    with open(
        staging, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)
    ) as out:
        pg("pg_dump", "-U", "origins", "-Fc", "--no-owner", "-d", "origins", stdout=out)
        out.flush()
        os.fsync(out.fileno())
    with staging.open("rb") as src:
        pg("pg_restore", "--list", stdin=src, stdout=subprocess.DEVNULL)
    if verify:
        target = "drill_" + uuid4().hex
        pg("createdb", "-U", "origins", "-T", "template0", target)
        try:
            with staging.open("rb") as src:
                pg(
                    "pg_restore",
                    "-U",
                    "origins",
                    "--no-owner",
                    "--exit-on-error",
                    "-d",
                    target,
                    stdin=src,
                )
            pg(
                "psql",
                "-U",
                "origins",
                "-d",
                target,
                "-v",
                "ON_ERROR_STOP=1",
                "-Atc",
                "SELECT version_num,(SELECT count(*) FROM persons),(SELECT count(*) FROM claims) FROM alembic_version;",
            )
        finally:
            pg("dropdb", "-U", "origins", target)
    staging.rename(destination)
    print(destination, flush=True)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=ROOT / ".local" / "backups")
    parser.add_argument("--watch-hours", type=int, default=0)
    parser.add_argument("--skip-restore", action="store_true")
    stack = parser.add_mutually_exclusive_group()
    stack.add_argument("--qa", action="store_true")
    stack.add_argument("--production", action="store_true")
    args = parser.parse_args()
    if args.watch_hours < 0:
        parser.error("watch-hours must be nonnegative")
    cmd = ["docker", "compose"]
    if args.qa:
        cmd += ["-p", "origins-qa", "-f", "compose.yaml", "-f", "infra/acceptance.yaml"]
    if args.production:
        cmd += ["-f", "compose.yaml", "-f", "infra/production.yaml"]
    while True:
        snapshot(
            cmd,
            args.folder
            / ("qa" if args.qa else "production" if args.production else "local"),
            not args.skip_restore,
        )
        if not args.watch_hours:
            break
        time.sleep(3600 * args.watch_hours)


if __name__ == "__main__":
    main()
