#!/usr/bin/env python3
"""Read-only audit for a local macOS Codex.app fast-mode UI gate."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any


TARGET_FUSES = (
    "EnableCookieEncryption",
    "EnableEmbeddedAsarIntegrityValidation",
    "OnlyLoadAppFromAsar",
    "GrantFileProtocolExtraPrivileges",
)


def run(cmd: list[str], timeout: int = 20) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            cmd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
        )
        return {"ok": proc.returncode == 0, "code": proc.returncode, "output": proc.stdout.strip()}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "code": None, "output": str(exc)}


def extract_asar(resources: Path, temp_root: Path) -> Path | None:
    app_asar = resources / "app.asar"
    if not app_asar.exists():
        return None
    target = temp_root / "app"
    result = run(["npx", "--yes", "@electron/asar", "extract", str(app_asar), str(target)], timeout=120)
    if not result["ok"]:
        return None
    return target


def resolve_app_tree(resources: Path, temp_root: Path) -> tuple[Path | None, str]:
    unpacked = resources / "app"
    if unpacked.exists():
        return unpacked, "resources_app"
    extracted = extract_asar(resources, temp_root)
    if extracted is not None:
        return extracted, "extracted_app_asar"
    return None, "missing"


def candidate_assets(app_tree: Path) -> list[Path]:
    assets = app_tree / "webview" / "assets"
    if not assets.exists():
        return []
    primary = sorted(assets.glob("gpu-tearing-debug-settings-*.js"))
    if primary:
        return primary
    return sorted(assets.glob("general-settings-*.js"))


def classify_gate(text: str) -> str:
    required = ("statsig_default_enable_features", "fast_mode", "authMethod")
    if not all(token in text for token in required):
        return "unknown"
    if re.search(r"function\s+\w+\([^)]*\)\{[^{}]*fast_mode[\s\S]{0,500}!,?0\}", text):
        return "unknown"
    if re.search(r"function\s+\w+\([^)]*\)\{[\s\S]{0,900}fast_mode[\s\S]{0,900},!0\}", text):
        return "forced_true"
    if re.search(r"fast_mode===!0&&\w+\(", text):
        return "stock_gate"
    return "gate_tokens_present"


def inspect_assets(paths: list[Path]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for path in paths:
        try:
            text = path.read_text(errors="replace")
        except OSError as exc:
            out.append({"path": str(path), "error": str(exc), "gate_status": "unreadable"})
            continue
        out.append(
            {
                "path": str(path),
                "bytes": len(text.encode()),
                "gate_status": classify_gate(text),
                "has_additional_speed_tiers": "additionalSpeedTiers" in text,
            }
        )
    return out


def read_fuses(app_path: Path) -> dict[str, str]:
    result = run(["npx", "--yes", "@electron/fuses", "read", "--app", str(app_path)], timeout=60)
    fuses: dict[str, str] = {}
    for line in result["output"].splitlines():
        stripped = line.strip()
        for name in TARGET_FUSES:
            if stripped.startswith(name):
                fuses[name] = "Disabled" if "Disabled" in stripped else "Enabled"
    if not fuses and result["output"]:
        fuses["_error"] = result["output"]
    return fuses


def lsof_any(paths: list[Path]) -> dict[str, Any]:
    existing = [str(path) for path in paths if path.exists()]
    if not existing:
        return {"open": False, "output": ""}
    result = run(["lsof", *existing], timeout=10)
    lines = [line for line in result["output"].splitlines() if line.strip()]
    return {"open": len(lines) > 1, "output": result["output"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", default="/Applications/Codex.app", help="Path to Codex.app")
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    args = parser.parse_args()

    app = Path(args.app)
    resources = app / "Contents" / "Resources"
    with tempfile.TemporaryDirectory(prefix="codex-fast-audit-") as td:
        app_tree, source = resolve_app_tree(resources, Path(td))
        assets = inspect_assets(candidate_assets(app_tree)) if app_tree else []

    signature = run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", str(app)], timeout=60)
    assessment = run(["spctl", "--assess", "--type", "execute", "--verbose", str(app)], timeout=60)
    archive_state = lsof_any([resources / "app.asar", resources / "app.asar1"])

    payload = {
        "app": str(app),
        "exists": app.exists(),
        "resources": str(resources),
        "app_tree_source": source,
        "candidate_asset": assets[0]["path"] if assets else None,
        "assets": assets,
        "gate_status": assets[0]["gate_status"] if assets else "missing",
        "app_asar_open": archive_state["open"],
        "app_asar_lsof": archive_state["output"],
        "fuses": read_fuses(app),
        "signature_status": "valid" if signature["ok"] else "invalid",
        "signature_output": signature["output"],
        "spctl_status": "accepted" if assessment["ok"] else "rejected",
        "spctl_output": assessment["output"],
        "notes": [
            "UI fast-mode gate is separate from outbound service_tier routing.",
            "If app_asar_open is true, close Codex / Codex App / app-server and retry.",
            "Use references/macos-resource-patch.md only after explicit approval.",
        ],
    }

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"app: {payload['app']}")
        print(f"gate_status: {payload['gate_status']}")
        print(f"candidate_asset: {payload['candidate_asset']}")
        print(f"app_asar_open: {payload['app_asar_open']}")
        print(f"signature_status: {payload['signature_status']}")
        print(f"spctl_status: {payload['spctl_status']}")
        print("fuses:")
        for key, value in payload["fuses"].items():
            print(f"  {key}: {value}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
