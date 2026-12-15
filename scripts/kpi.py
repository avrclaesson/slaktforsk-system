"""Inflationsomräkning med SCB:s konsumentprisindex (KPI).

Serien är SCB:s "Konsumentprisindex (KPI)/Levnadskostnadsindex, juli 1914=100", årsmedeltal
1914–, tabell PR0101F/KPILevindexAr. Den sparas i system/data/kpi.yaml så att bygget fungerar utan nät.

    python3 system/scripts/kpi.py 5700 1930          # 5700 kr år 1930 i senaste årets penningvärde
    python3 system/scripts/kpi.py 5700 1930 1960     # ... i 1960 års penningvärde
    python3 system/scripts/kpi.py --hamta            # uppdatera data/kpi.yaml från SCB:s API
"""
from __future__ import annotations

import json
import pathlib
import sys
import urllib.request

SYSTEM = pathlib.Path(__file__).resolve().parent.parent
FIL = SYSTEM / "data" / "kpi.yaml"  # gemensam för alla forskningsrepon
API = "https://api.scb.se/OV0104/v1/doris/sv/ssd/START/PR/PR0101/PR0101F/KPILevindexAr"
KALLA = ("SCB, Konsumentprisindex (KPI)/Levnadskostnadsindex utan direkta skatter och sociala "
         "förmåner, juli 1914=100, årsmedeltal (tabell PR0101F/KPILevindexAr)")


def las() -> dict[int, float]:
    """Årsindex {år: index}. Tom ordbok om filen saknas."""
    if not FIL.exists():
        return {}
    import yaml
    d = yaml.safe_load(FIL.read_text(encoding="utf-8")) or {}
    return {int(k): float(v) for k, v in (d.get("index") or {}).items()}


def omrakna(belopp: float, fran_ar: int, till_ar: int | None = None,
            index: dict[int, float] | None = None) -> tuple[float, int] | None:
    """Belopp i fran_ar:s kronor uttryckt i till_ar:s kronor (standard: senaste året i serien).
    None om något av åren saknas i serien."""
    index = index if index is not None else las()
    if not index:
        return None
    till_ar = till_ar or max(index)
    if fran_ar not in index or till_ar not in index:
        return None
    return belopp * index[till_ar] / index[fran_ar], till_ar


def hamta() -> None:
    req = urllib.request.Request(API, data=json.dumps({"query": [], "response": {"format": "json"}}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    rader = {int(x["key"][0]): float(x["values"][0]) for x in d["data"] if x["values"][0] not in ("..", "")}
    ut = [f"# Hämtad med: python3 system/scripts/kpi.py --hamta", f"kalla: \"{KALLA}\"", f"api: {API}",
          "bas: juli 1914 = 100", "index:"]
    ut += [f"  {ar}: {v:g}" for ar, v in sorted(rader.items())]
    FIL.write_text("\n".join(ut) + "\n", encoding="utf-8")
    print(f"Skrev {FIL.relative_to(SYSTEM)}: {min(rader)}–{max(rader)} ({len(rader)} år).")


def main(argv: list[str]) -> None:
    if argv[:1] == ["--hamta"]:
        hamta()
        return
    if len(argv) not in (2, 3):
        raise SystemExit(__doc__)
    belopp, fran = float(argv[0]), int(argv[1])
    till = int(argv[2]) if len(argv) == 3 else None
    r = omrakna(belopp, fran, till)
    if not r:
        index = las()
        raise SystemExit(f"Året saknas i serien ({min(index)}–{max(index)})." if index else
                         "data/kpi.yaml saknas – kör: python3 system/scripts/kpi.py --hamta")
    v, ar = r
    print(f"{belopp:,.0f} kr år {fran} ≈ {v:,.0f} kr i {ar} års penningvärde".replace(",", " "))


if __name__ == "__main__":
    main(sys.argv[1:])
