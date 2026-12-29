#!/usr/bin/env python3
"""Stoppar en commit i Claude Code så länge kontrollera.py --strikt hittar fel eller inaktuell text.

Körs som PreToolUse-hook från repots .claude/settings.json och får kommandot som JSON på stdin.
Kod 2 stoppar kommandot och visar texten på stderr för Claude. Commits i andra repon släpps igenom."""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys

SYSTEM = pathlib.Path(__file__).resolve().parent.parent
I_FORSKNINGSREPO = (SYSTEM.parent / "data" / "personer").is_dir()
REPO = SYSTEM.parent if I_FORSKNINGSREPO else SYSTEM  # repot som vaktas
PROJEKT = REPO if I_FORSKNINGSREPO else SYSTEM / "mall"

VARDE = r"""(?:"[^"]*"|'[^']*'|[^\s;&|()]+)"""
COMMIT = re.compile(rf"\bgit((?:\s+(?:-[Cc]\s+{VARDE}|--?[\w-]+(?:={VARDE})?))*)\s+commit(?![\w-])")
CD = re.compile(rf"(?:^|[;&|(\n])\s*cd\s+({VARDE})")


def _mapp(bas: pathlib.Path, text: str) -> pathlib.Path:
    return bas / os.path.expandvars(os.path.expanduser(text.strip("\"'")))


def commit_mappar(kommando: str, cwd: str) -> list[pathlib.Path]:
    """Mapparna där kommandot kör git commit. Följer cd och git -C, men inte cd i ett avslutat (...)."""
    ut = []
    for m in COMMIT.finditer(kommando):
        fore, mapp = kommando[:m.start()], pathlib.Path(cwd)
        while (kortare := re.sub(r"\([^()]*\)", "", fore)) != fore:
            fore = kortare
        for c in [*CD.findall(fore), *re.findall(rf"-C\s+({VARDE})", m.group(1))]:
            mapp = _mapp(mapp, c)
        ut.append(mapp)
    return ut


def _ar_repot(mapp: pathlib.Path) -> bool:
    if not mapp.is_dir():
        return True  # går inte att avgöra: kontrollera hellre en gång för mycket
    r = subprocess.run(["git", "-C", str(mapp), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return r.returncode == 0 and pathlib.Path(r.stdout.strip()).resolve() == REPO


def main() -> int:
    data = json.load(sys.stdin)
    kommando = (data.get("tool_input") or {}).get("command") or ""
    if not any(_ar_repot(m) for m in commit_mappar(kommando, data.get("cwd") or os.getcwd())):
        return 0
    r = subprocess.run([sys.executable, str(SYSTEM / "scripts" / "kontrollera.py"), "--strikt"], cwd=REPO,
                       env={**os.environ, "SLAKTFORSK_PROJEKT": str(PROJEKT)}, capture_output=True, text=True)
    if r.returncode == 0:
        return 0
    rader = [x for x in r.stdout.splitlines() if x.startswith(("FEL:", "INAKTUELLT:"))]
    print(f"Commit stoppad i {REPO.name}: rätta det här först, i ett eget kommando före git commit. Kringgå inte kontrollen; "
          "går något inte att rätta, fråga användaren.\n" + "\n".join(rader or [r.stderr.strip() or r.stdout.strip()]),
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
