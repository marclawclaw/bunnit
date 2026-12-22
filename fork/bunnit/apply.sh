#!/usr/bin/env bash
# Rebrand an upstream RabbyHub/rabby-mobile checkout as "Bunnit" before building.
#
# Rabby's licence reserves its brand name and logo for republished software, so
# this fork's builds replace the app's own identity (launcher name and icon,
# splash, in-app logos, and the "Rabby Wallet" product name in UI strings).
# Mentions of Rabby as a third party (its extension, its fees, its API) are
# left as they are: they describe the service the app talks to.
#
# Usage: apply.sh <upstream-checkout>
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
src="$1"
app="$src/apps/mobile"
res="$app/android/app/src/main/res"
[ -f "$res/values/strings.xml" ] || { echo "[bunnit] not a rabby-mobile checkout: $src" >&2; exit 1; }

# Own Android package name, so Bunnit installs next to the official app and
# does not carry Rabby's brand in its identifier.
NEW_ID=io.github.marclawclaw.bunnit
OLD_ID=com.debank.rabbymobile
gradle="$app/android/app/build.gradle"
sed -i "s/applicationId \"$OLD_ID\"/applicationId \"$NEW_ID\"/" "$gradle"
grep -q "applicationId \"$NEW_ID\"" "$gradle"
# The google-services Gradle plugin needs a client entry for the package.
# Rabby's Firebase project does not know this package, so push notifications
# and Google Sign-In do not work in Bunnit.
gs="$app/android/app/google-services.json"
sed -i "s/\"package_name\": \"$OLD_ID\"/\"package_name\": \"$NEW_ID\"/g" "$gs"
grep -q "\"package_name\": \"$NEW_ID\"" "$gs"
node -e 'JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"))' "$gs"
# Native code treats any package other than the production one as a
# development build (startup tracing, frame-rate logging): point it at ours.
java="$app/android/app/src/main/java/com/debank/rabbymobile"
sed -i "s/PRODUCTION_APPLICATION_ID = \"$OLD_ID\"/PRODUCTION_APPLICATION_ID = \"$NEW_ID\"/" "$java/RabbyStartupTrace.java"
sed -i "s/!\"$OLD_ID\".equals(BuildConfig.APPLICATION_ID)/!\"$NEW_ID\".equals(BuildConfig.APPLICATION_ID)/" "$java/MainActivity.java"
grep -q "\"$NEW_ID\"" "$java/RabbyStartupTrace.java"
grep -q "\"$NEW_ID\".equals" "$java/MainActivity.java"

# Launcher / system name.
sed -i 's|<string name="app_name">[^<]*</string>|<string name="app_name">Bunnit</string>|' "$res/values/strings.xml"
grep -q '<string name="app_name">Bunnit</string>' "$res/values/strings.xml"

# Adaptive icon background colour.
sed -i 's|<color name="ic_launcher_background">[^<]*</color>|<color name="ic_launcher_background">#1E9E6A</color>|' \
  "$res/values/ic_launcher_background.xml"
grep -q '#1E9E6A' "$res/values/ic_launcher_background.xml"

# Raster launcher icons are shipped as .webp upstream; ours are .png, and two
# files with the same resource name would clash.
rm -f "$res"/mipmap-*dpi/ic_launcher.webp "$res"/mipmap-*dpi/ic_launcher_round.webp

# Native resources and JS assets (same paths as the files they replace).
cp -R "$here/assets/android-res/." "$res/"
cp -R "$here/assets/js-assets/." "$app/src/assets/"

# Product name in UI strings, every locale: values only, never keys.
# "Rabby Wallet" is the product name; a bare "Rabby" mostly names the upstream
# service (fees, extension, API) and is kept.
changed=0
for f in "$app"/src/assets/locales/*/messages.json; do
  before=$(grep -c 'Rabby Wallet' "$f" || true)
  # Replace only after the key (a JSON string, escapes allowed) and its colon.
  perl -pi -e '1 while s/^(\s*"(?:[^"\\]|\\.)*"\s*:\s*".*?)Rabby Wallet/${1}Bunnit/' "$f"
  node -e 'JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"))' "$f"
  changed=$((changed + before))
done
# Product name hard-coded in UI code (origin label for built-in transactions,
# fee comparison, Perps banner, Trezor app name). Literal-for-literal, so
# comparisons against the same literal in a file stay consistent. Dev tools,
# tests and internal identifiers (trace prefixes, User-Agent) are left alone.
mapfile -d '' code < <(grep -rlZ --include='*.ts' --include='*.tsx' \
  -e "'Rabby Wallet'" -e '>Rabby Wallet<' "$app/src" | grep -zv -e '\.test\.' -e '/devtools/' || true)
if [ "${#code[@]}" -gt 0 ]; then
  sed -i "s/'Rabby Wallet'/'Bunnit'/g; s/>Rabby Wallet</>Bunnit</g" "${code[@]}"
fi

# Wallet name and description that WalletConnect shows to dapps.
wc="$app/src/core/walletconnect/constants.ts"
sed -i "s/name: 'Rabby Mobile'/name: 'Bunnit'/; s/description: 'Rabby Mobile WalletConnect wallet.'/description: 'Bunnit WalletConnect wallet.'/" "$wc"
grep -q "name: 'Bunnit'" "$wc"

echo "[bunnit] rebranded: app name, icons, splash, in-app logos, $changed 'Rabby Wallet' string lines, ${#code[@]} source files"
