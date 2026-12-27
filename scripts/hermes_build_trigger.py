#!/usr/bin/env python3
"""Nightly Hermes trigger for the Chess Desktop Flatpak build."""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

PAGES_URL = "https://brent-holden.github.io/chessdesktop-flatpak"
UPSTREAM_API = "https://api.github.com/repos/vocaldll/chess-desktop/releases/latest"
VOLUME = Path("/opt/data/chessdesktop-flatpak")

SSH_BUILD_COMMAND = [
    "ssh",
    "-T",
    "-i",
    "/opt/data/chessdesktop-flatpak/ssh/id_ed25519",
    "-o",
    "IdentitiesOnly=yes",
    "-o",
    "BatchMode=yes",
    "-o",
    "ConnectTimeout=10",
    "-o",
    "StrictHostKeyChecking=yes",
    "-o",
    "UserKnownHostsFile=/opt/data/chessdesktop-flatpak/ssh/known_hosts",
    "brent@192.168.0.11",
]


def fetch(url: str, timeout: int = 60) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "chessdesktop-flatpak-hermes"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def main() -> None:
    release = json.loads(fetch(UPSTREAM_API))
    version = release["tag_name"].removeprefix("v")

    try:
        pages_version = fetch(
            f"{PAGES_URL}/version.txt", timeout=30
        ).decode("utf-8").strip()
    except Exception:
        pages_version = None

    if pages_version == version or (VOLUME / f".published-{version}").is_file():
        return

    build = subprocess.run(
        SSH_BUILD_COMMAND,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=30,
    )
    if build.returncode != 0:
        raise RuntimeError(
            f"could not start host build ({build.returncode}):\n{build.stdout}"
        )

    print(f"Started Chess Desktop {version} Flatpak build on aurora")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Chess Desktop build trigger failed: {error}", file=sys.stderr)
        sys.exit(1)