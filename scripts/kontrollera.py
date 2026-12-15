#!/usr/bin/env python3
"""Validera data/. Kör efter varje ändring: python3 scripts/kontrollera.py"""
import sys

from slakt import Slakt, validera


def main():
    s = Slakt()
    fel, varn = validera(s)
    for v in varn:
        print("VARNING:", v)
    for f in fel:
        print("FEL:", f)
    antal = len(s.personer)
    anor = sum(1 for p in s.personer.values() if p["_ana"] and not p.get("platshallare"))
    oppna = sum(1 for q in s.fragor if q.get("status") in ("öppen", "pågår"))
    print(f"\n{antal} personer ({anor} anor), {len(s.kallor)} källor, {oppna} öppna frågor. "
          f"{len(fel)} fel, {len(varn)} varningar.")
    sys.exit(1 if fel else 0)


if __name__ == "__main__":
    main()
