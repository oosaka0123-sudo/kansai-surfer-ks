#!/usr/bin/env bash
set -euo pipefail
W="$RUNNER_TEMP/futami-release"
A="futami-overlay/assets/futami-overlay"
test -n "$FTP_USER" && test -n "$FTP_PASS"
export LFTP_PASSWORD="$FTP_PASS"
encoded=$(node -e 'process.stdout.write([...Buffer.from(process.env.FTP_USER,"utf8")].map(b=>"%"+b.toString(16).padStart(2,"0")).join(""))')
echo "::add-mask::$encoded"
opts='set cmd:fail-exit true; set ftp:ssl-force true; set ftp:ssl-protect-data true; set ssl:verify-certificate true; set ftp:passive-mode true; set net:timeout 20; set net:max-retries 2;'
ftp() { { printf '%s\n' "$opts" "open --env-password ftp://$encoded@ftp.lolipop.jp"; cat; echo bye; } | lftp; }
http() { curl -4 -fsSL --retry 2 --max-time 40 "$SITE/$1?futami-release=$GITHUB_RUN_ID-$RANDOM" -o "$2"; }
if [[ "$1" == prepare ]]; then
  mkdir -p "$W"
  (cd futami-overlay && sha256sum -c SHA256SUMS.txt)
  node --check "$A/overlay.js"
  printf 'get "/kansai/futami.html" -o "%s/before.html"\n' "$W" | ftp
  http futami.html "$W/public.html"
  cmp "$W/before.html" "$W/public.html"
  python futami-overlay/patch_futami.py "$W/before.html" "$W/after.html"
  exit
fi
[[ "$1" == publish ]]
printf 'get "/kansai/futami.html" -o "%s/current.html"\n' "$W" | ftp
cmp "$W/before.html" "$W/current.html"
# Missing URLs can return HTTP 500 under existing rewrites. Prove absence using FTPS listings instead.
list_names() {
  printf 'cd "%s"\ncls -1\n' "$1" | ftp > "$W/list-raw"
  sed -e 's/\r$//' -e 's#/$##' -e 's#.*/##' "$W/list-raw" > "$2"
}
list_names /kansai "$W/root-names"
grep -Fxq futami.html "$W/root-names"
asset_dir_exists=false
: > "$W/asset-names"
if grep -Fxq assets "$W/root-names"; then
  list_names /kansai/assets "$W/assets-names"
  if grep -Fxq futami-overlay "$W/assets-names"; then
    list_names /kansai/assets/futami-overlay "$W/asset-names"
    asset_dir_exists=true
  fi
fi
# Never overwrite an existing different asset; HTTP verification remains mandatory after upload.
for f in 24061.mp4 24055.mp4 24061.jpg 24055.jpg overlay.css overlay.js; do
  if grep -Fxq "$f" "$W/asset-names"; then
    printf 'get "/kansai/assets/futami-overlay/%s" -o "%s/asset-before-%s"\n' "$f" "$W" "$f" | ftp
    cmp "$A/$f" "$W/asset-before-$f"
  fi
done
if [[ "$asset_dir_exists" == false ]]; then
  printf 'mkdir -p "/kansai/assets/futami-overlay"\n' | ftp
fi
for f in 24061.mp4 24055.mp4 24061.jpg 24055.jpg overlay.css overlay.js; do
  if ! grep -Fxq "$f" "$W/asset-names"; then
    printf 'put "%s/%s" -o "/kansai/assets/futami-overlay/%s"\n' "$A" "$f" "$f" | ftp
  fi
  http "assets/futami-overlay/$f" "$W/asset"
  cmp "$A/$f" "$W/asset"
  echo "VERIFIED asset $f"
done
printf 'get "/kansai/futami.html" -o "%s/current-final.html"\n' "$W" | ftp
cmp "$W/before.html" "$W/current-final.html"
rollback() {
  trap - ERR
  echo "::warning::Restoring Futami HTML; new assets remain unreferenced"
  printf 'put "%s/before.html" -o "/kansai/futami.html"\n' "$W" | ftp
  http futami.html "$W/public.html"
  cmp "$W/before.html" "$W/public.html"
  exit 1
}
trap rollback ERR
printf 'put "%s/after.html" -o "/kansai/futami.html"\n' "$W" | ftp
http futami.html "$W/public.html"
cmp "$W/after.html" "$W/public.html"
node futami-overlay/browser-test.cjs live
trap - ERR
echo "FUTAMI PRODUCTION VERIFIED"
