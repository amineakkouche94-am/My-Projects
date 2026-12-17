#!/usr/bin/env python3
"""Write results/MANIFEST.json + results/MANIFEST.md: SHA-256 of every result artefact,
tool versions, host OS and timestamp, so any reader can check that the numbers quoted in
the README/report come from these exact files."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = {   # tool -> version command (only the ones installed are recorded)
    "python": [sys.executable, "--version"], "ghdl": ["ghdl", "--version"], "yosys": ["yosys", "-V"],
    "arm-none-eabi-gcc": ["arm-none-eabi-gcc", "--version"], "qemu-system-arm": ["qemu-system-arm", "--version"],
    "gcc": ["gcc", "--version"], "xelatex": ["xelatex", "--version"], "node": ["node", "--version"],
    "pytest": [sys.executable, "-m", "pytest", "--version"],
    "tcpdump": ["tcpdump", "--version"], "mbpoll": ["mbpoll", "-V"],
}
SKIP_SUFFIX = {".pyc"}
SKIP_DIRS = {"scenarios_hmi"}   # git-ignored working output of scripts/hmi_screenshots.py


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def version(cmd: list[str]) -> str | None:
    if shutil.which(cmd[0]) is None and not Path(cmd[0]).exists():
        return None
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except Exception:
        return None
    out = (r.stdout or r.stderr).strip().splitlines()
    return out[0].strip() if out else None


def main() -> int:
    res = ROOT / "results"
    files = sorted(p for p in res.rglob("*") if p.is_file() and p.name not in ("MANIFEST.json", "MANIFEST.md")
                   and p.suffix not in SKIP_SUFFIX and not SKIP_DIRS.intersection(p.relative_to(res).parts))
    figs = sorted((ROOT / "docs" / "figures").glob("*")) if (ROOT / "docs" / "figures").exists() else []
    entries = [{"path": str(p.relative_to(ROOT)), "bytes": p.stat().st_size, "sha256": sha256(p)}
               for p in files + figs]
    tools = {k: v for k, v in ((k, version(c)) for k, c in TOOLS.items()) if v}
    man = {"project": ROOT.name, "generated_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "host": f"{platform.system()} {platform.release()} {platform.machine()}", "tools": tools,
           "generated_by": "the scripts listed in README.md, run in this repository",
           "files": entries}
    (res / "MANIFEST.json").write_text(json.dumps(man, indent=2) + "\n")
    lines = [f"# Results manifest — {ROOT.name}", "", f"Generated (UTC): {man['generated_utc']}  ",
             f"Host: {man['host']}", "", "## Tools", ""] + [f"- {k}: `{v}`" for k, v in tools.items()]
    lines += ["", "## Files", "", "| file | bytes | sha256 (first 16) |", "|---|---:|---|"]
    lines += [f"| `{e['path']}` | {e['bytes']} | `{e['sha256'][:16]}` |" for e in entries]
    (res / "MANIFEST.md").write_text("\n".join(lines) + "\n")
    print(f"manifest: {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
