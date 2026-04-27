# Codex Fast Mode Local Plugin

Codex plugin containing one skill, `codex-fast-mode-local`, for auditing a local macOS Codex.app fast-mode setup.

The skill separates two facts that are easy to confuse:

- Whether the desktop UI exposes the fast mode control.
- Whether an actual outbound `/v1/responses` request body contains `service_tier: "fast"`.

The bundled script is read-only. The macOS resource patch runbook is guarded and should only be used on a user-owned local install after explicit approval and after a timestamped rollback point exists.

## Contents

- `skills/codex-fast-mode-local/` for generic skill marketplace indexing.
- `plugins/codex-fast-mode-local/.codex-plugin/plugin.json`
- `plugins/codex-fast-mode-local/skills/codex-fast-mode-local/SKILL.md`
- `plugins/codex-fast-mode-local/skills/codex-fast-mode-local/scripts/audit_codex_fast_mode.py`
- `.agents/plugins/marketplace.json`

## Quick Audit

```bash
python3 skills/codex-fast-mode-local/scripts/audit_codex_fast_mode.py --app /Applications/Codex.app --json
```

## Install

Use this repository as a Codex plugin source or copy the skill folder into your Codex skills directory. For a local-only skill install:

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -R skills/codex-fast-mode-local "${CODEX_HOME:-$HOME/.codex}/skills/"
```

## Safety

This project does not touch API keys, model lists, auth state, live execution queues, or fund/order systems. It does not prove fast service-tier routing from UI state. Prove routing only by observing the real outbound request payload.
