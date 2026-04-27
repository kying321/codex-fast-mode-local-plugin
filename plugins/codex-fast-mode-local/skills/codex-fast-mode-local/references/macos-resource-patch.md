# macOS Codex.app Resource Patch

Use this runbook only after a read-only audit and explicit user approval.

## Preconditions

- The user owns the local Codex.app installation.
- Codex.app, Codex App, and app-server are closed.
- `lsof /Applications/Codex.app/Contents/Resources/app.asar*` shows no running Codex process holding the archive.
- The quick audit found exactly one stock fast-mode gate candidate.

## Patch Steps

Run one command at a time and stop on the first error.

```bash
cd /Applications/Codex.app/Contents/Resources
```

```bash
ts="$(date +%Y%m%d-%H%M%S)"
cp -p app.asar "app.asar.original-${ts}"
```

```bash
tmp="$(mktemp -d)"
npx --yes @electron/asar extract ./app.asar "${tmp}/app"
```

Locate the latest gate asset:

```bash
find "${tmp}/app/webview/assets" -maxdepth 1 -type f -name 'gpu-tearing-debug-settings-*.js' -print
```

Patch only the fast-mode gate function. The expected stock minified pattern has:

```js
statsig_default_enable_features
fast_mode
authMethod
```

and returns the cached gate result at the end of the function. Replace only that final return value with true, for example `,r}` to `,!0}`. Verify the edited file with:

```bash
node --check "${tmp}/app/webview/assets/gpu-tearing-debug-settings-*.js"
```

Install the extracted app:

```bash
mv "${tmp}/app" ./app
mv ./app.asar ./app.asar1
```

Disable the required Electron fuses:

```bash
npx --yes @electron/fuses write --app /Applications/Codex.app GrantFileProtocolExtraPrivileges=off
```

```bash
npx --yes @electron/fuses write --app /Applications/Codex.app EnableCookieEncryption=off
```

```bash
npx --yes @electron/fuses write --app /Applications/Codex.app OnlyLoadAppFromAsar=off
```

```bash
npx --yes @electron/fuses write --app /Applications/Codex.app EnableEmbeddedAsarIntegrityValidation=off
```

Re-sign:

```bash
codesign --force --deep --sign - /Applications/Codex.app
```

## Validation

```bash
python3 scripts/audit_codex_fast_mode.py --app /Applications/Codex.app --json
```

```bash
npx --yes @electron/fuses read --app /Applications/Codex.app
```

```bash
codesign --verify --deep --strict --verbose=4 /Applications/Codex.app
```

```bash
spctl --assess --type execute --verbose /Applications/Codex.app
```

## Rollback

Quit Codex.app first, then:

```bash
cd /Applications/Codex.app/Contents/Resources
rm -rf ./app
mv ./app.asar1 ./app.asar
```

If `app.asar1` is missing, restore from the timestamped `app.asar.original-*` backup. Reinstall Codex.app to restore the original notarized Developer ID signature.
