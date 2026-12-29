#!/usr/bin/env python3
"""Validera data/ och leta inaktuell text runt den. Kör efter varje ändring.

    python3 system/scripts/kontrollera.py            # slutkod 1 vid fel
    python3 system/scripts/kontrollera.py --strikt   # slutkod 1 även vid inaktuell text (commitvakten och GitHub)"""
import argparse
import sys

from granska import rader
from inaktuellt import inaktuellt
from slakt import Slakt, validera


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--strikt", action="store_true", help="inaktuell text räknas som fel")
    a = ap.parse_args()
    s = Slakt()
    fel, varn = validera(s)
    gammalt = inaktuellt(s) if not fel else []  # trasig data rättas först
    granska = rader(s) if not fel else []
    for v in varn:
        print("VARNING:", v)
    for g in granska:
        print("GRANSKA:", g)
    for g in gammalt:
        print("INAKTUELLT:", g)
    for f in fel:
        print("FEL:", f)
    antal = len(s.personer)
    anor = sum(1 for p in s.personer.values() if p["_ana"] and not p.get("platshallare"))
    oppna = sum(1 for q in s.fragor if q.get("status") in ("öppen", "pågår"))
    print(f"\n{antal} personer ({anor} anor), {len(s.kallor)} källor, {oppna} öppna frågor. "
          f"{len(fel)} fel, {len(varn)} varningar, {len(gammalt)} inaktuella.")
    sys.exit(1 if fel or (a.strikt and gammalt) else 0)


if __name__ == "__main__":
    main()
