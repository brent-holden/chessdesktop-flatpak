#!/usr/bin/env bash
# Publishes Chess Desktop to its own Flatpak repository on GitHub Pages
# (https://brent-holden.github.io/chessdesktop-flatpak/), so installs update
# with `flatpak update` and GNOME Software.
#
#   ./publish-repo.sh     build, sign, add to the repository, push gh-pages
#
# The repository is an OSTree repo on the orphan branch gh-pages, replaced
# (force-pushed) as a single commit each time so old builds don't pile up
# in git; the last three builds stay in the repo itself.
#
# Signing key: a dedicated, passphrase-less GPG key in
# ~/.local/share/chessdesktop-flatpak-release/gnupg (override with
# CHESSDESKTOP_GNUPGHOME). Installs only accept updates signed with it:
# back that directory up.
#
# The Flatpak wraps the AppImage that Chess Desktop hosts on its GitHub
# releases page; see app.chessdesktop.client.yml.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$here"

APP=app.chessdesktop.client
NAME="Chess Desktop"
URL=https://brent-holden.github.io/chessdesktop-flatpak
HOMEPAGE=https://github.com/brent-holden/chessdesktop-flatpak
if [ -n "${GITHUB_TOKEN:-}" ]; then
    origin="https://x-access-token:${GITHUB_TOKEN}@github.com/brent-holden/chessdesktop-flatpak.git"
else
    origin="$(git remote get-url origin)"
fi
export GNUPGHOME="${CHESSDESKTOP_GNUPGHOME:-$HOME/.local/share/chessdesktop-flatpak-release/gnupg}"
KEY=$(gpg --list-secret-keys --with-colons 2>/dev/null | awk -F: '/^fpr/{print $10; exit}')
[ -n "$KEY" ] || { echo "no signing key in $GNUPGHOME" >&2; exit 1; }
state=.flatpak-builder

echo "==> Building"
# The build host has no fusermount (only fusermount3), so flatpak-builder's
# FUSE-based rofiles helper cannot start; use its non-FUSE fallback.
flatpak-builder --user --force-clean --disable-rofiles-fuse \
    --state-dir="$state" --repo="$state/repo" "$state/build" "$APP.yml"
VERSION=$(grep -o '<release version="[^"]*"' "$state/build/files/share/metainfo/$APP.metainfo.xml" | head -1 | cut -d'"' -f2)

PAGES=$state/pages
if [ ! -d "$PAGES/.git" ]; then
    rm -rf "$PAGES"
    if git ls-remote --exit-code "$origin" gh-pages >/dev/null 2>&1; then
        git clone --quiet --branch gh-pages --single-branch --depth 1 "$origin" "$PAGES"
    else
        mkdir -p "$PAGES" && git -C "$PAGES" init --quiet -b gh-pages
        git -C "$PAGES" remote add origin "$origin"
    fi
fi
git -C "$PAGES" config user.name "${GIT_AUTHOR_NAME:-Chess Desktop Flatpak Builder}"
git -C "$PAGES" config user.email "${GIT_AUTHOR_EMAIL:-chessdesktop-flatpak@localhost}"
[ -d "$PAGES/repo" ] || ostree init --mode=archive-z2 --repo="$PAGES/repo"
# git cannot store empty directories, so a fresh clone of gh-pages is missing
# OSTree's standard empty dirs; recreate them (needed when .flatpak-builder/pages
# does not persist between runs, e.g. CI).
mkdir -p "$PAGES/repo/refs/remotes" "$PAGES/repo/refs/mirrors" \
    "$PAGES/repo/tmp" "$PAGES/repo/extensions"

echo "==> Adding $APP ${VERSION:-?} to the repository"
flatpak build-commit-from --gpg-sign="$KEY" --src-repo="$state/repo" \
    --subject="$NAME ${VERSION:-build}" "$PAGES/repo" "app/$APP/x86_64/master"
flatpak build-update-repo --gpg-sign="$KEY" --generate-static-deltas --prune --prune-depth=3 \
    --title="$NAME" --homepage="$HOMEPAGE" --default-branch=master "$PAGES/repo"

KEYDATA=$(gpg --export "$KEY" | base64 -w0)
cat > "$PAGES/chess-desktop.flatpakrepo" <<REPO
[Flatpak Repo]
Title=$NAME
Url=$URL/repo/
Homepage=$HOMEPAGE
Comment=Flatpak packaging of Chess Desktop, the Chess.com and Lichess desktop client
DefaultBranch=master
GPGKey=$KEYDATA
REPO
cat > "$PAGES/chess-desktop.flatpakref" <<REF
[Flatpak Ref]
Name=$APP
Branch=master
Title=$NAME
Url=$URL/repo/
SuggestRemoteName=chess-desktop
Homepage=$HOMEPAGE
RuntimeRepo=https://dl.flathub.org/repo/flathub.flatpakrepo
IsRuntime=false
GPGKey=$KEYDATA
REF
cat > "$PAGES/index.html" <<HTML
<!doctype html>
<meta charset="utf-8">
<title>Chess Desktop Flatpak repository</title>
<h1>Chess Desktop Flatpak repository</h1>
<p>Install Chess Desktop ${VERSION} and get updates through <code>flatpak update</code> or GNOME Software:</p>
<pre>flatpak install --user $URL/chess-desktop.flatpakref</pre>
<p>See the <a href="$HOMEPAGE">README</a>.</p>
HTML
touch "$PAGES/.nojekyll"
printf '%s\n' "$VERSION" > "$PAGES/version.txt"

echo "==> Pushing gh-pages"
git -C "$PAGES" checkout --quiet --orphan gh-pages-new
git -C "$PAGES" add -A
git -C "$PAGES" commit --quiet -m "Flatpak repository: $NAME ${VERSION:-build}"
git -C "$PAGES" branch --quiet -M gh-pages
git -C "$PAGES" push --quiet --force origin gh-pages
echo "Published ${VERSION:-build} to $URL/repo/"
