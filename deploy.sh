#!/bin/sh
# Publish the demo at /, the voice font maker at /voice/ and Comic Words at /comic/ to Cloudflare. Needs a signed-in Cloudflare CLI (`cf`).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$(mktemp -d)
mkdir -p "$out/fonts-that-compute/public/voice"
cd "$out/fonts-that-compute"
cp -r "$here/demo/." public/
rm public/README.md
cp -r "$here/web" "$here/engine" "$here/presets" "$here/index.html" public/voice/
rm public/voice/engine/check.py
cp -r "$here/comic/site" public/comic
# Give the font a new address whenever it changes, so no browser keeps showing an old one.
v=$(cat public/comic/ComicWords.woff2 public/comic/ComicWords.ttf | sha256sum | cut -c1-10)
sed -i -E "s/ComicWords\.(woff2|ttf)([\"')])/ComicWords.\1?v=$v\2/g" public/comic/index.html public/comic/style.css public/comic/app.js public/comic/secrets.js
printf '{"name":"fonts-that-compute","private":true}\n' > package.json
cat > cloudflare.config.ts <<'CONFIG'
import { defineConfig } from "cf/config";

export default defineConfig({
  worker: { name: "fonts-that-compute", domains: ["fonts.arman.wtf"], workersDev: true, compatibilityDate: "2026-10-06", observability: { enabled: true } },
});
CONFIG
npm install --silent --save-dev cf@1.3 wrangler@4
npx cf deploy ./public
