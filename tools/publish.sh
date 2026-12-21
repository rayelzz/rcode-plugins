#!/bin/bash
# publish.sh <folder>: its index.json signed (index.signed: the four lines of the signature, then the JSON, one file so the
# two always go together), checked with the key the app has, and the folder put on the "market" branch
set -euo pipefail
umask 077
out=$1
root=$(cd "$(dirname "$0")/.." && pwd)
key=$(mktemp)
trap 'rm -f "$key"' EXIT
printf '%s\n' "$MARKET_MINISIGN_KEY" > "$key"
unset MARKET_MINISIGN_KEY
serial=$(python3 -I -c 'import json, sys; print(int(json.load(open(sys.argv[1]))["serial"]))' "$out/index.json")
minisign -S -s "$key" -m "$out/index.json" -x "$out/index.minisig" -t "rcode-plugins $serial" < /dev/null > /dev/null
rm -f "$key"
minisign -V -q -p "$root/market.pub" -m "$out/index.json" -x "$out/index.minisig"
cat "$out/index.minisig" "$out/index.json" > "$out/index.signed"
[ "$(wc -l < "$out/index.minisig")" -eq 4 ]
rm "$out/index.minisig"
umask 022
chmod -R u=rwX,go=rX "$out"
printf 'What RCode'"'"'s plugin page reads. Made by .github/workflows/publish.yml from the main branch; not edited by hand.\n' > "$out/README.md"
cd "$out"
git init -q -b market
git add -A
git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' commit -qm "index $serial"
# one commit: the packages of an index long gone are not kept in the history
git -c credential.helper= -c "http.https://github.com/.extraheader=AUTHORIZATION: basic $(printf 'x-access-token:%s' "$GH_TOKEN" | base64 -w0)" \
    push -q -f "https://github.com/$GITHUB_REPOSITORY" market
echo "published: serial $serial"
