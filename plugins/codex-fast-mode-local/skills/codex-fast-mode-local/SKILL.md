---
name: codex-fast-mode-local
description: Audit and guard a local macOS Codex.app fast-mode setup. Use when Codex needs to inspect the desktop app fast-mode UI gate, distinguish UI availability from actual request service_tier routing, prepare a guarded local resource patch, verify Electron fuse/signature state, or document rollback for a user-owned Codex.app install.
---

# Codex Fast Mode Local

## Operating Boundary

Treat this as a local diagnostics and change-control skill, not a guarantee of faster model service. The fast UI affordance and the actual outbound `service_tier: "fast"` request body are separate facts.

Only work on a user-owned local Codex.app install. Before modifying `/Applications/Codex.app`, state the exact change class, backup path, rollback point, and require explicit user confirmation in the current turn. Do not modify live trading, execution, order routing, fund scheduling, or any unrelated app state.

## Quick Audit

Run the read-only audit first:

```bash
python3 scripts/audit_codex_fast_mode.py --app /Applications/Codex.app --json
```

Use its output to identify:

- `candidate_asset`: the JS asset that owns the fast-mode gate, usually `webview/assets/gpu-tearing-debug-settings-*.js`.
- `gate_status`: `forced_true`, `stock_gate`, or `unknown`.
- `app_asar_open`: whether the currently running app still has the old asar open.
- `fuses`: whether `OnlyLoadAppFromAsar`, `EnableEmbeddedAsarIntegrityValidation`, `EnableCookieEncryption`, and `GrantFileProtocolExtraPrivileges` are disabled.
- `signature_status`: whether the bundle currently verifies after any prior local patch.

If `app_asar_open` is true, tell the user to close Codex / Codex App / app-server and retry before trusting replacement behavior.

## Source-First Gate Location

Prefer the latest installed app source over old tutorial filenames. Locate files in this order:

1. If `Contents/Resources/app/` exists, inspect it directly.
2. Otherwise extract `Contents/Resources/app.asar` to a temp directory.
3. Search `webview/assets/gpu-tearing-debug-settings-*.js` first.
4. Fall back to `webview/assets/general-settings-*.js` only if the GPU tearing asset is absent.

The expected modern gate shape is a minified function near these tokens:

```js
statsig_default_enable_features
fast_mode
authMethod
additionalSpeedTiers
```

The stock behavior is equivalent to:

```js
n?.fast_mode === true && authMethod === "chatgpt"
```

A local UI-only override changes the gate function's final return to true. Do not claim request routing changed just because this UI gate is true.

## Guarded Patch Workflow

Use `references/macos-resource-patch.md` only after the quick audit confirms a stock gate and the user explicitly approves modifying the app bundle.

Keep the patch narrow:

- Back up the original `app.asar` with a timestamp before any rename.
- Patch exactly one matching gate function.
- Rename `app.asar` to `app.asar1` only after `Contents/Resources/app/` contains the patched extracted app.
- Disable only the Electron fuses needed for unpacked app loading.
- Re-sign the app with `codesign --force --deep --sign -`.
- Do not edit model lists, auth state, API keys, proxy config, or request payloads in the app bundle.

## Required Validation

After a patch, run and report:

```bash
python3 scripts/audit_codex_fast_mode.py --app /Applications/Codex.app --json
npx --yes @electron/fuses read --app /Applications/Codex.app
codesign --verify --deep --strict --verbose=4 /Applications/Codex.app
spctl --assess --type execute --verbose /Applications/Codex.app
```

For actual fast routing proof, capture a real outbound `/v1/responses` request body through the user's proxy or mock upstream and verify it contains `service_tier: "fast"`. Do not infer this from UI state.

## Rollback

If the app fails to open or the user wants to revert:

1. Quit Codex.app and related app-server processes.
2. Remove `Contents/Resources/app/`.
3. Move `Contents/Resources/app.asar1` or the timestamped backup back to `Contents/Resources/app.asar`.
4. Reinstall Codex.app if the user needs the original Developer ID signature rather than ad-hoc signing.

## Reporting

Final reports must include:

- What changed or what was only audited.
- Backup path and rollback point.
- Validation command results.
- Whether any live path was touched.
- Residual risk: app updates can replace the patch, UI fast is not service-tier proof, and public instructions may drift with new app asset hashes.
