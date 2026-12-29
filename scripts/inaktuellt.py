"""Leta text som blivit inaktuell: det som skrivs för hand runt data/ och därför kan halka efter.

Körs av kontrollera.py. Raderna stoppar en commit (commitvakt.py) och GitHub-kontrollen. Kontrollen hittar bara det en maskin kan se
(datum, id, filer). Om texten i sak stämmer med data/ måste läsas, se steg 6 i skillen forska."""
from __future__ import annotations

import datetime as _dt
import fnmatch
import re

from slakt import GREN_MAPP, GRENAR, ROT, Slakt

AKTIV = ("öppen", "pågår")
PRIORITET = (1, 2, 3)
# Rubriker som hör hemma i fragor.yaml och skrivs ut av gren.py
DUBBLERAR = re.compile(r"^#+\s*(Öppet|Öppna frågor|Nästa (?:konkreta )?steg)\b", re.M | re.I)
ID_I_TEXT = re.compile(r"`([a-z0-9]+(?:[-_][a-z0-9]+)+)`")
SOKVAG = re.compile(r"(?<![\w/.-])((?:grenar|research|arkiv|bilder)/[\w./-]+\.[a-z0-9]+)(?![\w*])")


def _las(f) -> str:
    return f.read_text(encoding="utf-8") if f.is_file() else ""


def _poster(logg: str) -> list[tuple[str, str]]:
    """Loggens poster som (datum, text)."""
    delar = re.split(r"^## ", logg, flags=re.M)[1:]
    return [(m.group(), d) for d in delar if (m := re.match(r"\d{4}-\d{2}(?:-\d{2})?", d))]


def _kort(namn: list[str], n: int = 5) -> str:
    return ", ".join(namn[:n]) + (f" och {len(namn) - n} till" if len(namn) > n else "")


def _fragor(s: Slakt) -> list[str]:
    ut = []
    for q in s.fragor:
        i = q.get("id")
        if q.get("status") == "löst" and q.get("nasta_steg"):
            ut.append(f"fråga {i}: är löst men har {len(q['nasta_steg'])} nästa steg kvar – flytta det som "
                      "fortfarande ska göras till en öppen fråga och ta bort resten")
        if q.get("status") in AKTIV and not q.get("nasta_steg"):
            ut.append(f"fråga {i}: är {q['status']} men saknar nästa steg")
        if q.get("prioritet") not in PRIORITET:
            ut.append(f"fråga {i}: prioritet {q.get('prioritet')} (använd 1–3, eller status vilande)")
    return ut


def _grenar(s: Slakt) -> list[str]:
    ut = []
    status = {q.get("id"): q.get("status") for q in s.fragor}
    kanda = {*s.personer, *s.kallor, *status, *(a["id"] for a in s.artiklar), *(b.get("id") for b in s.bilder),
             *(x.get("id") for x in s.platser or [])}
    gemensam = _poster(_las(ROT / "research" / "logg.md"))
    for g in GRENAR:
        mapp = ROT / "grenar" / GREN_MAPP[g]
        namn = f"grenar/{GREN_MAPP[g]}"
        lage = _las(mapp / "LAGE.md")
        if not lage:
            continue  # att filen saknas rapporteras av validera()
        for m in DUBBLERAR.finditer(lage):
            ut.append(f"{namn}/LAGE.md: avsnittet \"{m.group(1)}\" dubblerar data/fragor.yaml – ta bort det, "
                      f"listan skrivs ut av gren.py {g}")
        for fil, text in (("LAGE.md", lage), ("CLAUDE.md", _las(mapp / "CLAUDE.md"))):
            for i in sorted(set(ID_I_TEXT.findall(text))):
                if i not in kanda:
                    ut.append(f"{namn}/{fil}: `{i}` finns inte i data/")
                elif fil == "LAGE.md" and status.get(i) == "löst":
                    ut.append(f"{namn}/{fil}: nämner frågan `{i}`, som är löst")
        # äldre än loggen? Gemensamma pass räknas när de nämner en person eller fråga i grenen
        i_grenen = {pid for pid, p in s.personer.items() if p["_gren"] == g} | {q.get("id") for q in s.fragor_i_gren(g)}
        datum = [d for d, _ in _poster(_las(mapp / "logg.md"))]
        datum += [d for d, text in gemensam if i_grenen & set(re.findall(r"`([a-z0-9_-]+)`", text))]
        m = re.search(r"Uppdaterad (\d{4}-\d{2}-\d{2})", lage)
        if datum and not m:
            ut.append(f"{namn}/LAGE.md: saknar raden *Uppdaterad ÅÅÅÅ-MM-DD.*")
        elif datum and max(datum) > m.group(1):
            ut.append(f"{namn}/LAGE.md: uppdaterad {m.group(1)}, men loggen har ett pass {max(datum)}")
        elif m and m.group(1) > (_dt.date.today() + _dt.timedelta(days=1)).isoformat():
            ut.append(f"{namn}/LAGE.md: datumet {m.group(1)} ligger i framtiden")
    return ut


def _filer() -> list[str]:
    ut = []
    texter = {f: _las(f) for mapp in ("data", "grenar", "research") for t in ("*.md", "*.yaml")
              for f in sorted((ROT / mapp).rglob(t))}
    allt = "\n".join(texter.values())
    monster = [m.rsplit("/", 1)[-1] for m in re.findall(r"[\w./-]*(?<!\*)\*(?!\*)[\w./-]*\.[a-z]{3,4}", allt)]
    for g in GRENAR:
        bilagor = ROT / "grenar" / GREN_MAPP[g] / "bilagor"
        losa = [f.name for f in sorted(bilagor.glob("*")) if f.is_file() and not f.name.startswith(".")
                and not re.search(rf"(?<![\w-]){re.escape(f.stem)}(?![\w-])", allt) and not any(fnmatch.fnmatch(f.name, m) for m in monster)]
        if losa:
            ut.append(f"grenar/{GREN_MAPP[g]}/bilagor: {len(losa)} filer nämns ingenstans – skriv in dem i källans anm "
                      f"eller i loggen: {_kort(losa)}")
    rot = _las(ROT / "CLAUDE.md")
    for f, text in {ROT / "CLAUDE.md": rot, **texter}.items():
        if f.name == "logg.md":
            continue  # loggen är historik och får nämna filer som flyttats
        for v in sorted(set(SOKVAG.findall(text))):
            if not (ROT / v).exists():
                ut.append(f"{f.relative_to(ROT)}: filen {v} finns inte")
    if rot:
        utanfor = [str(f.relative_to(ROT)) for mapp in ("data", "research") for f in sorted((ROT / mapp).glob("*"))
                   if not f.name.startswith(".") and str(f.relative_to(ROT)) not in rot]
        if utanfor:
            ut.append(f"CLAUDE.md: kartan nämner inte {_kort(utanfor, 10)}")
    return ut


def inaktuellt(s: Slakt) -> list[str]:
    return _fragor(s) + _grenar(s) + _filer()
