#!/usr/bin/env python3
"""Gör det här repot till ett forskningsrepo, eller reparera länkarna i ett befintligt.

Körs från forskningsrepots rot, där slaktforsk-system ligger som submodul i system/:

    git submodule add https://github.com/avrclaesson/slaktforsk-system system
    python3 system/scripts/nytt_projekt.py            # kopiera startfiler från system/mall/ + länka
    python3 system/scripts/nytt_projekt.py --lankar   # bara länka skills och agenter (befintligt repo)

Befintliga filer skrivs aldrig över. Skills och agenter blir relativa symlänkar in i system/,
så att Claude Code hittar dem och de uppdateras när submodulen uppdateras.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import shutil
import sys

SYSTEM = pathlib.Path(__file__).resolve().parent.parent
LANKAR = [".claude/skills/slaktforskning", ".claude/skills/forska",
          ".claude/agents/forskare.md", ".claude/agents/granskare.md"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lankar", action="store_true", help="kopiera inga startfiler, länka bara")
    a = ap.parse_args()
    rot = pathlib.Path.cwd().resolve()
    if rot == SYSTEM or not (rot / "system").resolve() == SYSTEM:
        sys.exit("Kör från forskningsrepots rot, med slaktforsk-system som submodul i system/.")

    if not a.lankar:
        mall = SYSTEM / "mall"
        for f in sorted(mall.rglob("*")):
            if f.is_dir():
                continue
            mal = rot / f.relative_to(mall)
            if mal.exists():
                print(f"  finns redan, rörs inte: {mal.relative_to(rot)}")
                continue
            mal.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, mal)
            print(f"  kopierade {mal.relative_to(rot)}")

    for rel in LANKAR:
        lank = rot / rel
        mal = SYSTEM / rel
        lank.parent.mkdir(parents=True, exist_ok=True)
        if lank.is_symlink():
            lank.unlink()
        elif lank.exists():
            print(f"  {rel} är en vanlig fil eller mapp – ta bort den om den ska ersättas av en länk")
            continue
        lank.symlink_to(os.path.relpath(mal, lank.parent))
        print(f"  länkade {rel} -> {os.readlink(lank)}")

    print("\nKlart. Kör: python3 system/scripts/kontrollera.py")
    if not a.lankar:
        print("Öppna sedan repot i Claude Code och skriv: starta uppdraget för <namn>")
        print("Claude bygger då en egen webbplats om släkten och ger dig länken.")


if __name__ == "__main__":
    main()
