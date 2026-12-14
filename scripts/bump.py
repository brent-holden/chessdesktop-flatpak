#!/usr/bin/env python3
"""Pin a new Chess Desktop release in the Flatpak manifest and metainfo.

Usage: bump.py <version> <date> <sha256> [manifest] [metainfo]

<version>  upstream version without the leading 'v' (e.g. 0.8.5)
<date>     release date, YYYY-MM-DD
<sha256>   checksum of Chess-Desktop-x86_64.AppImage

The AppImage download URL is derived from the upstream release page layout
(github.com/vocaldll/chess-desktop/releases/download/v<version>/...), matching
the pattern already pinned in the manifest.
"""

from __future__ import annotations

import re
import sys

APPIMAGE_URL = (
    "https://github.com/vocaldll/chess-desktop/releases/download"
    "/v{version}/Chess-Desktop-x86_64.AppImage"
)


def die(message: str) -> None:
    print(f"bump.py: {message}", file=sys.stderr)
    raise SystemExit(1)


def main() -> None:
    if len(sys.argv) not in (4, 6):
        die(f"usage: {sys.argv[0]} <version> <date> <sha256> [manifest] [metainfo]")

    version, date, sha = sys.argv[1:4]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+.*", version):
        die(f"unusual version: {version!r}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        die(f"unusual date: {date!r}")
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        die(f"unusual sha256: {sha!r}")

    manifest_path = sys.argv[4] if len(sys.argv) == 6 else "app.chessdesktop.client.yml"
    metainfo_path = (
        sys.argv[5] if len(sys.argv) == 6 else "assets/app.chessdesktop.client.metainfo.xml"
    )

    url = APPIMAGE_URL.format(version=version)

    manifest = open(manifest_path).read()
    pattern = r"url: [^\n]*Chess-Desktop-x86_64\.AppImage\n(\s*)sha256: [0-9a-f]{64}"
    replacement = f"url: {url}\n\\g<1>sha256: {sha}"
    manifest, count = re.subn(pattern, replacement, manifest, count=1)
    if count != 1:
        die("could not find the AppImage url/sha256 pair in the manifest")
    if manifest.count(sha) != 1:
        die("checksum appears more than once; refusing to patch")
    open(manifest_path, "w").write(manifest)

    metainfo = open(metainfo_path).read()
    metainfo, count = re.subn(
        r'<release version="[^"]*" date="[^"]*">',
        f'<release version="{version}" date="{date}">',
        metainfo,
        count=1,
    )
    if count != 1:
        die("could not find the release entry in the metainfo")
    open(metainfo_path, "w").write(metainfo)

    print(f"Pinned Chess Desktop {version} ({date}), sha256 {sha[:12]}…")


if __name__ == "__main__":
    main()
