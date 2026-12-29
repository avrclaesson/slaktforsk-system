#!/usr/bin/env python3
"""Vilka öppna frågor kan ha blivit besvarade sedan någon sist jämförde dem med data/?

    python3 system/scripts/granska.py                  # frågor vars personer har ändrats
    python3 system/scripts/granska.py --klar ID [ID]   # frågan är läst mot personfilerna och stämmer
    python3 system/scripts/granska.py --klar alla      # samma sak för alla öppna frågor

Granskningen sparas i data/granskat.yaml som ett avtryck per person. Filen skrivs bara härifrån, aldrig för hand."""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import sys

from slakt import DATA, Slakt, las_yaml

FIL = DATA / "granskat.yaml"
AKTIV = ("öppen", "pågår")


def _avtryck(p: dict | None) -> str:
    """Kort kontrollsumma av personfilens innehåll (fält som börjar med _ är uträknade)."""
    if p is None:
        return "saknas"
    ren = {k: v for k, v in p.items() if not k.startswith("_")}
    return hashlib.sha256(json.dumps(ren, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()[:10]


def _nu(s: Slakt, q: dict) -> dict[str, str]:
    return {pid: _avtryck(s.personer.get(pid)) for pid in q.get("personer") or []}


def _sparat() -> dict:
    return (las_yaml(FIL) if FIL.exists() else None) or {}


def att_granska(s: Slakt) -> tuple[dict[str, tuple[str, list[str]]], list[str]]:
    """({fråga: (senast granskad, ändrade personer)}, [frågor som aldrig granskats])"""
    sparat, andrade, aldrig = _sparat(), {}, []
    for q in s.fragor:
        if q.get("status") not in AKTIV:
            continue
        g = sparat.get(q["id"])
        if not g:
            aldrig.append(q["id"])
            continue
        fore, nu = g.get("personer") or {}, _nu(s, q)
        if skillnad := sorted(p for p in {*fore, *nu} if fore.get(p) != nu.get(p)):
            andrade[q["id"]] = (str(g.get("datum")), skillnad)
    return andrade, aldrig


def rader(s: Slakt) -> list[str]:
    andrade, aldrig = att_granska(s)
    ut = [f"fråga {i}: ändrat sedan {datum}: {', '.join(p)}" for i, (datum, p) in andrade.items()]
    if aldrig:
        ut.append(f"{len(aldrig)} öppna frågor är inte granskade än: {', '.join(aldrig)}")
    return ut


def markera(s: Slakt, idn: list[str]):
    aktiva = {q["id"]: q for q in s.fragor if q.get("status") in AKTIV}
    if idn == ["alla"]:
        idn = list(aktiva)
    if okanda := [i for i in idn if i not in aktiva]:
        sys.exit(f"Ingen öppen fråga heter {', '.join(okanda)}")
    sparat = {i: g for i, g in _sparat().items() if i in aktiva}
    for i in idn:
        sparat[i] = {"datum": _dt.date.today().isoformat(), "personer": _nu(s, aktiva[i])}
    text = "# Skrivs av system/scripts/granska.py. Ändra inte för hand.\n"
    text += "".join(f"{json.dumps(i)}: {json.dumps(g, ensure_ascii=False)}\n" for i, g in sorted(sparat.items()))
    FIL.write_text(text, encoding="utf-8")
    print(f"{len(idn)} frågor markerade som granskade.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--klar", nargs="+", metavar="ID", help="markera frågor som granskade, eller: alla")
    a = ap.parse_args()
    s = Slakt()
    if a.klar:
        return markera(s, a.klar)
    lista = rader(s)
    print("\n".join(lista) or "Inget att granska.")
    if lista:
        print("\nJämför bakgrund och nästa steg med personfilerna, rätta frågan och markera den med --klar.")


if __name__ == "__main__":
    main()
