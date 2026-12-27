#!/usr/bin/env python3
"""Announce a newly published Chess Desktop Flatpak repository."""

from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

PAGES_URL = "https://brent-holden.github.io/chessdesktop-flatpak"
UPSTREAM_API = "https://api.github.com/repos/vocaldll/chess-desktop/releases/latest"
VOLUME = Path("/opt/data/chessdesktop-flatpak")


def fetch(url: str, timeout: int = 30) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "chessdesktop-flatpak-hermes"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def main() -> None:
    release = json.loads(fetch(UPSTREAM_API))
    version = release["tag_name"].removeprefix("v")
    notified = VOLUME / f".notified-{version}"
    if notified.is_file():
        return

    try:
        pages_version = fetch(
            f"{PAGES_URL}/version.txt", timeout=30
        ).decode("utf-8").strip()
    except Exception:
        return
    if pages_version != version:
        return

    notified.write_text(f"{version}\n")
    print(
        f"Chess Desktop {version} Flatpak published: "
        f"{PAGES_URL}/chess-desktop.flatpakref"
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Chess Desktop publish check failed: {error}", file=sys.stderr)
        sys.exit(1)