#!/bin/sh
# Publish the demo at / and the voice font maker at /voice/ to Cloudflare. Needs a signed-in `cf`.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$(mktemp -d)
mkdir -p "$out/fonts-that-compute/public/voice"
cd "$out/fonts-that-compute"
cp -r "$here/demo/." public/
rm public/README.md
cp -r "$here/web" "$here/engine" "$here/presets" "$here/index.html" public/voice/
rm public/voice/engine/check.py
printf '{"name":"fonts-that-compute","private":true}\n' > package.json
npm install --silent --save-dev wrangler@latest
cf deploy ./public
