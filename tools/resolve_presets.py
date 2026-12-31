"""Resolve this repo's presets with real Renovate, as the hosted app does for every consumer.

renovate-config-validator checks each file's shape but never fetches an `extends`, so a preset
name GitHub cannot serve (e.g. `:project` when the file is `project.json5`) passes it and only
fails later, in every consuming repo. This runs the pinned Renovate CLI (`--platform=local`, dry
run) in a throwaway repo whose config extends both presets at the commit under test, and fails on
any warning, error or nested preset read from a different ref. Needs network and a scoped `GH_TOKEN`.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from owner import OWNER

RENOVATE = "renovate@44.257.5"
PRESETS = ("default.json5", "project.json5")
WARN = 40  # bunyan level
RESOLVED = "Resolved shallow config, without merging internal presets"


def ref() -> str:
    """The commit under test when GitHub has it (CI, a pushed branch), else main."""
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    pushed = subprocess.run(
        ["git", "branch", "-r", "--contains", head],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if os.environ.get("CI") or pushed:
        return head
    print("resolve-presets: HEAD is not on GitHub yet, resolving main", file=sys.stderr)
    return "main"


def token() -> str:
    found = os.environ.get("GH_TOKEN")
    if not found:
        sys.exit("resolve-presets: run under the App wrapper or provide CI's GH_TOKEN")
    return found


def shim_env() -> dict[str, str]:
    """Preserve the App wrapper's Git shim. Only its executable path goes to Git children."""
    executable = os.environ.get("APP_TOKEN_REAL_GIT")
    if not executable:
        return {}
    return {"RENOVATE_CUSTOM_ENV_VARIABLES": json.dumps({"APP_TOKEN_REAL_GIT": executable})}


def npx(*command: str) -> list[str]:
    """`command` with the pinned Renovate on its PATH, under project.mk's pinned Node (NPX)."""
    return [
        *os.environ.get("NPX", "npx --yes").split(),
        "--package",
        RENOVATE,
        "--",
        *command,
    ]


def extends(owner: str, at: str) -> list[str]:
    """The `extends` a consumer writes for every preset, at one commit (tools/owner.py's OWNER)."""
    suffix = f"#{at}" if at else ""
    return [f"github>{owner}/config-renovate:{preset}{suffix}" for preset in PRESETS]


def resolve(at: str) -> None:
    """Resolve both direct coordinates. A pinned project must also read its nested preset at that ref."""
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        (repo / "renovate.json").write_text(json.dumps({"extends": extends(OWNER, at)}))
        # Give --platform=local a real branch and commit to inspect.
        subprocess.run(["git", "init", "--quiet", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "renovate.json"], check=True)
        subprocess.run(
            [
                "git", "-C", str(repo), "-c", "user.name=ci", "-c", "user.email=ci@localhost",
                "commit", "--quiet", "-m", "presets",
            ],
            check=True,
        )
        github = token()
        result = subprocess.run(
            npx("renovate", "--platform=local", "--dry-run=extract"),
            cwd=repo,
            env={
                **os.environ,
                **shim_env(),
                "RENOVATE_TOKEN": github,  # fetches the presets
                "GITHUB_COM_TOKEN": github,  # github.com lookups, which local mode has no token for
                "LOG_FORMAT": "json",
                "LOG_LEVEL": "debug",
            },
            capture_output=True,
            text=True,
            check=False,
        )
    # These logs can include credentials and private configuration. Report only the failure category.
    if result.returncode:
        sys.exit(f"resolve-presets: Renovate exited {result.returncode}")
    visited: set[str] = set()
    for line in result.stdout.splitlines():
        if not line.startswith("{"):
            continue
        record = json.loads(line)
        if not isinstance(record, dict) or not isinstance(record.get("level"), int):
            sys.exit("resolve-presets: invalid Renovate diagnostic")
        if record["level"] >= WARN:
            sys.exit(f"resolve-presets: Renovate warning or error at {at or 'main'}")
        if record.get("msg") == RESOLVED:
            presets = record.get("visitedPresets")
            if not isinstance(presets, dict) or not isinstance(presets.get("merged"), list):
                sys.exit("resolve-presets: missing resolved preset list")
            for name in presets["merged"]:
                if not isinstance(name, str):
                    sys.exit("resolve-presets: invalid preset name")
                visited.add(name)
    expected = set(extends(OWNER, at))
    if at:
        expected.add(f"github>{OWNER}/config-renovate//default.json5#{at}")
    elif f"github>{OWNER}/config-renovate//default.json5" in visited:
        # After rollout the unpinned nested preset uses a relative name as well.
        expected.add(f"github>{OWNER}/config-renovate//default.json5")
    if visited != expected:
        sys.exit(f"resolve-presets: wrong preset set or revision at {at or 'main'}")
    print(f"resolve-presets: {', '.join(PRESETS)} resolve at {at or 'main'}")


def main() -> int:
    resolve("")
    resolve(ref())
    return 0


if __name__ == "__main__":
    sys.exit(main())
