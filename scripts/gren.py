#!/usr/bin/env python3
"""Skriv ut en grens anor och öppna frågor direkt ur data/, så att listorna aldrig behöver skrivas för hand.

    python3 system/scripts/gren.py                  # öppna frågor i alla grenar
    python3 system/scripts/gren.py morfar           # anorna i rak linje och grenens frågor med nästa steg
    python3 system/scripts/gren.py morfar --alla    # även syskon och de äldsta leden
"""
import argparse
import signal

from slakt import GRENAR, Slakt, artal, gren_namn

LED = 5  # så många generationer visas utan --alla


def levnad(p) -> str:
    fodd, dod = (artal((p.get(k) or {}).get("datum")) for k in ("fodd", "dod"))
    return f"{fodd or '?'}–{dod or ('' if p.get('levande') is True else '?')}"


def personrad(s, p) -> str:
    lank = (p.get("foraldrar") or {}).get("konfidens")
    return (f"- `{p['id']}` {s.visningsnamn(p)} ({levnad(p)}) · {p['_relation']}"
            + (f" · föräldrar: {lank}" if lank else " · föräldrar okända"))


def skriv_fragor(fragor, steg: bool):
    for q in fragor:
        print(f"- p{q.get('prioritet')} `{q['id']}` ({q['status']}{', fråga släkten' if q.get('fraga_slakten') else ''}): {q['fraga']}")
        for x in (q.get("nasta_steg") or []) if steg else []:
            print(f"    - {x}")
    if not fragor:
        print("Inga öppna frågor.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gren", nargs="?", choices=GRENAR)
    ap.add_argument("--alla", action="store_true", help="visa även syskon och de äldsta leden")
    a = ap.parse_args()
    s = Slakt()
    if not a.gren:
        for g in (*GRENAR, None):
            print(f"\n## {gren_namn(s.projekt, g) if g else 'Hela trädet'}")
            skriv_fragor(s.fragor_i_gren(g), steg=False)
        return
    personer = sorted((p for p in s.personer.values() if p["_gren"] == a.gren),
                      key=lambda p: (p["_generation"], not p["_ana"], p["_relation"], p["id"]))
    visas = [p for p in personer if a.alla or (p["_ana"] and p["_generation"] <= LED)]
    print(f"# {gren_namn(s.projekt, a.gren)}\n\n## Personer")
    for p in visas:
        print(personrad(s, p))
    if len(visas) < len(personer):
        print(f"({len(personer) - len(visas)} till: syskon och äldre led, visas med --alla)")
    print("\n## Öppna frågor och nästa steg")
    skriv_fragor(s.fragor_i_gren(a.gren), steg=True)


if __name__ == "__main__":
    if hasattr(signal, "SIGPIPE"):  # tål "gren.py morfar | head"
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    main()
