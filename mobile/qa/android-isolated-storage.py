"""Run one Android QA command against a disposable loopback MinIO server."""

import http.client
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import tempfile
import time


MINIO = Path(__file__).resolve().parents[2] / ".local-dev/bin/minio"
HOST = "127.0.0.1"
interrupted = 0


def interrupt(signum, _frame):
    # Defer exit until both Popen handles are available for cleanup.
    global interrupted
    interrupted = 128 + signum


def stop(process):
    if process is None or process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    finally:
        process.wait()


def ready(port):
    # No proxy, redirects, shared credentials or bucket creation.
    connection = http.client.HTTPConnection(HOST, port, timeout=1)
    try:
        connection.request("GET", "/minio/health/ready")
        return connection.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def run(command, work):
    user = "qa" + secrets.token_hex(8)
    key = secrets.token_hex(20)
    data = work / "data"
    data.mkdir(mode=0o700)
    with socket.socket() as reservation:
        reservation.bind((HOST, 0))
        port = reservation.getsockname()[1]
    server = subprocess.Popen(
        [str(MINIO), "server", "--address", f"{HOST}:{port}", str(data)],
        cwd=work, start_new_session=True, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        env={
            "PATH": os.defpath, "HOME": str(work), "TMPDIR": str(work),
            "MINIO_ROOT_USER": user, "MINIO_ROOT_PASSWORD": key,
            "MINIO_BROWSER": "off", "MINIO_UPDATE": "off",
            "MINIO_CALLHOME_ENABLE": "off", "AWS_EC2_METADATA_DISABLED": "true",
        },
    )
    child = None
    try:
        deadline = time.monotonic() + 40
        while not interrupted:
            if server.poll() is not None or time.monotonic() >= deadline:
                raise SystemExit("MinIO temporar nu a pornit. Proba nu a fost lansată.")
            if (data / ".minio.sys/format.json").is_file() and ready(port):
                break
            time.sleep(0.2)
        if interrupted:
            return interrupted
        if server.poll() is not None:
            raise SystemExit("MinIO temporar s-a oprit înaintea probei.")
        child = subprocess.Popen(command, start_new_session=True, env={
            **os.environ,
            "SARBATO_QA_STORAGE_PORT": str(port),
            "SARBATO_QA_STORAGE_USER": user,
            "SARBATO_QA_STORAGE_KEY": key,
        })
        while not interrupted:
            if server.poll() is not None:
                raise SystemExit("MinIO temporar s-a oprit în timpul probei.")
            try:
                status = child.wait(timeout=0.25)
                return status if status >= 0 else 128 - status
            except subprocess.TimeoutExpired:
                pass
        return interrupted
    finally:
        try:
            stop(child)
        finally:
            stop(server)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Utilizare: python3 -B mobile/qa/android-isolated-storage.py COMANDĂ [arg ...]")
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, interrupt)
    with tempfile.TemporaryDirectory(prefix="sarbato-qa-minio-", dir="/tmp") as directory:
        sys.exit(run(sys.argv[1:], Path(directory)))
