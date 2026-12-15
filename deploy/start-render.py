"""Fail closed, migrate the dedicated demo DB, and supervise both servers."""
import os
import signal
import subprocess
import sys
import time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def neon_url(value):
    url = urlsplit(value)
    host = url.hostname or ""
    if (
        url.scheme not in {"postgresql", "postgresql+psycopg"}
        or not host.endswith(".neon.tech")
        or "-pooler." in host
        or not url.username
        or not url.password
        or url.path in {"", "/"}
    ):
        raise ValueError("Use a direct Neon PostgreSQL URL for this demo.")
    query = dict(parse_qsl(url.query))
    # Require server identity verification and use the container's trusted CA store.
    query.update(
        sslmode="verify-full",
        sslrootcert="/etc/ssl/certs/ca-certificates.crt",
        connect_timeout="8",
    )
    return urlunsplit(
        ("postgresql+psycopg", url.netloc, url.path, urlencode(query), "")
    )


def main():
    if len(os.environ.get("ANALYST_KEY", "")) < 32:
        raise SystemExit("Set a strong ANALYST_KEY in Render.")
    try:
        os.environ["DATABASE_URL"] = neon_url(os.environ.get("DATABASE_URL", ""))
    except ValueError:
        raise SystemExit("Set DATABASE_URL to a direct Neon PostgreSQL URL.") from None

    processes = []
    running = True

    def stop(*_):
        nonlocal running
        running = False
        for process in processes:
            if process.poll() is None:
                process.terminate()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        migration = subprocess.Popen(
            ["alembic", "upgrade", "head"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        processes.append(migration)
        if migration.wait(timeout=90) != 0:
            if running:
                print("Database migration failed; check the Neon connection and permissions.", file=sys.stderr)
            return 1
        if not running:
            return 0
        if os.getenv("SPARKOV_V2_PARTS"):
            installer = subprocess.Popen([sys.executable, "-m", "fraudshield.sparkov_bundle"])
            processes.append(installer)
            if installer.wait(timeout=60) != 0:
                return 1
            processes.remove(installer)
        processes.append(
            subprocess.Popen(
                ["uvicorn", "fraudshield.api:app", "--host", "127.0.0.1",
                 "--port", "8100", "--limit-concurrency", "80", "--no-access-log"]
            )
        )
        processes.append(subprocess.Popen(["node", "web/server.js"]))
        while running and all(p.poll() is None for p in processes[1:]):
            time.sleep(0.25)
        return int(running)
    except subprocess.TimeoutExpired:
        print("Database migration timed out.", file=sys.stderr)
        return 1
    finally:
        stop()
        deadline = time.monotonic() + 8
        for process in processes:
            try:
                process.wait(timeout=max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    sys.exit(main())
