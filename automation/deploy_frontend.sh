#!/usr/bin/env bash
# Build the frontend from a pushed commit and switch stock.quanganh.org to it.
# Usage: deploy_frontend.sh [--if-changed] [git-ref]   (default ref: origin/main)
# Uncommitted work in this checkout is never published.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WEB_DIR="/var/www/valuation-web"
SERVICE="valuation-web.service"
CHECK_PORT=3199
KEEP_RELEASES=3
STATIC_DAYS=30

exec 9>"/run/lock/valuation-web-deploy.lock"
flock -n 9 || { echo "Another deployment is running; skipping."; exit 0; }

IF_CHANGED=0
if [[ "${1:-}" == "--if-changed" ]]; then IF_CHANGED=1; shift; fi
REF="${1:-origin/main}"

cd "$ROOT_DIR"
git fetch --quiet origin main
SHA="$(git rev-parse --verify "$REF^{commit}")"
# The tree id only changes when frontend files do, so backend commits do not rebuild.
TREE="$(git rev-parse "$SHA:frontend-next")"
mkdir -p "$WEB_DIR/releases" "$WEB_DIR/static"

if (( IF_CHANGED )); then
    [[ "$(cat "$WEB_DIR/current/.tree" 2>/dev/null)" == "$TREE" ]] && exit 0
    # Do not rebuild a commit that already failed; run the script by hand to retry.
    [[ "$(cat "$WEB_DIR/failed-tree" 2>/dev/null)" == "$TREE" ]] && exit 0
fi

RELEASE="$WEB_DIR/releases/$(date +%Y%m%d-%H%M%S)-${SHA:0:7}"
PREVIOUS="$(readlink -f "$WEB_DIR/current" 2>/dev/null || true)"
CHECK_PID=""
finish() {
    local status=$?
    [[ -n "$CHECK_PID" ]] && kill "$CHECK_PID" 2>/dev/null || true
    if (( status != 0 )); then
        echo "Deployment of $SHA failed; the site keeps its current version."
        echo "$TREE" >"$WEB_DIR/failed-tree"
        [[ "$(readlink -f "$WEB_DIR/current" 2>/dev/null)" == "$RELEASE" ]] || rm -rf "$RELEASE"
    fi
}
trap finish EXIT

echo "Building $SHA"
mkdir "$RELEASE"
git archive "$SHA:frontend-next" | tar -x -C "$RELEASE"
echo "$TREE" >"$RELEASE/.tree"
cd "$RELEASE"

# Hard-link unchanged dependencies instead of downloading them again.
if [[ -n "$PREVIOUS" ]] && cmp -s package-lock.json "$PREVIOUS/package-lock.json" \
    && diff -rq vendor "$PREVIOUS/vendor" >/dev/null; then
    cp -al "$PREVIOUS/node_modules" node_modules
else
    npm ci --no-audit --no-fund
fi

set -a
source "$ROOT_DIR/automation/systemd/valuation-web.env"
set +a
npx next build

# Try the build on a spare port before visitors see it.
node node_modules/next/dist/bin/next start -H 127.0.0.1 -p "$CHECK_PORT" &
CHECK_PID=$!
for _ in $(seq 20); do
    curl -fsS -o /dev/null "http://127.0.0.1:$CHECK_PORT/vi/about" 2>/dev/null && break
    sleep 1
done
kill -0 "$CHECK_PID"
for path in /vi /en/screener /cn/stock/VCB /ticker_data.json; do
    curl -fsS -m 30 -o /dev/null "http://127.0.0.1:$CHECK_PORT$path"
done
kill "$CHECK_PID"; wait "$CHECK_PID" 2>/dev/null || true
CHECK_PID=""

# Tabs opened before this release still ask for the old hashed files.
rsync -a .next/static/ "$WEB_DIR/static/"
find "$WEB_DIR/static" -type f -mtime +"$STATIC_DAYS" -delete
chown -R www-data:www-data .next

switch_to() {
    ln -sfn "$1" "$WEB_DIR/current.new"
    mv -T "$WEB_DIR/current.new" "$WEB_DIR/current"
    systemctl restart "$SERVICE"
    for _ in $(seq 20); do
        curl -fsS -o /dev/null http://127.0.0.1:3100/vi/about 2>/dev/null && return 0
        sleep 1
    done
    return 1
}
if ! switch_to "$RELEASE"; then
    [[ -n "$PREVIOUS" ]] && switch_to "$PREVIOUS"
    exit 1
fi
rm -f "$WEB_DIR/failed-tree"

ls -1d "$WEB_DIR"/releases/*/ | sort -r | tail -n +$((KEEP_RELEASES + 1)) | while read -r old; do
    [[ "$(readlink -f "$old")" == "$RELEASE" ]] || rm -rf "$old"
done
echo "Live: $SHA"
