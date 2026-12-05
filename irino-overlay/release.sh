#!/usr/bin/env bash
set -euo pipefail
W="$RUNNER_TEMP/irino-release"
A="irino-overlay/assets/irino-overlay"
test -n "$FTP_USER" && test -n "$FTP_PASS"
export LFTP_PASSWORD="$FTP_PASS"
encoded=$(node -e 'process.stdout.write([...Buffer.from(process.env.FTP_USER,"utf8")].map(b=>"%"+b.toString(16).padStart(2,"0")).join(""))')
echo "::add-mask::$encoded"
opts='set cmd:fail-exit true; set ftp:ssl-force true; set ftp:ssl-protect-data true; set ssl:verify-certificate true; set ftp:passive-mode true; set net:timeout 20; set net:max-retries 2;'
ftp() { { printf '%s\n' "$opts" "open --env-password ftp://$encoded@ftp.lolipop.jp"; cat; echo bye; } | lftp; }
http() { curl -4 -fsSL --retry 2 --max-time 40 "$SITE/$1?irino-release=$GITHUB_RUN_ID-$RANDOM" -o "$2"; }
if [[ "$1" == prepare ]]; then
  mkdir -p "$W"
  (cd irino-overlay && sha256sum -c SHA256SUMS.txt)
  node --check "$A/overlay.js"
  printf 'get "/kansai/irino.html" -o "%s/before.html"\n' "$W" | ftp
  http irino.html "$W/public.html"
  cmp "$W/before.html" "$W/public.html"
  python irino-overlay/patch_irino.py "$W/before.html" "$W/after.html"
  exit
fi
[[ "$1" == publish ]]
printf 'get "/kansai/irino.html" -o "%s/current.html"\n' "$W" | ftp
cmp "$W/before.html" "$W/current.html"
# All six assets were previously published and independently SHA256-verified.
# Require exact HTTP bytes; do not mkdir or overwrite existing files.
for f in 24067.mp4 24070.mp4 24077.mp4 poster.jpg overlay.css overlay.js; do
  http "assets/irino-overlay/$f" "$W/asset-$f"
  cmp "$A/$f" "$W/asset-$f"
  echo "VERIFIED existing asset $f"
done
printf 'get "/kansai/irino.html" -o "%s/current-final.html"\n' "$W" | ftp
cmp "$W/before.html" "$W/current-final.html"
rollback() {
  trap - ERR
  echo "::warning::Restoring Irino HTML; new assets remain unreferenced"
  printf 'put "%s/before.html" -o "/kansai/irino.html"\n' "$W" | ftp
  http irino.html "$W/public.html"
  cmp "$W/before.html" "$W/public.html"
  exit 1
}
trap rollback ERR
printf 'put "%s/after.html" -o "/kansai/irino.html"\n' "$W" | ftp
http irino.html "$W/public.html"
cmp "$W/after.html" "$W/public.html"
node irino-overlay/browser-test.cjs live
trap - ERR
echo "IRINO PRODUCTION VERIFIED"
