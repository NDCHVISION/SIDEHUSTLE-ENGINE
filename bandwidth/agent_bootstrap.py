"""
bandwidth/agent_bootstrap.py
Zero-interaction money4band setup.

Reads all credentials from environment variables, populates user-config.json,
assembles docker-compose.yml, and starts all bandwidth-sharing containers.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Credential map: env-var → money4band app key
# ---------------------------------------------------------------------------
APP_CREDENTIALS: dict[str, dict[str, str]] = {
    "honeygain": {
        "email": "M4B_HONEYGAIN_EMAIL",
        "password": "M4B_HONEYGAIN_PASSWORD",
    },
    "earnapp": {
        "uuid": "M4B_EARNAPP_UUID",
    },
    "pawns": {
        "email": "M4B_PAWNS_EMAIL",
        "password": "M4B_PAWNS_PASSWORD",
    },
    "packetstream": {
        "cid": "M4B_PACKETSTREAM_CID",
    },
    "peer2profit": {
        "email": "M4B_PEER2PROFIT_EMAIL",
    },
    "repocket": {
        "email": "M4B_REPOCKET_EMAIL",
        "api_key": "M4B_REPOCKET_APIKEY",
    },
    "traffmonetizer": {
        "token": "M4B_TRAFFMONETIZER_TOKEN",
    },
    "bitping": {
        "email": "M4B_BITPING_EMAIL",
        "password": "M4B_BITPING_PASSWORD",
    },
    "earnfm": {
        "api_key": "M4B_EARNFM_APIKEY",
    },
    "proxyrack": {
        "uuid": "M4B_PROXYRACK_UUID",
    },
}

M4B_REPO_URL = "https://github.com/MRColorR/money4band"
M4B_DIR = Path.home() / "money4band"
DASHBOARD_URL = "http://localhost:8081"


def _run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Run a shell command, streaming output to stdout."""
    return subprocess.run(cmd, cwd=cwd, check=True)


def clone_or_update_repo() -> None:
    """Clone money4band if not present, otherwise pull latest."""
    if M4B_DIR.exists():
        print(f"[bootstrap] Updating money4band at {M4B_DIR} …")
        _run(["git", "pull", "--ff-only"], cwd=M4B_DIR)
    else:
        print(f"[bootstrap] Cloning money4band into {M4B_DIR} …")
        _run(["git", "clone", M4B_REPO_URL, str(M4B_DIR)])


def install_python_deps() -> None:
    """Install money4band Python dependencies."""
    deps = ["colorama", "pyyaml", "requests"]
    print(f"[bootstrap] Installing Python deps: {deps}")
    _run([sys.executable, "-m", "pip", "install", "--quiet"] + deps)


def load_user_config() -> dict[str, Any]:
    """Load the template user-config.json from the money4band repo."""
    template_path = M4B_DIR / "template" / "user-config.json"
    if not template_path.exists():
        # Fallback: check top-level
        template_path = M4B_DIR / "user-config.json"
    if not template_path.exists():
        print("[bootstrap] WARNING: No user-config template found; starting fresh.")
        return {}
    with template_path.open() as fh:
        return json.load(fh)


def populate_credentials(config: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """
    Populate config with credentials read from environment variables.

    Returns the updated config and a list of apps that were skipped due to
    missing credentials.
    """
    skipped: list[str] = []

    for app, fields in APP_CREDENTIALS.items():
        values: dict[str, str] = {}
        missing = False

        for field_key, env_var in fields.items():
            val = os.environ.get(env_var, "").strip()
            if not val:
                missing = True
                break
            values[field_key] = val

        if missing:
            skipped.append(app)
            # Disable the app in config if key exists
            if app in config:
                config[app]["enabled"] = False
            continue

        # Write credentials into config dict
        if app not in config:
            config[app] = {}
        config[app].update(values)
        config[app]["enabled"] = True

    return config, skipped


def save_user_config(config: dict[str, Any]) -> Path:
    """Write populated config to money4band/config/user-config.json."""
    config_dir = M4B_DIR / "config"
    config_dir.mkdir(exist_ok=True)
    dest = config_dir / "user-config.json"
    with dest.open("w") as fh:
        json.dump(config, fh, indent=2)
    print(f"[bootstrap] Saved user-config.json → {dest}")
    return dest


def generate_docker_files() -> None:
    """Call money4band generator to produce docker-compose.yml and .env."""
    generator = M4B_DIR / "generator.py"
    if not generator.exists():
        print("[bootstrap] generator.py not found — skipping docker file generation.")
        return

    # Add money4band to path so its internal imports resolve
    sys.path.insert(0, str(M4B_DIR))
    try:
        import importlib.util

        spec = importlib.util.spec_from_file_location("generator", generator)
        gen_module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        spec.loader.exec_module(gen_module)  # type: ignore[union-attr]

        if hasattr(gen_module, "assemble_docker_compose"):
            print("[bootstrap] Running assemble_docker_compose() …")
            gen_module.assemble_docker_compose()
        if hasattr(gen_module, "generate_env_file"):
            print("[bootstrap] Running generate_env_file() …")
            gen_module.generate_env_file()
    except Exception as exc:  # noqa: BLE001
        print(f"[bootstrap] WARNING: generator.py execution failed: {exc}")
        print("[bootstrap] Continuing — docker-compose.yml may need manual review.")
    finally:
        sys.path.pop(0)


def start_containers() -> None:
    """Run docker compose up in detached mode."""
    print("[bootstrap] Starting docker containers …")
    _run(["docker", "compose", "up", "-d", "--remove-orphans"], cwd=M4B_DIR)


def main() -> None:
    """Entry point: full zero-interaction money4band bootstrap."""
    print("=" * 60)
    print("  NDCH SIDEHUSTLE ENGINE — Bandwidth Bootstrap")
    print("=" * 60)

    clone_or_update_repo()
    install_python_deps()

    config = load_user_config()
    config, skipped = populate_credentials(config)
    save_user_config(config)

    if skipped:
        print(f"[bootstrap] Skipped apps (missing credentials): {', '.join(skipped)}")

    generate_docker_files()
    start_containers()

    print()
    print("✅ Bandwidth stack is running!")
    print(f"   Dashboard: {DASHBOARD_URL}")
    print()
    enabled_apps = [a for a in APP_CREDENTIALS if a not in skipped]
    print(f"   Active apps: {', '.join(enabled_apps) if enabled_apps else 'none'}")


if __name__ == "__main__":
    main()
