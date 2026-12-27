#!/usr/bin/env python3
"""Build and publish the latest Chess Desktop Flatpak from Hermes.

Runs on aurora as brent, started by the forced-command SSH wrapper. It uses
the repository's existing bump.py and publish-repo.sh, with the signing key
and GitHub token kept on the hermes-data volume.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path("/home/brent/chessdesktop-flatpak")
VOLUME = Path("/opt/nomad/volumes/7d7e8e61-9e7f-7dbf-7eb4-a6aaf4069161/chessdesktop-flatpak")
GNUPGHOME = VOLUME / "gnupg"
TOKEN_FILE = VOLUME / "github-token"
PAGES_URL = "https://brent-holden.github.io/chessdesktop-flatpak"
GITHUB_REPO = "brent-holden/chessdesktop-flatpak"
UPSTREAM_API = "https://api.github.com/repos/vocaldll/chess-desktop/releases/latest"

os.environ["CHESSDESKTOP_GNUPGHOME"] = str(GNUPGHOME)
os.environ["GNUPGHOME"] = str(GNUPGHOME)


def fetch(url: str, token: str | None = None, timeout: int = 120) -> bytes:
    headers = {"User-Agent": "chessdesktop-flatpak-hermes"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def run(command: list[str], cwd: Path | None = None) -> None:
    result = subprocess.run(
        command,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if result.returncode != 0:
        print(result.stdout, file=sys.stderr)
        raise SystemExit(result.returncode)


def auth_url(token: str) -> str:
    return (
        f"https://x-access-token:{urllib.parse.quote(token, safe='')}"
        f"@github.com/{GITHUB_REPO}.git"
    )


def ensure_repo(token: str) -> None:
    if not (REPO / ".git").is_dir():
        run(["git", "clone", "--quiet", auth_url(token), str(REPO)])
        return
    run(["git", "-C", str(REPO), "fetch", "--quiet", "origin"])
    run(["git", "-C", str(REPO), "reset", "--hard", "--quiet", "origin/main"])


def main() -> None:
    token = TOKEN_FILE.read_text().strip()
    if not token:
        raise RuntimeError(f"{TOKEN_FILE} is empty")
    os.environ["GITHUB_TOKEN"] = token

    release = json.loads(fetch(UPSTREAM_API, token))
    version = release["tag_name"].removeprefix("v")
    date = release["published_at"][:10]
    asset_url = next(
        asset["browser_download_url"]
        for asset in release["assets"]
        if asset["name"] == "Chess-Desktop-x86_64.AppImage"
    )

    marker = VOLUME / f".published-{version}"
    if marker.is_file():
        print(json.dumps({"version": version, "published": True, "rebuilt": False}))
        return

    ensure_repo(token)

    appimage = fetch(asset_url)
    sha256 = hashlib.sha256(appimage).hexdigest()

    run(
        ["python3", "scripts/bump.py", version, date, sha256],
        cwd=REPO,
    )
    run(["./publish-repo.sh"], cwd=REPO)

    marker.write_text(json.dumps({"version": version, "sha256": sha256}))

    try:
        run(
            [
                "git",
                "-C",
                str(REPO),
                "add",
                "app.chessdesktop.client.yml",
                "assets/app.chessdesktop.client.metainfo.xml",
            ]
        )
        staged = subprocess.run(
            ["git", "-C", str(REPO), "diff", "--cached", "--quiet"]
        )
        if staged.returncode != 0:
            run(
                [
                    "git",
                    "-C",
                    str(REPO),
                    "-c",
                    "user.name=Chess Desktop Flatpak Builder",
                    "-c",
                    "user.email=chessdesktop-flatpak@localhost",
                    "commit",
                    "-m",
                    f"Package Chess Desktop {version}",
                ]
            )
            run(["git", "-C", str(REPO), "push", "--quiet", auth_url(token), "main"])
    except SystemExit as error:
        print(f"warning: could not push version bump: {error}", file=sys.stderr)

    print(json.dumps({"version": version, "published": True, "rebuilt": True}))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Chess Desktop Flatpak build failed: {error}", file=sys.stderr)
        sys.exit(1)