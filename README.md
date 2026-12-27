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

A scheduled Hermes job checks upstream nightly. When Chess Desktop publishes
a new AppImage release it:

1. Downloads it and pins the new `sha256` in the manifest (`scripts/bump.py`)
2. Builds the Flatpak with distro `flatpak-builder` against the Freedesktop
   26.08 runtimes on the maintainer's own host
3. Signs it with the dedicated repository key and publishes to the `gh-pages`
   repository
4. Commits the version bump back to `main`
5. Announces the `.flatpakref` URL through Hermes

Installed Flatpaks pick it up through `flatpak update`. Nothing to do by hand.

The Hermes jobs live in `hermes/cron-job.json`:

- `chessdesktop-flatpak-build` runs `scripts/hermes_build_trigger.py` nightly.
  It starts `scripts/hermes_build.py` on the host through a forced-command
  SSH key. The build runs in the background because Hermes cron jobs have a
  three-minute limit.
- `chessdesktop-flatpak-publish` runs `scripts/hermes_publish.py` every 15
  minutes. It stays silent until GitHub Pages serves the new version, then
  announces the `.flatpakref` once.

The signing key is the same dedicated key used by `publish-repo.sh`. It lives
on the Hermes data volume at `chessdesktop-flatpak/gnupg`. **Back that GnuPG
home up**; without it clients will not trust future updates.

The old [GitHub Actions workflow](.github/workflows/publish.yml) is now
manual-only so it cannot race the Hermes publisher. It remains available as
a fallback from the Actions tab.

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
