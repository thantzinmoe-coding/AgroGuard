import os
import signal
import subprocess
import sys
import time
from pathlib import Path

_TRUTHY = {"1", "true", "yes", "on"}


def _is_truthy(value: str | None, *, default: bool = True) -> bool:
    if value is None:
        return default
    return value.strip().lower() in _TRUTHY


def _with_pythonpath(entry: Path) -> dict[str, str]:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{entry}{os.pathsep}{existing}" if existing else str(entry)
    return env


def _terminate_children(children: list[tuple[str, subprocess.Popen[bytes]]]) -> None:
    for _, proc in children:
        if proc.poll() is None:
            proc.terminate()

    deadline = time.monotonic() + 5.0
    for _, proc in children:
        remaining = max(0.0, deadline - time.monotonic())
        if proc.poll() is None:
            try:
                proc.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                proc.kill()


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    backend_dir = repo_root / "backend" / "agroguard"
    backend_src_dir = backend_dir / "src"
    disease_dir = repo_root / "plant_disease_detection"
    disease_src_dir = disease_dir / "src"
    deploy_dir = repo_root / "deploy"

    public_port = os.getenv("PORT", "8080")
    api_port = os.getenv("AGROGUARD_API_PORT", "8000")
    disease_port = os.getenv("DISEASE_API_PORT", "8001")

    if _is_truthy(os.getenv("AGROGUARD_RUN_MIGRATIONS"), default=True):
        print("[supervisor] Running Alembic database migrations...", flush=True)
        migration = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=backend_dir,
            env=_with_pythonpath(backend_src_dir),
            check=False,
        )
        if migration.returncode != 0:
            print(
                f"[supervisor] Alembic migration failed with exit code {migration.returncode}.",
                file=sys.stderr,
                flush=True,
            )
            return migration.returncode

    proxy_env = _with_pythonpath(deploy_dir)
    proxy_env["AGROGUARD_API_INTERNAL_URL"] = f"http://127.0.0.1:{api_port}"
    proxy_env["DISEASE_API_INTERNAL_URL"] = f"http://127.0.0.1:{disease_port}"

    specs: list[tuple[str, list[str], Path, dict[str, str]]] = [
        (
            "agroguard-api",
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                api_port,
                "--proxy-headers",
                "--forwarded-allow-ips=*",
            ],
            backend_dir,
            _with_pythonpath(backend_src_dir),
        ),
        (
            "disease-api",
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                disease_port,
            ],
            disease_dir,
            _with_pythonpath(disease_src_dir),
        ),
        (
            "combined-proxy",
            [
                sys.executable,
                "-m",
                "uvicorn",
                "proxy:app",
                "--host",
                "0.0.0.0",
                "--port",
                public_port,
                "--proxy-headers",
                "--forwarded-allow-ips=*",
            ],
            deploy_dir,
            proxy_env,
        ),
    ]

    children: list[tuple[str, subprocess.Popen[bytes]]] = []
    shutting_down = False

    def _handle_signal(signum: int, _frame: object) -> None:
        nonlocal shutting_down
        if not shutting_down:
            shutting_down = True
            print(f"[supervisor] Received signal {signum}, shutting down...", flush=True)
            _terminate_children(children)

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    try:
        for name, cmd, cwd, env in specs:
            print(f"[supervisor] Starting {name} in {cwd}...", flush=True)
            proc = subprocess.Popen(cmd, cwd=cwd, env=env)
            children.append((name, proc))

        while not shutting_down:
            for name, proc in children:
                code = proc.poll()
                if code is not None:
                    print(
                        f"[supervisor] Process '{name}' exited with code {code}.",
                        file=sys.stderr,
                        flush=True,
                    )
                    _terminate_children(children)
                    return code if code != 0 else 1
            time.sleep(1.0)
    finally:
        _terminate_children(children)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
