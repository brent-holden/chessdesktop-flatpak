# chessdesktop-flatpak

Unofficial Flatpak packaging of [Chess Desktop](https://chessdesktop.app)
([`vocaldll/chess-desktop`](https://github.com/vocaldll/chess-desktop)), a
desktop client for Chess.com and Lichess.

**The point of this repository**: take the AppImage that Chess Desktop hosts on
its [GitHub releases page](https://github.com/vocaldll/chess-desktop/releases)
and turn it into a Flatpak. The manifest pins the official release artifact by
checksum and unpacks it — it never rebuilds the app and never executes
anything from the download at build time.

Not affiliated with Chess.com, Lichess, or the Chess Desktop project.

## Install

```sh
flatpak install --user https://brent-holden.github.io/chessdesktop-flatpak/chess-desktop.flatpakref
```

Then launch **Chess Desktop** from your app grid, or:

```sh
flatpak run app.chessdesktop.client
```

Updates arrive through `flatpak update` / your software center like any other
Flatpak. App data (logins, settings) lives in
`~/.var/app/app.chessdesktop.client/`.

## Build from source manifest

```sh
flatpak-builder --force-clean --repo=repo build app.chessdesktop.client.yml
flatpak --user remote-add --if-not-exists chess-desktop-local repo
flatpak --user install chess-desktop-local app.chessdesktop.client
```

Requires `org.freedesktop.Sdk//26.08` and the host `flatpak-builder`.

## Automatic updates

A scheduled [GitHub Actions workflow](.github/workflows/publish.yml) checks
upstream daily. When Chess Desktop publishes a new AppImage release it:

1. Downloads it and pins the new `sha256` in the manifest (`scripts/bump.py`)
2. Builds the Flatpak with distro `flatpak-builder` against the Freedesktop
   26.08 runtimes (the same manifest and build steps used locally)
3. Signs it with the `SIGNING_KEY` repo secret and publishes to the `gh-pages`
   repository
4. Commits the version bump back to `main`

Installed Flatpaks pick it up through `flatpak update`. Nothing to do by hand.

Notes:

- The `SIGNING_KEY` secret holds the armored private key from
  `~/.local/share/chessdesktop-flatpak-release/gnupg` — the same key the
  local `publish-repo.sh` uses. **Back that GnuPG home up**; without it the
  secret is the only copy.
- Runs with no new upstream release are a no-op. GitHub disables scheduled
  workflows after 60 days of repository inactivity; if that happens, run the
  workflow manually from the Actions tab (the **force** input rebuilds and
  republishes even without a new upstream release).
- `publish-repo.sh` remains for local manual publishing, with identical
  output.

## Publish manually

```sh
./publish-repo.sh
```

Builds the Flatpak, signs it with the dedicated GPG key in
`~/.local/share/chessdesktop-flatpak-release/gnupg` (override with
`CHESSDESKTOP_GNUPGHOME`), adds it to the OSTree repository, and force-pushes
the `gh-pages` branch to https://brent-holden.github.io/chessdesktop-flatpak.

## Updating to a new Chess Desktop version by hand

Normally the workflow handles this. Manually:

1. Download the new AppImage from the
   [releases page](https://github.com/vocaldll/chess-desktop/releases) and
   run `sha256sum` on it.
2. `scripts/bump.py <version> <YYYY-MM-DD> <sha256>` — updates the manifest
   and metainfo.
3. Run `./publish-repo.sh`.

## How the packaging works

An AppImage is an ELF binary (the AppImage runtime) with a SquashFS filesystem
appended. The build:

1. Computes the exact end of the ELF from its header (the naive
   scan-for-magic-bytes approach gives a **false offset** — `hsqs` bytes can
   appear inside the ELF), cuts the SquashFS payload off with `tail`, and
   unpacks it with `unsquashfs` (built as a manifest module since the
   Freedesktop SDK ships no squashfs tools).
2. Installs the unpacked tree under `/app/chess-desktop` and wraps it in a
   launcher that runs the upstream binary with `--no-sandbox`, mirroring
   upstream's own AppRun fallback for systems without unprivileged user
   namespaces (Chromium's sandbox cannot run inside a Flatpak). The Flatpak
   sandbox is the security boundary. The launcher also adds the bundled
   `usr/lib` to `LD_LIBRARY_PATH`, exactly like upstream's AppRun.
3. Ships its own desktop file, icon, and AppStream metainfo (Flathub-style),
   plus the bundled Electron/Chromium licenses under
   `/app/share/licenses/chess-desktop`.

Auto-updates are intentionally inert: upstream's updater only activates on
Linux when `APPIMAGE` is set, which it never is inside a Flatpak. New Chess
Desktop versions ship as new Flatpak builds from this repo instead.

## Sandbox permissions

| Permission | Why |
| --- | --- |
| `network` | Chess.com, Lichess, Sentry crash reports |
| `wayland`, `fallback-x11`, `share=ipc` | Windowing |
| `pulseaudio` | Sound |
| `dri` | GPU acceleration |
| `talk: org.freedesktop.Notifications` | Desktop notifications |
| `talk: org.kde.StatusNotifierWatcher` | Tray icon |
| `talk: org.freedesktop.ScreenSaver`, `org.gnome.SessionManager` | Keep-awake during games |
| `xdg-run/app/com.discordapp.Discord`, `xdg-run/discord-ipc-*` | Discord Rich Presence (the app probes both native and Flatpak Discord sockets) |
