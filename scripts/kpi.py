"""Räknar om belopp från 1500 och framåt till dagens penningvärde.

Från 1914 används SCB:s "Konsumentprisindex (KPI)/Levnadskostnadsindex, juli 1914=100", årsmedeltal
1914–, tabell PR0101F/KPILevindexAr (system/data/kpi.yaml). Före 1914 används Edvinssons och Söderbergs serie,
utgiven av Riksbanken (system/data/kpi-historisk.yaml), där även de gamla myntens kurser finns.

    python3 system/scripts/kpi.py 5700 1930          # 5700 kr år 1930 i senaste årets penningvärde
    python3 system/scripts/kpi.py 5700 1930 1960     # ... i 1960 års penningvärde
    python3 system/scripts/kpi.py 450 1782 --valuta "riksdaler specie"
    python3 system/scripts/kpi.py --hamta            # uppdatera data/kpi.yaml från SCB:s API
"""
from __future__ import annotations

import json
import pathlib
import sys
import urllib.request

SYSTEM = pathlib.Path(__file__).resolve().parent.parent
FIL = SYSTEM / "data" / "kpi.yaml"  # gemensam för alla forskningsrepon
HISTORISK = SYSTEM / "data" / "kpi-historisk.yaml"
API = "https://api.scb.se/OV0104/v1/doris/sv/ssd/START/PR/PR0101/PR0101F/KPILevindexAr"
KALLA = ("SCB, Konsumentprisindex (KPI)/Levnadskostnadsindex utan direkta skatter och sociala "
         "förmåner, juli 1914=100, årsmedeltal (tabell PR0101F/KPILevindexAr)")
KALLA_HISTORISK = ("Rodney Edvinsson och Johan Söderberg, konsumentprisindex för Sverige, i Historical Monetary and Financial "
                   "Statistics for Sweden, volym I (Sveriges Riksbank 2010)")


def _yaml(fil: pathlib.Path) -> dict:
    if not fil.exists():
        return {}
    import yaml
    return yaml.safe_load(fil.read_text(encoding="utf-8")) or {}


def las() -> dict[int, float]:
    """Årsindex {år: index} från 1500 till senaste året. Tom ordbok om SCB:s serie saknas."""
    ny = {int(k): float(v) for k, v in (_yaml(FIL).get("index") or {}).items()}
    if not ny:
        return {}
    gammal = {int(k): float(v) for k, v in (_yaml(HISTORISK).get("index") or {}).items()}
    return {**{ar: v for ar, v in gammal.items() if ar < min(ny)}, **ny}


def mynt() -> dict[str, list[tuple[int, int, float]]]:
    """Myntenheterna: {namn: [(från år, till år, värde i årets huvudmynt)]}. Huvudmyntet är det prisserien följer:
    krona = riksdaler riksmynt = riksdaler riksgälds = riksdaler specie 1777–1788 = 18 daler kopparmynt = 72 mark."""
    d = _yaml(HISTORISK)
    m = {
        "mark": [(1500, 1623, 1 / 72)],
        "daler": [(1576, 1623, 4 / 72)],
        "daler kopparmynt": [(1624, 1788, 1 / 18)],
        "daler silvermynt": [(1633, 1642, 2 / 18), (1643, 1664, 2.5 / 18), (1665, 1788, 3 / 18)],
        "mark kopparmynt": [(1624, 1788, 1 / 72)],
        "riksdaler specie": [(int(a), int(a), v / 72) for a, v in (d.get("riksdaler_i_mark") or {}).items()]
        + [(1777, 1788, 1.0), (1835, 1873, 4.0)],
        "riksdaler riksgälds": [(1789, 1873, 1.0)],
        "riksdaler banco": [(1777, 1788, 1.0)] + [(int(a), int(a), 1 + v / 100) for a, v in (d.get("agio_banco") or {}).items()]
        + [(1804, 1873, 1.5)],
        "riksdaler riksmynt": [(1855, 1873, 1.0)],
        "kronor": [(1873, 9999, 1.0)],
    }
    return m


def huvudmynt(ar: int) -> str:
    return next(namn for fran, namn in ((1873, "kronor"), (1855, "riksdaler riksmynt"), (1789, "riksdaler riksgälds"),
                                        (1777, "riksdaler specie"), (1624, "daler kopparmynt"), (0, "mark")) if ar >= fran)


def varde(valuta: str, ar: int) -> float | None:
    """Vad en enhet av valutan var värd i årets huvudmynt. None om den inte användes då eller om kursen saknas."""
    return next((v for a, b, v in mynt().get(valuta, []) if a <= ar <= b), None)


def omrakna(belopp: float, fran_ar: int, till_ar: int | None = None, index: dict[int, float] | None = None,
            valuta: str | None = None) -> tuple[float, int] | None:
    """Belopp i fran_ar:s mynt uttryckt i till_ar:s huvudmynt (standard: kronor senaste året i serien).
    None om något av åren saknas i serien eller om valutan inte användes det året."""
    index = index if index is not None else las()
    if not index:
        return None
    till_ar = till_ar or max(index)
    fran_v, till_v = varde(valuta or huvudmynt(fran_ar), fran_ar), varde(huvudmynt(till_ar), till_ar)
    if fran_ar not in index or till_ar not in index or not fran_v or not till_v:
        return None
    return belopp * fran_v * index[till_ar] / index[fran_ar] / till_v, till_ar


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
    valuta = None
    if "--valuta" in argv[:-1]:
        i = argv.index("--valuta")
        valuta = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
        if valuta not in mynt():
            raise SystemExit(f"Okänd valuta '{valuta}'. Använd: {', '.join(mynt())}.")
    if len(argv) not in (2, 3):
        raise SystemExit(__doc__)
    belopp, fran = float(argv[0]), int(argv[1])
    till = int(argv[2]) if len(argv) == 3 else None
    valuta = valuta or huvudmynt(fran)
    r = omrakna(belopp, fran, till, valuta=valuta)
    if not r:
        index = las()
        if fran in index and varde(valuta, fran) is None:
            raise SystemExit(f"{valuta} användes inte år {fran}, eller så saknas kursen.")
        raise SystemExit(f"Året saknas i serien ({min(index)}–{max(index)})." if index else
                         "data/kpi.yaml saknas – kör: python3 system/scripts/kpi.py --hamta")
    v, ar = r
    print(f"{belopp:,.0f} {valuta} år {fran} ≈ {v:,.0f} {huvudmynt(ar)} i {ar} års penningvärde".replace(",", " "))


if __name__ == "__main__":
    main(sys.argv[1:])
