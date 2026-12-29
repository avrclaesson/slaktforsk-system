#!/usr/bin/env python3
"""Bygg den statiska sajten från data/ till _site/.

  python3 scripts/bygg.py            # fullständig version (privat bruk)
  python3 scripts/bygg.py --publik   # döljer levande personer, frågor och logg
  python3 scripts/bygg.py --serva    # bygg och visa sajten på http://localhost:8000, bara på den här datorn

--serva körs tills den stoppas. Medan den är igång räcker det att bygga om i ett annat kommando och ladda om sidan.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import shutil
import sys
import unicodedata

from slakt import (ARTIKELMARKOR, GREN_MAPP, GRENAR, LISTOR, ROT, SYSTEM, Slakt, artal, gedcom_datum, gren_namn, las_projekt,
                   ortsuppgifter, validera, visa_datum)
import kpi

UT = ROT / "_site"
PERSONNUMMER = re.compile(r"(?<![\w-])((?:19|20)?\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01]))[-+]\d{4}(?![\w-])")
# svenskt nummer: mobil, riktnummer med bindestreck, +46, eller ett nummer som börjar på 0 efter "tel". Äldre korta nummer räknas inte
TELEFON = re.compile(r"(?<![\w/.:-])(?:07\d[- ]?\d[\d ]{5,9}\d|0\d{1,3}-\d[\d ]{3,9}\d|\+46[\d ()-]{7,15}\d)(?![\w-])"
                     r"|(?<=tel)(?:\.|efon(?:nummer)?|nr)?:? ?0\d[\d -]{5,12}\d(?![\w-])", re.I)
E = html.escape
PROJEKT = las_projekt()


def rubriker(publik: bool, nagon_dold: bool) -> tuple[str, str]:
    """Sajtens titel och beskrivning. Den publika versionen tar aldrig fritexten i projekt.yaml när någon är dold,
    eftersom den brukar namnge probanden: ange publik_titel och publik_beskrivning i stället."""
    if publik and nagon_dold:
        return E(PROJEKT.get("publik_titel") or "Släktforskning"), E((PROJEKT.get("publik_beskrivning") or "").strip())
    return E(PROJEKT["titel"]), E(PROJEKT["beskrivning"].strip())


SAJT_TITEL, BESKRIVNING = rubriker(False, False)  # sätts om av Bygg
GREN_NAMN = {g: gren_namn(PROJEKT, g) for g in ("stam",) + GRENAR + ("övrigt",)}
KTYP = {"personlig": "Egen kännedom", "primär": "Primärkälla", "register": "Register/index",
        "sekundär": "Sekundärkälla", "ledtråd": "Ledtråd"}


def klass(s: str) -> str:
    s = unicodedata.normalize("NFD", s or "")
    return re.sub(r"\s+", "-", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def slug(s: str) -> str:
    s = re.sub(r"\(.*?\)", " ", s.lower())
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


# ---------------------------------------------------------------- mini-markdown
def markdown(text: str, sankning: int = 1) -> str:
    """Rubriker, listor, stycken, tabeller, **fet**, *kursiv*, `kod` och [länkar](url). `sankning`: hur många nivåer rubrikerna sänks.

    En tabell skrivs med | mellan cellerna och en rad |---|---| efter rubrikraden. En cell som börjar med = och ett tal får en
    stapel, i skala mot det största talet i tabellen: `=1400 kr`."""
    def inline(s):
        s = E(s, quote=False)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", s)
        return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', s)

    ut, lista, stycke, tabell = [], None, [], []

    def tom_tabell():
        if not tabell:
            return
        rader = [[c.strip() for c in re.split(r"\|(?![^\[]*\]\])", r.strip().strip("|"))] for r in tabell]
        tabell.clear()
        huvud, rader = rader[0], [r for r in rader[1:] if not all(re.fullmatch(r":?-+:?", c) for c in r)]

        def varde(c):
            m = re.match(r"=(\d[\d ]*)", c)
            return int(m.group(1).replace(" ", "")) if m else None

        storst = max((v for r in rader for c in r if (v := varde(c)) is not None), default=0) or 1

        def cell(c, rubrik, forst):
            v = varde(c)
            if forst:
                return f'<th scope="row">{inline(c)}</th>'
            if v is None:
                return f'<td data-rubrik="{E(rubrik)}">{inline(c)}</td>'
            stapel = f'<span class="stapel" style="--andel:{v / storst:.3f}"></span>' if v else ""
            return f'<td class="tal-kol" data-rubrik="{E(rubrik)}">{inline(c[1:])}{stapel}</td>'

        ut.append('<div class="tabell"><table><thead><tr>' + "".join(f'<th scope="col">{inline(c)}</th>' for c in huvud) + "</tr></thead><tbody>"
                  + "".join("<tr>" + "".join(cell(c, h, i == 0) for i, (c, h) in enumerate(zip(r, huvud))) + "</tr>" for r in rader)
                  + "</tbody></table></div>")

    def tom_stycke():
        if stycke:
            ut.append(f"<p>{inline(' '.join(stycke))}</p>")
            stycke.clear()

    def stang_lista():
        nonlocal lista
        if lista:
            ut.append(f"</{lista}>")
            lista = None

    for rad in text.splitlines():
        if rad.startswith("|"):
            tom_stycke(); stang_lista(); tabell.append(rad)
            continue
        tom_tabell()
        m_h = re.match(r"^(#{1,4})\s+(.*)", rad)
        m_l = re.match(r"^\s*([-*]|\d+\.)\s+(.*)", rad)
        if m_h:
            tom_stycke(); stang_lista()
            n = len(m_h.group(1)) + sankning
            ut.append(f"<h{n}>{inline(m_h.group(2))}</h{n}>")
        elif m_l:
            tom_stycke()
            typ = "ol" if m_l.group(1)[0].isdigit() else "ul"
            if lista != typ:
                stang_lista(); ut.append(f"<{typ}>"); lista = typ
            ut.append(f"<li>{inline(m_l.group(2))}</li>")
        elif not rad.strip():
            tom_stycke(); stang_lista()
        elif lista and rad.startswith("  "):
            ut[-1] = ut[-1][:-5] + " " + inline(rad.strip()) + "</li>"
        else:
            stang_lista(); stycke.append(rad.strip())
    tom_stycke(); stang_lista(); tom_tabell()
    return "\n".join(ut)


# ---------------------------------------------------------------- sidmall
MENY = [("index.html", "Träd"), ("karta.html", "Karta"), ("artiklar/index.html", "Artiklar"), ("personer/index.html", "Personer"), ("namn.html", "Namn"), ("fragor.html", "Frågor"),
        ("grenar.html", "Grenar"), ("bilder.html", "Bilder"), ("kallor.html", "Källor"), ("logg.html", "Logg"),
        ("omraknare.html", "Omräknare")]


def sida(titel: str, innehall: str, aktiv: str, djup: int = 0, publik: bool = False,
         bred: bool = False, huvud: str = "") -> str:
    up = "../" * djup
    sajt = SAJT_TITEL
    meny = []
    for href, namn in MENY:
        if publik and href in ("fragor.html", "grenar.html", "logg.html"):
            continue
        if href == "bilder.html" and not (ROT / "data" / "bilder.yaml").exists():
            continue
        if href == "artiklar/index.html" and not any((ROT / "data" / "artiklar").glob("*.md")):
            continue
        cur = ' aria-current="page"' if href == aktiv else ""
        meny.append(f'<li><a href="{up}{href}"{cur}>{namn}</a></li>')
    return f"""<!doctype html>
<html lang="sv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="robots" content="noindex, nofollow">
<title>{E(titel)} – {sajt}</title>
<meta name="claude:search" content="Släktforskningssajt med ett interaktivt släktträd i fyra grenar, en karta med tidslinje över släktens platser, en sida per person med källor och säkerhetsgrad, öppna forskningsfrågor, källförteckning och forskningslogg. Ett anträd och dataregister för genealogi.">
<link rel="stylesheet" href="{up}assets/stil.css">
{huvud}
</head>
<body>
<header class="sidhuvud">
  <a class="titel" href="{up}index.html">{sajt}</a>
  <nav aria-label="Huvudmeny"><ul>{''.join(meny)}</ul></nav>
</header>
<main{' class="bred"' if bred else ''}>
{innehall}
</main>
<footer class="sidfot">Byggd {dt.date.today().isoformat()} från data/ i repot.
{'Levande personer är dolda så långt det går automatiskt.' if publik else ''}</footer>
</body>
</html>
"""


def mark(konf: str | None) -> str:
    if not konf:
        return ""
    return f'<span class="mark {klass(konf)}">{E(konf)}</span>'


# ---------------------------------------------------------------- byggare
class Bygg:
    def __init__(self, publik: bool):
        self.s = Slakt()
        self.publik = publik
        self.P = self.s.personer
        self.dold = {pid for pid, p in self.P.items() if publik and self.s.ar_levande(p)}
        global SAJT_TITEL, BESKRIVNING
        SAJT_TITEL, BESKRIVNING = rubriker(publik, bool(self.dold))
        # dolda personers id kan innehålla namnet, så i publicerade filer får de ett löpnummer
        self.pubid = {pid: pid for pid in self.P} | {pid: f"levande-{i + 1}" for i, pid in enumerate(sorted(self.dold))}
        self.bilder, self.okopplade = {}, []
        nycklar = {pid: {pid, slug(p["namn"])} for pid, p in self.P.items()}
        kanda = set().union(*nycklar.values())
        self.kpi = kpi.las()
        # bilder i registret (data/bilder.yaml); bilder med en dold person tas inte med
        self.register = [b for b in self.s.bilder if not self.dold & set(b.get("personer") or [])]
        # bilder utan namngivna personer får taggar från filmens händelser (data/handelser.yaml)
        self.bildtaggar, self.bildskal = {}, {}
        for h in self.s.handelser:
            if h.get("bild") and not self.dold & set(h.get("personer") or []):
                self.bildskal.setdefault(h["bild"], []).append(h)
                l = self.bildtaggar.setdefault(h["bild"], [])
                l += [x for x in h.get("personer") or [] if x not in l]
        registrerade = {b["fil"] for b in self.s.bilder if b.get("fil")}
        self.dolda_filer = registrerade - {b["fil"] for b in self.register if b.get("fil")}
        bdir = ROT / "bilder"
        if bdir.exists():
            for f in sorted(bdir.iterdir()):
                if f.name not in registrerade and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                    # "Anna Berg.jpg" räknas som anna-berg. anna-2.jpg hör till anna, men anna_1990.jpg till anna_1990 om hen finns
                    hela = [f.stem.lower(), slug(f.stem)]
                    utan = [re.sub(r"[-_ ]?\d+$", "", x) for x in hela]
                    self.bilder.setdefault(next((x for x in hela + utan if x in kanda), utan[1]), []).append(f.name)
        if publik:  # bara foton som säkert hör till en synlig person, aldrig okopplade
            dolda = set().union(*(nycklar[x] for x in self.dold))
            self.okopplade = sorted(n for k, v in self.bilder.items() if k not in kanda for n in v)
            self.bilder = {k: v for k, v in self.bilder.items() if k in kanda - dolda}

    # -------------------------------------------------------- hjälp
    def namn(self, pid):
        return "Levande person" if pid in self.dold else self.s.visningsnamn(self.P[pid])

    def lank(self, pid, djup=1):
        if pid in self.dold:
            return "Levande person"
        p = self.P[pid]
        up = "../" * (djup - 1) if djup else "personer/"
        href = f"{up}{pid}.html" if djup else f"personer/{pid}.html"
        return f'<a href="{href}">{self.s.visningsnamn_html(p)}</a>'

    def kallor_for(self, p):
        """Alla käll-id som någon uppgift om personen hänvisar till."""
        fakta = [p.get(k) or {} for k in ("fodd", "dod", "begravd", "foraldrar")]
        fakta += [v for lista in LISTOR for v in p.get(lista) or []]
        ids = {k for f in fakta for k in f.get("kalla") or []} | set(p.get("kallor") or [])
        return {k for k in ids if k in self.s.kallor}

    def citerad(self):
        """{käll-id: {person-id}} för synliga personer."""
        ut = {k: set() for k in self.s.kallor}
        for pid, p in self.P.items():
            if pid not in self.dold:
                for k in self.kallor_for(p):
                    ut[k].add(pid)
        return ut

    def kallor_html(self, ids, djup=1):
        if not ids:
            return '<span class="dov">–</span>'
        up = "../" * djup
        return ", ".join(f'<a href="{up}kallor.html#{E(k)}">{E(self.s.kallor[k]["titel"])}</a>'
                         for k in ids if k in self.s.kallor)

    def ar(self, p):
        b = artal((p.get("fodd") or {}).get("datum"))
        d = artal((p.get("dod") or {}).get("datum")) or artal((p.get("begravd") or {}).get("datum"))
        if b is None and d is None:
            return ""
        return f"{b or '?'}–{d or ''}"

    def foton(self, p):
        return list(dict.fromkeys(self.bilder.get(slug(p["namn"]), []) + self.bilder.get(p["id"], [])))

    @staticmethod
    def bildtid(b):
        """När fotot togs: fritexten i `taget`, annars `datum`."""
        return b.get("taget") or (visa_datum(b["datum"]) if b.get("datum") else "")

    def bild_html(self, b, djup=1, personer=False):
        """Bild med bildtext, fotograf, museum och licens. Utan fil: en länk till museets sida."""
        up = "../" * djup
        ruta = (f'<img src="{up}bilder/{E(b["fil"])}" alt="{E(b["titel"])}" loading="lazy">' if b.get("fil")
                else f'<a class="extern" href="{E(b["url"])}">Öppna bilden på museets sida</a>')
        rad = " · ".join(E(str(x)) for x in (b["upphov"], b["licens"]) if x)
        kalla = f' · <a href="{E(b["url"])}">Originalet</a>' if b.get("fil") and b.get("url") else ""
        tid = self.bildtid(b)
        anm = f'<p class="nar">{E("Taget " + tid if tid else "Året är inte känt")}</p>' + (f'<p>{E(b["anm"])}</p>' if b.get("anm") else "")
        band = etikett = taggar = ""
        if personer:
            grenar = self.bildgrenar(b)
            if grenar:
                band = f'<div class="grenband">{"".join(f"""<span class="gren {g}"></span>""" for g in grenar)}</div>'
                etikett = f'<p class="etikett">{" och ".join(E(GREN_NAMN[g]) for g in grenar)}</p>'
            if not b.get("personer"):
                skal = [b["skal"]] if b.get("skal") else [
                    f'{visa_datum(h["datum"])}: {h["titel"]}. {h["text"].strip()}' for h in self.bildskal.get(b["id"], [])]
                if skal:
                    anm += '<p class="taggrubrik">Därför är bilden med</p>' + "".join(f"<p>{E(x)}</p>" for x in skal)
            vilka = [x for x in b.get("personer") or self.bildtaggar.get(b["id"], []) if x not in self.dold]
            if vilka:
                lista = "".join(f'<li><a href="{up}personer/{x}.html"><span class="gren {E(self.P[x]["_gren"])}"></span>'
                                f'{self.s.visningsnamn_html(self.P[x])}<span class="vem">{E(self.s.slaktskap(x, self.dold))}</span></a></li>' for x in vilka)
                taggar = f'<p class="taggrubrik">{"Personer" if b.get("typ") == "dokument" else "På bilden" if b.get("personer") else "Släktkoppling"}</p><ul class="taggar">{lista}</ul>'
        belagg = self.belagg_html(b.get("kalla") or [], up) if personer else ""
        return (f'<figure class="bild">{band}{ruta}<figcaption>{etikett}<strong>{E(b["titel"])}</strong>{anm}'
                f'{taggar}<small>{rad}{kalla}</small>{belagg}</figcaption></figure>')

    def belagg_html(self, ids, up=""):
        """Diskret källrad: källornas korta namn, med länk till källan eller till dess rad på källsidan."""
        lankar = [f'<a href="{E(k["url"]) if k.get("url") else f"{up}kallor.html#{E(i)}"}">{E(k.get("kort") or k["titel"])}</a>'
                  for i, k in ((i, self.s.kallor[i]) for i in ids if i in self.s.kallor)]
        return f'<small>{"Källa" if len(lankar) == 1 else "Källor"}: {", ".join(lankar)}</small>' if lankar else ""

    def bildgrenar(self, b):
        """Bildens grenar: fältet gren, annars grenarna för personerna på bilden eller i filmens händelse."""
        egen = b.get("gren") or []
        if egen:
            return [egen] if isinstance(egen, str) else list(egen)
        har = {self.P[x]["_gren"] for x in b.get("personer") or self.bildtaggar.get(b["id"], []) if x not in self.dold}
        return [g for g in GRENAR if g in har]

    # -------------------------------------------------------- artiklar
    def artikellank(self, pid, text=None):
        return f'<a href="../personer/{pid}.html">{E(text) if text else self.s.visningsnamn_html(self.P[pid])}</a>'

    def led_html(self, pid):
        """Linjen från en ana fram till det sista ledet som inte är en levande person, med belägg per led."""
        led = [self.s.proband]
        for roll in self.P[pid]["_vag"]:
            led.append(self.P[led[-1]]["foraldrar"][roll])
        led = [x for x in reversed(led) if not self.s.ar_levande(self.P[x])]
        rader = []
        for i, x in enumerate(led):
            p, konf = self.P[x], (self.P[led[i]].get("foraldrar") or {}).get("konfidens") if i else None
            rader.append(f'<li class="{klass(konf) if konf else "forst"}">{self.artikellank(x)} <span class="dov">{E(self.ar(p))}</span> {mark(konf)}</li>')
        return (f'<figure class="led"><figcaption>Linjen led för led. Märket visar hur väl släktskapen med ledet ovanför är belagd.</figcaption>'
                f'<ol>{"".join(rader)}</ol></figure>')

    def anor_html(self, pid):
        """Antavla i en artikel: personen med tre led bakåt, som nästlade listor. Senaste yrket står under namnet."""
        def ruta(x, roll, djup):
            p, f = self.P[x], self.P[x].get("foraldrar") or {}
            yrke = (p.get("yrke") or [{}])[-1].get("titel", "")
            barn = "".join(ruta(f[r], (roll + " " + r).strip(), djup - 1) for r in ("far", "mor")
                           if djup and f.get(r) and not self.s.ar_levande(self.P[f[r]]))
            namn = {"far far": "farfar", "far mor": "farmor", "mor far": "morfar", "mor mor": "mormor"}
            delar = roll.split()
            ord_ = [namn[" ".join(delar[i:i + 2])] if len(delar[i:i + 2]) == 2 else delar[i] for i in range(0, len(delar), 2)]
            etikett = " ".join([o + "s" if i < len(ord_) - 1 and not o.endswith("s") else o for i, o in enumerate(ord_)]).capitalize()
            return (f'<li><div class="anruta">' + (f'<span class="dov">{etikett}</span> ' if roll else "")
                    + f'{self.artikellank(x)}<small>{E(self.ar(p))}</small>' + (f'<small>{E(yrke)}</small>' if yrke else "")
                    + "</div>" + (f"<ul>{barn}</ul>" if barn else "") + "</li>")
        return (f'<figure class="anor"><figcaption>Antavla för {self.s.visningsnamn_html(self.P[pid])}, tre led bakåt.</figcaption>'
                f'<ul>{ruta(pid, "", 3)}</ul></figure>')

    def artikelsida(self, a):
        reg = {b["id"]: b for b in self.register}
        noter = a["fotnoter"]

        def byt(m):
            bild, person, text, kalla, typ, ana = m.groups()
            if bild:
                return self.artikelbild(reg[bild]) if bild in reg else ""
            if person:
                return self.artikellank(person, text)
            if kalla:
                n = noter.index(kalla) + 1
                return f'<sup class="not"><a href="#k{n}" aria-label="Källa {n}">{n}</a></sup>'
            return self.led_html(ana) if typ == "led" else self.anor_html(ana)

        brod = re.sub(r"<p>((?:<figure.*?</figure>\s*)+)</p>", r"\1", ARTIKELMARKOR.sub(byt, markdown(a["brod"], 0)), flags=re.S)
        kallor = "".join(
            f'<li id="k{i}">' + (f'<a href="{E(k["url"])}" rel="noopener">{E(k["titel"])}</a>' if k.get("url") else E(k["titel"]))
            + f' <span class="dov">{KTYP.get(k.get("typ"), "")}</span></li>'
            for i, k in enumerate((self.s.kallor[x] for x in noter), 1))
        grenar = a.get("gren") or []
        inner = f"""<article class="artikel">
<div class="grenband">{"".join(f'<span class="gren {g}"></span>' for g in grenar)}</div>
<p class="etikett">{" och ".join(E(GREN_NAMN[g]) for g in grenar)}</p>
<h1>{E(a["titel"])}</h1>
<p class="ingress">{E(a["ingress"])}</p>
{self.artikelbild(reg[a["bild"]]) if a.get("bild") in reg else ""}
{brod}
<section class="noter"><h2>Källor</h2><ol>{kallor}</ol></section>
<p><a href="index.html">Alla artiklar</a></p>
</article>"""
        return sida(a["titel"], inner, "artiklar/index.html", 1, self.publik)

    def artiklar_om(self, pid):
        """Rad på personsidan med artiklarna som nämner personen."""
        l = [a for a in self.s.artiklar if pid in a["lankar"] + a["leder"]]
        return ("<p><strong>Läs mer:</strong> " + ", ".join(f'<a href="../artiklar/{a["id"]}.html">{E(a["titel"])}</a>' for a in l) + "</p>") if l else ""

    def artikelbild(self, b):
        rad = " · ".join(E(str(x)) for x in (self.bildtid(b), b["upphov"], b["licens"]) if x)
        kalla = f' · <a href="{E(b["url"])}">Originalet</a>' if b.get("url") else ""
        return (f'<figure class="abild{" dokument" if b.get("typ") else ""}"><img src="../bilder/{E(b["fil"])}" alt="{E(b["titel"])}" loading="lazy">'
                f'<figcaption>{E(b["titel"])}. {E(b.get("anm") or "")}<small>{rad}{kalla}</small></figcaption></figure>')

    def artikelindex(self):
        reg = {b["id"]: b for b in self.register}
        kort = []
        for a in self.s.artiklar:
            b = reg.get(a.get("bild"))
            grenar = a.get("gren") or []
            kort.append(f"""<li><a href="{a['id']}.html"><span class="grenband">{"".join(f'<span class="gren {g}"></span>' for g in grenar)}</span>
{f'<img src="../bilder/{E(b["fil"])}" alt="" loading="lazy">' if b else ""}
<span class="text"><span class="etikett">{" och ".join(E(GREN_NAMN[g]) for g in grenar)}</span><strong>{E(a["titel"])}</strong><span>{E(a["ingress"])}</span></span></a></li>""")
        return sida("Artiklar", f"""<h1>Artiklar</h1>
<p class="ingress">Berättelser om släkterna i trädet. Siffrorna i texten leder till källorna längst ner på varje sida.</p>
<ul class="artiklar">{"".join(kort)}</ul>""", "artiklar/index.html", 1, self.publik)

    def bildsida(self):
        dok = [b for b in self.register if b.get("typ") == "dokument"]
        slakt = [b for b in self.register if b.get("personer") and b not in dok]
        ovr = [b for b in self.register if not b.get("personer") and b not in dok]
        delar = "".join(f'<h2>{r}</h2><div class="bilder">{"".join(self.bild_html(b, 0, True) for b in l)}</div>'
                        for r, l in (("Människor och hem", slakt), ("Platser i släktens historia", ovr), ("Ur kyrkböckerna", dok)) if l)
        return sida("Bilder", f"""<h1>Bilder</h1>
<p>Foton ur museernas samlingar. Platsbilderna är ofta tagna långt efter händelserna; under titeln står när fotot togs.
Färgen visar vilken gren bilden hör till, och namnen leder till personernas sidor. Under namnet står hur personen är släkt.</p>
{delar}""", "bilder.html", 0, self.publik)

    def sortering(self, p):
        return (list(GRENAR + ("stam",)).index(p["_gren"]) if p["_gren"] in GRENAR + ("stam",) else 9,
                99 if p.get("_generation") is None else p["_generation"], p["namn"])

    # -------------------------------------------------------- data.json för trädet
    def livshistoria(self, p):
        """Bostad, yrke, ekonomi och utbildning som (rubrik, fakta, text) i tidsordning."""
        def kr(x, valuta=None):
            return f"{x:,.0f}".replace(",", " ") + f" {valuta if valuta and valuta != 'kronor' else 'kr'}"
        hist = []
        for y in p.get("yrke") or []:
            v = y.get("titel", "") + (f", {y['arbetsgivare']}" if y.get("arbetsgivare") else "")
            hist.append(("Yrke", y, v))
        for b in p.get("bostad") or []:
            v = ", ".join(x for x in (b.get("adress"), b.get("forsamling"), b.get("ort")) if x)
            hist.append(("Bostad", b, v))
        for e in p.get("ekonomi") or []:
            delar_ = []
            ar_e = artal(e.get("datum"))
            for nyckel, namn in (("inkomst", "inkomst"), ("formogenhet", "förmögenhet")):
                if e.get(nyckel) is None:
                    continue
                val = e.get("valuta")
                txt = f"{namn} {kr(e[nyckel], val)}" if val or not ar_e or ar_e >= 1873 else f"{namn} {e[nyckel]} (okänt mynt)"
                r = kpi.omrakna(e[nyckel], ar_e, index=self.kpi, valuta=val) if ar_e and (val or ar_e >= 1873) else None
                if r:
                    txt += f" (≈ {kr(r[0])} i {r[1]} års penningvärde)"
                delar_.append(txt)
            hist.append(("Ekonomi", e, ", ".join(delar_) or "–"))
        for u in p.get("utbildning") or []:
            hist.append(("Utbildning", u, u.get("titel", "")))
        hist.sort(key=lambda h: (artal(h[1].get("datum")) is None, artal(h[1].get("datum")) or 0))
        return hist

    def trad_json(self):
        ut = []
        for pid, p in self.P.items():
            dold = pid in self.dold
            fr = [] if self.publik else [{"id": f["id"], "fraga": f["fraga"]} for f in self.s.fragor_for(pid)]
            ut.append({
                "id": self.pubid[pid], "kon": p["kon"],
                "namn": "Levande person" if dold else self.s.visningsnamn(p),
                "namn_html": "Levande person" if dold else self.s.visningsnamn_html(p),
                "relation": p["_relation"], "gren": p["_gren"],
                "ar": "" if dold else self.ar(p),
                "ort": "" if dold else p.get("ort", ""),
                "fodd": "" if dold else " ".join(x for x in [visa_datum((p.get("fodd") or {}).get("datum")),
                                                              (p.get("fodd") or {}).get("ort", "")] if x),
                "dod": "" if dold else visa_datum((p.get("dod") or {}).get("datum")),
                "konfidens": "" if dold else self.s.konfidens(p),
                "platshallare": bool(p.get("platshallare")),
                "stamfader": "" if dold else self.s.stamtext(p),
                "vagar": [[self.pubid[x] for x in v] for v in self.s.vagar(p)], "delar": self.s.delar_linjer(p),
                "sammanfattning": "" if dold else (p.get("anteckning") or "").strip().split("\n")[0],
                "tilltal": "" if dold else p.get("tilltal", ""),
                "fodd_namn": "" if dold else p.get("fodd_namn", ""),
                "begravd": "" if dold else " ".join(x for x in [visa_datum((p.get("begravd") or {}).get("datum")),
                                                                 (p.get("begravd") or {}).get("ort", "")] if x),
                "vigsel": [] if dold else [{"datum": visa_datum(v.get("datum")), "med": self.pubid.get(v.get("med"), "")}
                                           for v in p.get("vigsel") or []],
                "liv": [] if dold else [{"ar": visa_datum(f.get("datum")), "typ": r, "text": v,
                                         "konfidens": f.get("konfidens", "")}
                                        for r, f, v in self.livshistoria(p)],
                "fragor": fr,
                "kallor": [] if dold else sorted(self.kallor_for(p)),
                "sida": "" if dold else f"personer/{pid}.html",
                "foraldrar": [self.pubid[x] for x in self.s.foraldrar(pid)],
                "barn": [self.pubid[x] for x in p["_barn"]], "partner": [self.pubid[x] for x in p["_partner"]],
                "sortering": self.sortering(p)[0] * 1000 + self.sortering(p)[1],
            })
        start = self.s.proband
        if start in self.dold:
            synliga = [p for p in self.P.values() if p["id"] not in self.dold and p["_ana"] and not p.get("platshallare")]
            if synliga:  # annars (t.ex. nytt uppdrag med bara levande) visas probanden anonymt
                start = min(synliga, key=lambda p: p["_generation"])["id"]
        antal = self.citerad()
        kallor = [{"id": k, "titel": kk["titel"], "kort": kk.get("kort") or kk["titel"],
                   "typ": KTYP.get(kk.get("typ"), kk.get("typ", "")), "url": kk.get("url", ""), "antal": len(antal[k])}
                  for k, kk in self.s.kallor.items() if antal[k]]
        kallor.sort(key=lambda k: (-k["antal"], k["kort"]))
        return {"start": self.pubid.get(start), "personer": ut, "kallor": kallor}

    # -------------------------------------------------------- karta.json
    def uppskattade_ar(self):
        """Födelseår per person. Saknas det räknas det fram från barn (−30 år), föräldrar (+30 år)
        eller partner, och markeras som uppskattat: {id: (år, uppskattat)}."""
        ar = {pid: (a, False) for pid, p in self.P.items() if (a := artal((p.get("fodd") or {}).get("datum")))}
        andrat = True
        while andrat:
            andrat = False
            for pid, p in self.P.items():
                if pid in ar:
                    continue
                kand = ([min(ar[b][0] for b in p["_barn"] if b in ar) - 30] if any(b in ar for b in p["_barn"]) else
                        [max(ar[f][0] for f in self.s.foraldrar(pid) if f in ar) + 30]
                        if any(f in ar for f in self.s.foraldrar(pid)) else
                        [ar[x][0] for x in p["_partner"] if x in ar])
                if kand:
                    ar[pid] = (kand[0], True)
                    andrat = True
        return ar

    @staticmethod
    def fore(datum):
        """Årtal för tidslinjen. "före 1904" räknas som 1903, så att uppgiften ligger före ett belagt 1904."""
        a = artal(datum)
        return a - 1 if a and str(datum).startswith("före") else a

    def filmscener(self, pa_kartan):
        """Filmen som en lista scener, med färgförklaring först. Med data/film.yaml: agenda, sedan varje kapitel (inledning, händelser i tidsordning,
        slutkort med linjen till probanden) och sist hur grenarna möts. Utan den: alla händelser i tidsordning."""
        def kort(x):
            p = self.P[x]
            ord_ = p["namn"].split()
            tilltal = p["tilltal"] if p.get("tilltal") and self.s.tilltal_i_namn(p) else ord_[0]
            return {"namn_html": self.s.visningsnamn_html(p), "kort": p.get("kortnamn") or f"{tilltal} {ord_[-1]}", "sida": f"personer/{x}.html", "gren": p["_gren"], "gen": p["_generation"]}

        bilder = {b["id"]: {"fil": f'bilder/{b["fil"]}', "titel": b["titel"], "rad": " · ".join(str(x) for x in (
                  self.bildtid(b), b["upphov"], b["licens"]) if x)} for b in self.register if b.get("fil")}
        handelser = [{"typ": "handelse", "bild": bilder.get(h.get("bild")), "kap": h.get("kapitel"), "ar": artal(h["datum"]), "datum": visa_datum(h["datum"]),
                      "titel": h["titel"], "text": h["text"].strip(), "platser": h.get("platser") or [],
                      "personer": [x for x in h.get("personer") or [] if x in pa_kartan],
                      "gren": next((self.P[x]["_gren"] for x in h.get("personer") or []), "stam"), "konf": h["konfidens"], "kort": bool(h.get("kort"))}
                     for h in sorted(self.s.handelser, key=lambda h: (artal(h["datum"]), str(h["datum"])))
                     if not self.dold & set(h.get("personer") or [])]
        F = self.s.film
        delar = [(k, [h for h in handelser if h["kap"] == k["id"]]) for k in F.get("kapitel") or []]
        delar = [(k, l) for k, l in delar if l]
        tom = {"platser": [], "personer": [], "konf": "bekräftad"}
        scener = [tom | {"typ": "farger", "kap": None, "gren": "stam", "titel": "Färgerna visar släktens grenar", "text": ""}] if handelser else []
        if not delar:
            return scener + [h | {"kap": None} for h in handelser], []
        scener += [tom | {"typ": "agenda", "kap": None, "gren": "stam", "titel": F.get("titel") or "Så går filmen", "text": (F.get("text") or "").strip()}]
        kapitel = []
        for n, (k, l) in enumerate(delar):
            gren = k.get("gren") or l[0]["gren"]
            kapitel.append({"titel": k["titel"], "gren": gren, "sida": f"{gren.capitalize()}s sida" if gren in GRENAR else "",
                            "fran": l[0]["ar"], "till": l[-1]["ar"], "scen": len(scener)})
            pl = list(dict.fromkeys(x for h in l for x in h["platser"]))
            scener.append(tom | {"typ": "kapitel", "kap": n, "gren": gren, "ar": l[0]["ar"], "titel": k["titel"], "text": k["text"].strip(), "platser": pl})
            scener += [h | {"kap": n} for h in l]
            led = [kort(x) for x in k.get("personer") or [] if x not in self.dold]
            if k.get("slut") or len(led) > 1:
                scener.append(tom | {"typ": "slut", "kap": n, "gren": gren, "ar": l[-1]["ar"], "titel": "Så når linjen fram" if not self.publik else "Så går linjen",
                                     "text": (k.get("slut") or "").strip(), "led": led})
        # sista scenen: far- och morföräldrarna, föräldrarna och probanden (eller personerna i slut.personer, t.ex. med syskon)
        rader, rad = [], [next(x for x, p in self.P.items() if p["_relation"] == "Proband")]
        for _ in range(3):
            rader.insert(0, rad)
            rad = [f for x in rad for f in self.s.foraldrar(x)]
        rader[-1] = (F.get("slut") or {}).get("personer") or rader[-1]
        if [len(r) for r in rader[:2]] == [4, 2] and not self.dold & {x for r in rader for x in r}:
            S = F.get("slut") or {}
            scener.append(tom | {"typ": "final", "kap": None, "gren": "stam", "ar": dt.date.today().year, "titel": S.get("titel") or "Här möts linjerna",
                                 "text": (S.get("text") or "").strip(), "trad": [[kort(x) for x in r] for r in rader]})
        return scener, kapitel

    def kart_json(self):
        """Platser, händelser och flyttar mellan generationer. Dolda personer tas inte med alls."""
        typ_namn = {"fodd": "Född", "dod": "Död", "begravd": "Begravd", "vigsel": "Vigsel", "sambo": "Sambo", "bostad": "Bosatt",
                    "yrke": "Yrke", "ekonomi": "Ekonomi", "utbildning": "Utbildning", "ort": "Hemort"}
        ar = self.uppskattade_ar()
        personer, handelser, hem = {}, [], {}
        for pid, p in self.P.items():
            if pid in self.dold:
                continue
            egna = []
            for typ, f, texter in ortsuppgifter(p):
                plats, exakt = self.s.hitta_plats(*texter)
                if plats:
                    egna.append({"p": pid, "plats": plats, "typ": typ_namn[typ], "ar": self.fore(f.get("datum")),
                                 "datum": visa_datum(f.get("datum")), "ort": next(t for t in texter if t),
                                 "konf": f.get("konfidens", ""), "exakt": exakt})
            # personens allmänna ort tillför inget om samma plats redan har en egen uppgift
            egna = [h for h in egna if h["typ"] != "Hemort"
                    or not any(g is not h and g["plats"] == h["plats"] for g in egna)]
            if not egna:
                continue
            rang = {"Född": 0, "Hemort": 1, "Bosatt": 2}
            hem[pid] = min(egna, key=lambda h: (rang.get(h["typ"], 3), h["ar"] or 9999))["plats"]
            handelser += egna
            f, uppsk = ar.get(pid, (None, True))
            d = artal((p.get("dod") or {}).get("datum")) or artal((p.get("begravd") or {}).get("datum"))
            slut = d or (None if f is None else dt.date.today().year if self.s.ar_levande(p) else f + 75)
            personer[pid] = {"namn": self.s.visningsnamn(p), "namn_html": self.s.visningsnamn_html(p), "gren": p["_gren"], "rel": p["_relation"], "gen": p["_generation"], "ar": self.ar(p),
                             "f": f, "d": slut, "uppsk": uppsk, "hem": hem[pid],
                             "sida": f"personer/{pid}.html"}
        flyttar = []
        for pid in hem:
            for x in self.s.foraldrar(pid):
                if x in hem and hem[x] != hem[pid]:
                    flyttar.append({"fran": hem[x], "till": hem[pid], "p": pid, "foralder": x,
                                    "gren": self.P[x]["_gren"], "ar": ar.get(pid, (None,))[0],
                                    "konf": (self.P[pid].get("foraldrar") or {}).get("konfidens", "")})
        film, kapitel = self.filmscener(personer)
        anvanda = {h["plats"] for h in handelser} | {x for h in film for x in h["platser"]}
        platser = [{k: x[k] for k in ("id", "namn", "lat", "lon", "precision", "anm") if k in x} for x in self.s.platser or []
                   if x["id"] in anvanda]
        kort = {g: g.capitalize() + (f" · {PROJEKT['grenar'][g]}" if PROJEKT["grenar"].get(g) else "") for g in GRENAR}
        grenar = [{"id": g, "kort": kort.get(g, "Närmast" if g == "stam" else "Övriga")} for g in ("stam",) + GRENAR + ("övrigt",)
                  if any(q["gren"] == g for q in personer.values())]
        return {"platser": platser, "personer": personer, "handelser": handelser, "flyttar": flyttar, "grenar": grenar,
                "film": film, "kapitel": kapitel}

    def kartsida(self):
        if not self.s.platser:
            return sida("Karta", "<h1>Karta</h1><p>Inga platser ännu. Lägg in dem i <code>data/platser.yaml</code>.</p>",
                        "karta.html", 0, self.publik)
        inner = """<h1>Karta</h1>
<p class="ingress" id="k-ingress">Var släkten har fötts, bott och begravts.</p>
<div class="k-verktyg">
  <fieldset class="k-lage"><legend>Tid</legend>
    <label><input type="radio" name="lage" value="alla" checked><span>Alla tider</span></label>
    <label><input type="radio" name="lage" value="tid"><span>Ett visst år</span></label>
  </fieldset>
  <fieldset class="k-grenar"><legend>Grenar</legend><div id="k-grenar"></div></fieldset>
  <label class="k-val"><input type="checkbox" id="k-flyttar" checked> Flyttar mellan generationer</label>
</div>
<div class="k-yta">
  <svg id="karta" role="group" aria-label="Karta över släktens platser"></svg>
  <div class="k-zoom">
    <button type="button" id="k-in" aria-label="Zooma in">+</button>
    <button type="button" id="k-ut" aria-label="Zooma ut">−</button>
    <button type="button" id="k-hem">Visa allt</button>
  </div>
  <div class="k-text" id="k-text" hidden></div>
  <aside id="info" class="infopanel k-panel" hidden aria-labelledby="info-rubrik">
    <button class="stang" type="button" aria-label="Stäng">&times;</button>
    <div id="info-innehall"></div>
  </aside>
</div>
<fieldset class="k-lage k-version" id="k-version" hidden><legend>Film</legend>
  <label><input type="radio" name="version" value="kort" checked><span>Kort</span></label>
  <label><input type="radio" name="version" value="hel"><span>Hela</span></label>
</fieldset>
<div class="k-film">
  <button type="button" id="k-spela">Spela filmen</button>
  <button type="button" id="k-fart" aria-label="Hastighet: normal">1×</button>
  <output id="k-ar-text" for="k-ar"></output>
  <button type="button" id="k-bak" aria-label="Föregående händelse">‹</button>
  <input type="range" id="k-ar" step="1" aria-label="År">
  <button type="button" id="k-fram" aria-label="Nästa händelse">›</button>
</div>
<ol class="k-kapitel" id="k-kapitel" aria-label="Filmens kapitel" hidden></ol>
<p class="k-status" id="k-status" aria-live="polite"></p>
<ul class="forklaring k-forkl" aria-label="Förklaring">
  <li><svg width="22" height="16" aria-hidden="true"><circle cx="8" cy="8" r="6"/></svg>Större cirkel = fler personer</li>
  <li><svg width="22" height="16" aria-hidden="true"><circle cx="8" cy="8" r="6" class="oskarp"/></svg>Ungefärligt läge</li>
  <li><svg width="30" height="16" aria-hidden="true"><path d="M2 8H28"/></svg>Bekräftad släktlänk</li>
  <li><svg width="30" height="16" aria-hidden="true"><path d="M2 8H28" stroke-dasharray="4 4"/></svg>Ej bekräftad</li>
</ul>
<section id="k-handelser" hidden><h2>Filmens innehåll</h2><div id="k-hlista"></div></section>
<h2>Alla platser</h2>
<ul class="k-lista" id="k-lista"></ul>
<p class="dov">Linjerna går från förälderns hemort till barnets. Koordinaterna är ungefärliga och visar orten,
inte gården eller huset. Kartunderlag: Natural Earth.</p>"""
        huvud = ('<script src="assets/vendor/d3.min.js" defer></script>\n'
                 '<script src="assets/karta.js" defer></script>')
        return sida("Karta", inner, "karta.html", 0, self.publik, bred=True, huvud=huvud)

    # -------------------------------------------------------- sidor
    def index(self):
        anor = [p for p in self.P.values() if p["_ana"] and not p.get("platshallare")]
        bekr = sum(1 for p in anor if self.s.konfidens(p) == "bekräftad")
        oppna = sum(1 for q in self.s.fragor if q.get("status") in ("öppen", "pågår"))
        djupast = max((p.get("_generation") or 0) for p in anor)
        tal = f"""<ul class="tal">
<li><strong>{len(anor)}</strong> kända anor</li>
<li><strong>{bekr}</strong> med belagda uppgifter</li>
<li><strong>{djupast}</strong> generationer bakåt</li>
{'' if self.publik else f'<li><strong>{oppna}</strong> öppna frågor</li>'}
</ul>"""
        forkl = "".join(f'<li><span class="gren {g}"></span>{E(gren_namn(PROJEKT, g, med_efternamn=False))}</li>' for g in GRENAR)
        forkl += ('<li><span class="mark bekraftad">bekräftad</span></li><li><span class="mark att-verifiera">att verifiera</span></li>'
                  '<li><span class="mark osaker">osäker</span></li><li><span class="mark platshallare">okänd person</span></li>')
        if any(p.get("stamfader") for pid, p in self.P.items() if pid not in self.dold):
            forkl += '<li><span class="mark stamfader">★ Stamfader</span></li>'
        if any(self.s.vagar(p) for p in self.P.values()):
            forkl += '<li><span class="mark vagar">2 vägar</span> ana från flera håll</li>'
        inner = f"""<h1>Släktträd</h1>
{f'<p class="ingress">{BESKRIVNING}</p>' if BESKRIVNING else ''}
<p class="ingress">Fyra grenar bakåt från probanden. Klicka på ett kort för att centrera trädet och se en sammanfattning.
Färgpricken visar hur väl personens uppgifter är belagda.</p>
{tal}
<div class="trad-verktyg">
  <label for="centrera">Centrera på</label> <select id="centrera"></select>
  <label for="kallval">Visa källa</label> <select id="kallval"><option value="">Alla källor</option></select>
  <ul class="forklaring" aria-label="Förklaring">{forkl}</ul>
</div>
<section id="vagruta" class="kallruta" aria-live="polite" hidden></section>
<section id="kallruta" class="kallruta" aria-live="polite" hidden></section>
<div class="trad-yta">
  <div id="FamilyChart" class="f3" role="application" aria-label="Interaktivt släktträd"></div>
  <aside id="info" class="infopanel" hidden aria-labelledby="info-rubrik">
    <button class="stang" type="button" aria-label="Stäng">&times;</button>
    <div id="info-innehall"></div>
  </aside>
</div>
<p class="dov">Trädet kräver JavaScript. Samma uppgifter finns som tabell under <a href="personer/index.html">Personer</a>.
Exportera som <a href="slaktforskning.ged" download>GEDCOM</a> för Gramps, MyHeritage, Ancestry m.fl.</p>"""
        huvud = ('<link rel="stylesheet" href="assets/vendor/family-chart.css">\n'
                 '<script src="assets/vendor/d3.min.js" defer></script>\n'
                 '<script src="assets/vendor/family-chart.min.js" defer></script>\n'
                 '<script src="assets/trad.js" defer></script>')
        return sida("Släktträd", inner, "index.html", 0, self.publik, bred=True, huvud=huvud)

    def personlista(self):
        delar = ['<h1>Personer</h1><p class="ingress">Alla personer i registret, per gren och generation.</p>']
        for g in ("stam",) + GRENAR + ("övrigt",):
            ps = sorted((p for p in self.P.values() if p["_gren"] == g), key=self.sortering)
            if not ps:
                continue
            rader = []
            for p in ps:
                pid = p["id"]
                dold = pid in self.dold
                rader.append(f"""<tr><th scope="row">{self.lank(pid, 1)}{'' if dold else self.stammark(p)}</th>
<td data-rubrik="Relation">{E(p['_relation'])}</td>
<td data-rubrik="Född" class="tal-kol">{'' if dold else E(visa_datum((p.get('fodd') or {}).get('datum')))}</td>
<td data-rubrik="Död" class="tal-kol">{'' if dold else E(visa_datum((p.get('dod') or {}).get('datum')))}</td>
<td data-rubrik="Ort">{'' if dold else E(p.get('ort', ''))}</td>
<td data-rubrik="Status">{'' if dold else mark(self.s.konfidens(p))}</td></tr>""")
            delar.append(f"""<h2><span class="gren {g}"></span>{E(GREN_NAMN[g])}</h2>
<div class="tabell" tabindex="0" role="region" aria-labelledby="t-{g}"><table>
<caption id="t-{g}" class="dov">{len(ps)} personer</caption>
<thead><tr><th scope="col">Namn</th><th scope="col">Relation</th><th scope="col">Född</th><th scope="col">Död</th><th scope="col">Ort</th><th scope="col">Status</th></tr></thead>
<tbody>{''.join(rader)}</tbody></table></div>""")
        return sida("Personer", "\n".join(delar), "personer/index.html", 1, self.publik)

    def namndelar(self):
        """{'slakt' | 'son' | 'man' | 'kvinna': {namn: {person-id}}} ur synliga personers namn. Son- och dotternamn hålls
        isär från släktnamnen, och förnamnen delas efter bärarens kön. Ett släktnamn känns igen på att det står sist i någons namn eller är ett flicknamn."""
        son = re.compile(r"\w(sson|son|dotter|poika|tytär)$|^(Andreae|Canuti|Edvardi|Erici|Johannis|Laurentii|Magni|Nicolai|Olai|Petri|Simonis)$")
        ord_ = {}
        for pid, p in self.P.items():
            if pid not in self.dold:
                n = re.sub(r"\(.*?\)|\be\. ", " ", p["namn"])
                ord_[pid] = [o for o in n.split() if o != "Okänd"] if not n.startswith("Okänd") else [None] + n.split()[1:]
        forsta = {o[0] for o in ord_.values() if o}
        delar = lambda o: o.split("-")
        slakt = {d for o in ord_.values() if len(o) > 1 and o[-1] not in forsta for d in delar(o[-1])}
        slakt |= {self.P[pid]["fodd_namn"] for pid in ord_ if self.P[pid].get("fodd_namn")}
        ut = {"slakt": {}, "son": {}, "man": {}, "kvinna": {}}
        for pid, o in ord_.items():
            fornamn = ut["kvinna" if self.P[pid]["kon"] == "F" else "man"]
            if o and o[0]:
                fornamn.setdefault(o[0], set()).add(pid)
            efter = [self.P[pid]["fodd_namn"]] if self.P[pid].get("fodd_namn") else []
            for x in o[1:]:
                if son.search(x) or all(d in slakt for d in delar(x)):
                    efter += delar(x)
                else:
                    fornamn.setdefault(x, set()).add(pid)
            for d in efter:
                ut["son" if son.search(d) else "slakt"].setdefault(d, set()).add(pid)
        return ut

    def grenar_for(self, p):
        """Alla grenar en person hör till. En ana på flera vägar kan höra till mer än en."""
        g = {self.P[v[2]]["_gren"] for v in p["_vagar"] if len(v) > 2}
        return g or {p["_gren"]}

    def namnsida(self):
        ordning = ("stam",) + GRENAR + ("övrigt",)
        kort = {"stam": "Proband och föräldrar", "övrigt": "Övriga"}
        alfabet = lambda n: [ord(c) + (1000 if c in "åäö" else 0) + {"å": 0, "ä": 20, "ö": 40}.get(c, 0) for c in n.lower()]
        delar, anvanda, rubriker = [], set(), []
        for typ, rubrik, text in (
                ("slakt", "Släktnamn", "Namn som ärvts eller tagits, också flicknamn. Dubbelnamn är uppdelade."),
                ("son", "Son- och dotternamn", "Namn efter faderns förnamn. De äldre ärvdes inte, så samma namn betyder inte att personerna är släkt."),
                ("man", "Mansnamn", "Männens förnamn, även andra- och tredjenamn. Olika stavningar står var för sig."),
                ("kvinna", "Kvinnonamn", "Kvinnornas förnamn, även andra- och tredjenamn. Olika stavningar står var för sig.")):
            namn = self.namndelar()[typ]
            rader = []
            for n in sorted(namn, key=alfabet):
                ps = sorted((self.P[x] for x in namn[n]), key=self.sortering)
                gr = [g for g in ordning if any(g in self.grenar_for(p) for p in ps)]
                anvanda |= set(gr)
                lankar = ", ".join(f'<a href="personer/{p["id"]}.html">{self.s.visningsnamn_html(p)}</a>' for p in ps)
                if len(ps) > 2:
                    lankar = f"<details><summary>{len(ps)} personer</summary>{lankar}</details>"
                chip = "".join(f'<span class="namngren"><span class="gren {g}"></span>{E(kort.get(g, g.capitalize()))}</span>' for g in gr)
                rader.append(f"""<tr class="{' '.join('g-' + g for g in gr)}"><th scope="row">{E(n)}</th>
<td data-rubrik="Grenar">{chip}</td><td data-rubrik="Personer">{lankar}</td></tr>""")
            rubriker.append(f'<a href="#{typ}">{rubrik}</a> ({len(rader)})')
            delar.append(f"""<h2 id="{typ}">{rubrik}</h2><p class="dov">{text}</p>
<div class="tabell" tabindex="0" role="region" aria-labelledby="{typ}"><table>
<thead><tr><th scope="col">Namn</th><th scope="col">Grenar</th><th scope="col">Personer</th></tr></thead>
<tbody>{''.join(rader)}</tbody></table></div>""")
        val = '<label><input type="radio" name="namngren" value="alla" checked><span>Alla</span></label>' + "".join(
            f'<label><input type="radio" name="namngren" value="{g}"><span><span class="gren {g}"></span>{E(GREN_NAMN[g] if g in GRENAR else kort[g])}</span></label>'
            for g in ordning if g in anvanda)
        return sida("Namn", f"""<div class="namnsida"><h1>Namn</h1>
<p class="ingress">Alla unika namn i trädet och vilka grenar de finns i.</p>
<p>{' · '.join(rubriker)}</p>
<fieldset class="namnval"><legend>Visa namn i</legend>{val}</fieldset>
{''.join(delar)}</div>""", "namn.html", 0, self.publik)

    def stammark(self, p):
        t = self.s.stamtext(p)
        v = self.s.vagar(p)
        return ((f' <span class="mark stamfader">★ {E(t)}</span>' if t else "")
                + (f' <span class="mark vagar">{len(v)} vägar</span>' if v else ""))

    def vagruta(self, p):
        """Vägarna till en ana som kommer in från flera håll."""
        v = self.s.vagar(p)
        if not v:
            return ""
        rader = "".join(f"<li>{' → '.join(self.lank(x) for x in vag)}</li>" for vag in v)
        return (f'<section class="kort-ruta"><h2>Ana på {len(v)} vägar</h2><ol class="vagar">{rader}</ol>'
                f'<p class="dov">Linjerna möts hos {self.lank(v[0][-1])}.</p></section>')

    def personsida(self, pid):
        p = self.P[pid]
        rader = []

        def rad(rubrik, fakt, varde):
            rader.append(f"""<tr><th scope="row">{rubrik}</th><td data-rubrik="Uppgift">{varde}</td>
<td data-rubrik="Källa">{self.kallor_html(fakt.get('kalla'))}</td>
<td data-rubrik="Konfidens">{mark(fakt.get('konfidens'))}{f'<br><span class="dov">{E(fakt["anm"])}</span>' if fakt.get('anm') else ''}</td></tr>""")

        for nyckel, rubrik in (("fodd", "Född"), ("dod", "Död"), ("begravd", "Begravd")):
            f = p.get(nyckel)
            if f:
                rad(rubrik, f, E(", ".join(x for x in [visa_datum(f.get("datum")), f.get("ort", "")] if x)))
        for v in p.get("vigsel") or []:
            med = f" med {self.lank(v['med'])}" if v.get("med") else ""
            rad("Vigsel", v, E(visa_datum(v.get("datum"))) + med)
        for v in p.get("sambo") or []:
            rad("Sambo", v, " ".join(x for x in [E(visa_datum(v.get("datum"))), self.lank(v["med"])] if x))
        hist = self.livshistoria(p)
        for rubrik, f, v in hist:
            d = visa_datum(f.get("datum"))
            rad(rubrik, f, E(f"{d}: {v}" if d else v))
        f = p.get("foraldrar") or {}
        if f.get("far") or f.get("mor"):
            rad("Föräldrar", f, " och ".join(self.lank(x) for x in (f.get("far"), f.get("mor")) if x))

        fakta = (f"""<div class="tabell" tabindex="0" role="region" aria-labelledby="fakta-rubrik"><table>
<caption id="fakta-rubrik">Uppgifter och belägg</caption>
<thead><tr><th scope="col">Uppgift</th><th scope="col">Värde</th><th scope="col">Källa</th><th scope="col">Konfidens</th></tr></thead>
<tbody>{''.join(rader)}</tbody></table></div>""" if rader else '<p class="dov">Inga belagda uppgifter ännu.</p>')

        fam = []
        if p["_partner"]:
            fam.append(f"<p><strong>Partner:</strong> {', '.join(self.lank(x) for x in p['_partner'])}</p>")
        if p["_barn"]:
            fam.append(f"<p><strong>Barn:</strong> {', '.join(self.lank(x) for x in p['_barn'])}</p>")
        syskon = sorted({b for x in self.s.foraldrar(pid) for b in self.P[x]["_barn"]} - {pid})
        if syskon:
            fam.append(f"<p><strong>Syskon:</strong> {', '.join(self.lank(x) for x in syskon)}</p>")
        andra = "".join(f"<li>{E(n)}</li>" for n in p.get("andra_namn") or [])

        fragor = "" if self.publik else "".join(
            f'<li><a href="../fragor.html#{E(q["id"])}">{E(q["fraga"])}</a></li>' for q in self.s.fragor_for(pid))
        ovriga = self.kallor_html(p.get("kallor")) if p.get("kallor") else ""
        foton = "".join(f'<img class="foto" src="../bilder/{E(b)}" alt="{E(p["namn"])}" loading="lazy">'
                        for b in self.foton(p))
        egna = [b for b in self.register if pid in (b.get("personer") or [])]
        museer = ""
        if egna:
            museer = f'<h2>Bilder</h2><div class="bilder">{"".join(self.bild_html(b) for b in egna)}</div>'
        tilltal = f'<p class="dov">Tilltalsnamn: {E(p["tilltal"])}</p>\n' if p.get("tilltal") else ""
        inner = f"""<p class="etikett"><span class="gren {E(p['_gren'])}"></span>{E(p['_relation'])}
{f' · generation {p["_generation"]}' if p.get('_generation') else ''}</p>
<h1>{self.s.visningsnamn_html(p)}</h1>
{tilltal}<p>{mark(self.s.konfidens(p))}{self.stammark(p)}</p>
{foton}
{self.artiklar_om(pid)}
{fakta}
{museer}
<div class="fakta-grid" style="margin-top:1.5rem">
{self.vagruta(p)}<section class="kort-ruta"><h2>Familj</h2>{''.join(fam) or '<p class="dov">–</p>'}
{f'<h2>Andra namnformer</h2><ul>{andra}</ul>' if andra else ''}</section>
{f'<section class="kort-ruta"><h2>Anteckning</h2><p class="anteckning">{E(p["anteckning"].strip())}</p></section>' if p.get('anteckning') else ''}
{f'<section class="kort-ruta"><h2>Öppna frågor</h2><ul>{fragor}</ul></section>' if fragor else ''}
{f'<section class="kort-ruta"><h2>Övriga källor</h2><p>{ovriga}</p></section>' if ovriga else ''}
</div>
<p class="dov">Datafil: <code>data/personer/{pid}.yaml</code></p>"""
        return sida(p["namn"], inner, "", 1, self.publik)

    def fragesida(self):
        delar = ["""<h1>Öppna frågor</h1>
<p class="ingress">Forskningsfrågorna i prioritetsordning, med nästa steg och det som redan prövats.
Datafil: <code>data/fragor.yaml</code>.</p>"""]
        for q in sorted(self.s.fragor, key=lambda q: (q.get("status") == "löst", q.get("prioritet", 9))):
            pers = ", ".join(self.lank(x, 0) for x in q.get("personer") or [])
            steg = "".join(f"<li>{E(x)}</li>" for x in q.get("nasta_steg") or [])
            provat = "".join(
                f"<li><strong>{E(str(x.get('datum', '')))}</strong> {E(x.get('var', ''))}: {E(x.get('resultat', ''))}</li>"
                for x in q.get("provat") or [])
            slakt = '<p><span class="mark att-verifiera">fråga släkten</span></p>' if q.get("fraga_slakten") else ""
            delar.append(f"""<article class="fraga p{q.get('prioritet', 3)}" id="{E(q['id'])}">
<p class="etikett">Prioritet {q.get('prioritet', '?')} · {E(q.get('status', ''))}</p>
<h3>{E(q['fraga'])}</h3>
<p class="dov">Gäller: {pers}</p>
{slakt}
{f'<p class="anteckning">{E(q["bakgrund"].strip())}</p>' if q.get('bakgrund') else ''}
{f'<p><strong>Nästa steg</strong></p><ol>{steg}</ol>' if steg else ''}
{f'<p><strong>Redan prövat</strong></p><ul>{provat}</ul>' if provat else ''}
</article>""")
        return sida("Frågor", "\n".join(delar), "fragor.html", 0, self.publik)

    def kallsida(self):
        citerad = self.citerad()
        stora = sorted((k for k in citerad if len(citerad[k]) >= 5 and self.s.kallor[k].get("typ") != "ledtråd"),
                       key=lambda k: -len(citerad[k]))[:12]
        topp = ""
        if stora:
            mest = len(citerad[stora[0]])
            li = []
            for k in stora:
                kk, n = self.s.kallor[k], len(citerad[k])
                ut = f' <a href="{E(kk["url"])}" rel="noopener">Öppna källan</a>' if kk.get("url") else ""
                li.append(f"""<li><strong>{E(kk.get("kort") or kk["titel"])}</strong> <span class="dov">{KTYP.get(kk.get("typ"), E(kk.get("typ", "")))}</span>
<span class="k-stapel" aria-hidden="true"><span style="inline-size:{100 * n / mest:.0f}%"></span></span>
<span class="k-rad">{n} personer · <a href="index.html#kalla={E(k)}">Visa i trädet</a> · <a href="#{E(k)}">Detaljer</a>{" ·" + ut if ut else ""}</span></li>""")
            topp = f"""<h2>Största källorna</h2>
<p class="ingress">Källorna som flest personer i trädet bygger på.</p>
<ol class="storkallor">{"".join(li)}</ol>
<h2>Alla källor</h2>"""
        rader = []
        # en källa som bara gäller dolda personer kan namnge dem i titel eller referens. Källor till det som visas måste
        # finnas kvar, eftersom sidorna länkar hit
        visas = {k for b in self.register for k in b.get("kalla") or []} | {k for a in self.s.artiklar for k in a["fotnoter"]}
        visas |= {k for h in self.s.handelser if not self.dold & set(h.get("personer") or []) for k in h.get("kalla") or []}
        kallor = {k: kk for k, kk in self.s.kallor.items() if citerad[k] or k in visas or not self.publik}
        for k, kk in kallor.items():
            titel = f'<a href="{E(kk["url"])}" rel="noopener">{E(kk["titel"])}</a>' if kk.get("url") else E(kk["titel"])
            info = " ".join(E(x) for x in [kk.get("referens", ""), kk.get("anm", "")] if x)
            pers = ", ".join(self.lank(x, 0) for x in sorted(citerad[k]))
            rader.append(f"""<tr id="{E(k)}"><th scope="row">{titel}</th>
<td data-rubrik="Typ">{KTYP.get(kk.get('typ'), E(kk.get('typ', '')))}</td>
<td data-rubrik="Anmärkning">{info}</td><td data-rubrik="Används för">{pers}</td></tr>""")
        inner = f"""<h1>Källor</h1>
<p class="ingress">Primärkällor och register väger tyngst. Sekundärkällor (släktböcker, andras träd) och
släktens minne är ledtrådar tills de stämts mot kyrkböcker.</p>
{topp}
<div class="tabell" tabindex="0" role="region" aria-labelledby="kallor-rubrik"><table>
<caption id="kallor-rubrik">{len(kallor)} källor</caption>
<thead><tr><th scope="col">Källa</th><th scope="col">Typ</th><th scope="col">Anmärkning</th><th scope="col">Används för</th></tr></thead>
<tbody>{''.join(rader)}</tbody></table></div>"""
        return sida("Källor", inner, "kallor.html", 0, self.publik)

    def loggsida(self):
        f = ROT / "research" / "logg.md"
        inner = markdown(f.read_text(encoding="utf-8")) if f.exists() else "<p>Ingen logg ännu.</p>"
        return sida("Forskningslogg", inner, "logg.html", 0, self.publik)

    # -------------------------------------------------------- GEDCOM
    def grensida(self):
        """Nuläge och logg per gren, från grenar/<mapp>/LAGE.md och logg.md, och de öppna frågorna ur fragor.yaml."""
        def las(fil):
            if not fil.exists():
                return ""
            rader = fil.read_text(encoding="utf-8").splitlines()
            if rader and rader[0].startswith("# "):
                rader = rader[1:]  # grenens egen rubrik ersätts av sidans
            return "\n".join(rader)

        delar, innehall = [], []
        for g in GRENAR:
            mapp = ROT / "grenar" / GREN_MAPP[g]
            delar.append(f'<li><a href="#{g}"><span class="gren {g}"></span>{E(GREN_NAMN[g])}</a></li>')
            logg = las(mapp / "logg.md")
            fragor = "".join(
                f'<li><a href="fragor.html#{E(q["id"])}">{E(q["fraga"])}</a> '
                f'<span class="dov">Prioritet {q.get("prioritet", "?")}</span></li>' for q in self.s.fragor_i_gren(g))
            innehall.append(
                f'<section id="{g}" class="gren-del"><h2><span class="gren {g}"></span>{E(GREN_NAMN[g])}</h2>'
                f'<p class="liten">Mapp: <code>grenar/{GREN_MAPP[g]}/</code></p>'
                f'{markdown(las(mapp / "LAGE.md"))}'
                + (f'<h3>Öppna frågor</h3><ul>{fragor}</ul>' if fragor else "")
                + (f'<details><summary>Grenens logg</summary>{markdown(logg)}</details>' if logg else "")
                + "</section>")
        inner = (f'<p>Varje gren har en egen mapp med kontext, nuläge och logg. '
                 f'Gemensamma pass står i <a href="logg.html">loggen</a>.</p>'
                 f'<nav aria-label="Grenar"><ul class="grenlista">{"".join(delar)}</ul></nav>'
                 + "".join(innehall))
        return sida("Grenar – nuläge", inner, "grenar.html", 0, self.publik)

    def gedcom(self):
        ind = {pid: f"I{i + 1}" for i, pid in enumerate(self.P)}
        fams, fam_av = {}, {}
        for pid in self.P:
            par = tuple(self.s.foraldrar(pid))
            if par:
                if par not in fams:
                    fams[par] = {"id": f"F{len(fams) + 1}", "barn": []}
                fams[par]["barn"].append(pid)
        for pid, p in self.P.items():  # vigslar utan gemensamma barn
            for v in p.get("vigsel") or []:
                m = v.get("med")
                if m and not any(set(k) == {pid, m} for k in fams):
                    par = tuple(sorted((pid, m), key=lambda x: self.P[x]["kon"] != "M"))
                    fams[par] = {"id": f"F{len(fams) + 1}", "barn": []}
        for par, f in fams.items():
            for x in par:
                fam_av.setdefault(x, []).append(f["id"])
        L = ["0 HEAD", "1 SOUR slaktforsk", "1 GEDC", "2 VERS 5.5.1", "2 FORM LINEAGE-LINKED", "1 CHAR UTF-8"]
        for pid, p in self.P.items():
            L.append(f"0 @{ind[pid]}@ INDI")
            if pid in self.dold:
                L += ["1 NAME Levande /Person/", f"1 SEX {p['kon']}"]
            else:
                ord_ = p["namn"].split()
                fornamn, efternamn = " ".join(ord_[:-1]), ord_[-1]
                L.append(f"1 NAME {fornamn} /{p.get('fodd_namn') or efternamn}/")
                if p.get("fodd_namn"):
                    L += [f"1 NAME {fornamn} /{efternamn}/", "2 TYPE married"]
                if p.get("tilltal"):
                    L.append(f"2 NICK {p['tilltal']}")
                L.append(f"1 SEX {p['kon']}")
                for nyckel, tagg in (("fodd", "BIRT"), ("dod", "DEAT"), ("begravd", "BURI")):
                    f = p.get(nyckel)
                    if f:
                        L.append(f"1 {tagg}")
                        if gedcom_datum(f.get("datum")):
                            L.append(f"2 DATE {gedcom_datum(f.get('datum'))}")
                        if f.get("ort"):
                            L.append(f"2 PLAC {f['ort']}")
                        for k in f.get("kalla") or []:
                            L.append(f"2 SOUR {self.s.kallor[k]['titel']}")
                for y in p.get("yrke") or []:
                    L.append(f"1 OCCU {y.get('titel', '')}")
                    if gedcom_datum(y.get("datum")):
                        L.append(f"2 DATE {gedcom_datum(y.get('datum'))}")
                for bo in p.get("bostad") or []:
                    L.append("1 RESI")
                    if gedcom_datum(bo.get("datum")):
                        L.append(f"2 DATE {gedcom_datum(bo.get('datum'))}")
                    if bo.get("ort"):
                        L.append(f"2 PLAC {bo['ort']}")
                    if bo.get("adress"):
                        L.append(f"2 ADDR {bo['adress']}")
                for e in p.get("ekonomi") or []:
                    L += ["1 EVEN", "2 TYPE Inkomst och förmögenhet"]
                    if gedcom_datum(e.get("datum")):
                        L.append(f"2 DATE {gedcom_datum(e.get('datum'))}")
                    txt = ", ".join(f"{k} {e[k]} kr" for k in ("inkomst", "formogenhet") if e.get(k) is not None)
                    if txt:
                        L.append(f"2 NOTE {txt}")
                for u in p.get("utbildning") or []:
                    L.append(f"1 EDUC {u.get('titel', '')}")
                    if gedcom_datum(u.get("datum")):
                        L.append(f"2 DATE {gedcom_datum(u.get('datum'))}")
                if p.get("ort") and not p.get("dod"):
                    L += ["1 RESI", f"2 PLAC {p['ort']}"]
                if p.get("anteckning"):
                    L.append("1 NOTE " + " ".join(p["anteckning"].split()))
            fr = tuple(self.s.foraldrar(pid))
            if fr:
                L.append(f"1 FAMC @{fams[fr]['id']}@")
            for fid in fam_av.get(pid, []):
                L.append(f"1 FAMS @{fid}@")
        for par, f in fams.items():
            L.append(f"0 @{f['id']}@ FAM")
            for x in par:
                L.append(f"1 {'HUSB' if self.P[x]['kon'] == 'M' else 'WIFE'} @{ind[x]}@")
            for b in f["barn"]:
                L.append(f"1 CHIL @{ind[b]}@")
        L.append("0 TRLR")
        return "\n".join(L) + "\n"

    # -------------------------------------------------------- skriv
    def omraknare(self):
        """Omräknare från 1500 till idag som körs i webbläsaren. Räknar som kpi.omrakna."""
        if not self.kpi:
            return sida("Omräknare", "<h1>Omräknare</h1><p>data/kpi.yaml saknas – kör "
                        "<code>python3 system/scripts/kpi.py --hamta</code>.</p>", "omraknare.html", 0, self.publik)
        forsta, sista = min(self.kpi), max(self.kpi)
        data = json.dumps({str(k): v for k, v in sorted(self.kpi.items())})
        mynt = json.dumps(kpi.mynt(), ensure_ascii=False)
        huvud = json.dumps([[a, kpi.huvudmynt(a)] for a in (1873, 1855, 1789, 1777, 1624, 0)], ensure_ascii=False)
        inner = f"""<h1>Vad är pengarna värda idag?</h1>
<p class="ingress">Räkna om ett belopp från {forsta} och framåt, även i mark, daler och riksdaler.
Inkomster och förmögenheter på personsidorna räknas om automatiskt.</p>
<form id="omr" class="omraknare" onsubmit="return false">
  <p><label for="belopp">Belopp</label><br><input id="belopp" type="number" min="0" step="any" value="5700" inputmode="decimal"></p>
  <p><label for="valuta">Mynt</label><br><select id="valuta"></select></p>
  <p><label for="fran">Från år</label><br><input id="fran" type="number" min="{forsta}" max="{sista}" value="1930"></p>
  <p><label for="till">Till år</label><br><input id="till" type="number" min="{forsta}" max="{sista}" value="{sista}"></p>
</form>
<p id="svar" class="ingress" aria-live="polite"></p>
<p>Listan visar de mynt som användes det året. Flera sorters daler och riksdaler gällde samtidigt och var olika mycket värda,
så titta efter i källan vilken det är. Riksdaler specie saknas 1789–1834, då kursen svängde.</p>
<p>Svaret säger vad samma varor kostar idag, inte vad en lön motsvarar. Folk hade mycket mindre pengar förr, så en summa
kunde vara större för dem än den ser ut. Ju äldre belopp, desto grövre svar, särskilt under kriserna
1561–1576, 1590–1593 och 1715–1719.</p>
<p class="dov">Källor: {E(kpi.KALLA_HISTORISK)}, före 1914. {E(kpi.KALLA)}, från 1914.</p>
<script>
(function () {{
  const KPI = {data};
  const MYNT = {mynt};
  const HUVUD = {huvud};
  const el = id => document.getElementById(id);
  const f = n => n.toLocaleString("sv-SE", n < 100 ? {{maximumSignificantDigits: 3}} : {{maximumFractionDigits: 0}});
  const huvudmynt = ar => HUVUD.find(h => ar >= h[0])[1];
  const varde = (m, ar) => (MYNT[m].find(p => ar >= p[0] && ar <= p[1]) || [])[2];
  let valt = null;
  function lista() {{
    const ar = +el("fran").value;
    if (!(ar in KPI)) return;
    const finns = Object.keys(MYNT).filter(m => varde(m, ar)), nu = finns.includes(valt) ? valt : huvudmynt(ar);
    el("valuta").replaceChildren(...finns.map(m => new Option(m, m, false, m === nu)));
  }}
  function rakna() {{
    const b = parseFloat(el("belopp").value), a = +el("fran").value, t = +el("till").value, m = el("valuta").value;
    if (isNaN(b) || !(a in KPI) || !(t in KPI)) {{
      el("svar").textContent = "Ange ett belopp och två år mellan {forsta} och {sista}.";
      return;
    }}
    const till = huvudmynt(t), v = b * varde(m, a) * KPI[t] / KPI[a] / varde(till, t);
    el("svar").innerHTML = "<strong>" + f(b) + " " + m + "</strong> år " + a + " motsvarar <strong>" + f(v) + " " + till +
      "</strong> i " + t + " års penningvärde.";
  }}
  el("fran").addEventListener("input", lista);
  el("valuta").addEventListener("input", () => {{ valt = el("valuta").value; }});
  ["belopp", "valuta", "fran", "till"].forEach(id => el(id).addEventListener("input", rakna));
  lista();
  rakna();
}})();
</script>"""
        return sida("Omräknare", inner, "omraknare.html", 0, self.publik)

    def lackor(self) -> list[str]:
        """Dolda personer vars namn ändå står i den byggda sajten, t.ex. i en artikel eller anteckning."""
        def former(p):
            ord_ = p["namn"].split()
            if len(ord_) < 2:
                return set()
            return {p["namn"], f"{ord_[0]} {ord_[-1]}"} | {f"{p['tilltal']} {ord_[-1]}" for _ in "x" if p.get("tilltal")} \
                | {k for k in [p.get("kortnamn")] if k and " " in k}
        synliga = set().union(*(former(p) for pid, p in self.P.items() if pid not in self.dold), set())
        return self._namn_i_sajten([(pid, n) for pid in sorted(self.dold) for n in sorted(former(self.P[pid]) - synliga)])

    def fornamn(self) -> list[str]:
        """Dolda personers förnamn som ingen synlig person har. Bara en varning: "Svea hovrätt" ger också träff."""
        forsta = lambda p: p.get("tilltal") or p["namn"].split()[0]
        synliga = {o for pid, p in self.P.items() if pid not in self.dold for o in p["namn"].split() + [forsta(p)]}
        return self._namn_i_sajten([(pid, forsta(self.P[pid])) for pid in sorted(self.dold) if forsta(self.P[pid]) not in synliga], "s?")

    def kontaktuppgifter(self) -> list[str]:
        """Personnummer och telefonnummer i den byggda sajten. Personnummer för en avliden som visas får stå kvar."""
        doda = {re.sub(r"\D", "", str((p.get("fodd") or {}).get("datum"))) for pid, p in self.P.items() if pid not in self.dold}
        ut = {}
        for f in sorted(UT.rglob("*")):
            if f.suffix not in (".html", ".json", ".ged") or "assets" in f.parts:
                continue
            text = html.unescape(re.sub(r"<[^>]+>|https?://\S+", " ", f.read_text(encoding="utf-8")))
            hittat = [m.group() for m in PERSONNUMMER.finditer(text) if not any(
                len(d) == 8 and (d == m.group(1) or d[2:] == m.group(1)) for d in doda)]
            hittat += [m.group().strip() for m in TELEFON.finditer(text) if 7 <= len(re.sub(r"\D", "", m.group())) <= 13]
            for x in hittat:
                ut.setdefault(x, set()).add(str(f.relative_to(UT)))
        return [f"{x} i {', '.join(sorted(filer)[:5])}" for x, filer in ut.items()]

    def las_igenom(self) -> list[str]:
        """Sådant som ett skript inte kan avgöra och som någon behöver titta på före publicering."""
        ut = [f"{pid} har levande: false men ingen dödsuppgift och visas" for pid in self.s.dod_utan_belagg() if pid not in self.dold]
        ut += [f"bilden {b['id']} ({b['titel']}) saknar personer: syns någon levande?" for b in self.register
               if b.get("fil") and not b.get("personer") and not b.get("url")]
        if self.okopplade:
            ut.append(f"foton som inte kom med, eftersom filnamnet inte hör till någon person: {', '.join(self.okopplade)}")
        return ut

    def _namn_i_sajten(self, sok, andelse="") -> list[str]:
        ut = {}
        for f in sorted(UT.rglob("*")):
            if f.suffix not in (".html", ".json", ".ged") or "assets" in f.parts:
                continue
            text = html.unescape(f.read_text(encoding="utf-8"))
            for pid, n in sok:
                if re.search(rf"(?<!\w){re.escape(n)}{andelse}(?!\w)", text):
                    ut.setdefault(pid, set()).add(str(f.relative_to(UT)))
        return [f"{pid} i {', '.join(sorted(filer)[:5])}{' m.fl.' if len(filer) > 5 else ''}" for pid, filer in ut.items()]

    def skriv(self):
        if UT.exists():
            shutil.rmtree(UT)
        (UT / "personer").mkdir(parents=True)
        (UT / "assets" / "vendor").mkdir(parents=True)
        for f in (SYSTEM / "webb").iterdir():
            shutil.copy(f, UT / "assets" / f.name)
        for f in (SYSTEM / "vendor").iterdir():
            if f.is_file():
                shutil.copy(f, UT / "assets" / "vendor" / f.name)
        if (ROT / "bilder").exists():
            visas = {n for namn in self.bilder.values() for n in namn} | {b["fil"] for b in self.register if b.get("fil")}
            (UT / "bilder").mkdir()
            for f in (ROT / "bilder").iterdir():
                if f.name in visas:
                    shutil.copy(f, UT / "bilder" / f.name)
        w = lambda namn, txt: (UT / namn).write_text(txt, encoding="utf-8")
        w("index.html", self.index())
        w("data.json", json.dumps(self.trad_json(), ensure_ascii=False))
        w("karta.html", self.kartsida())
        w("karta.json", json.dumps(self.kart_json(), ensure_ascii=False))
        w("personer/index.html", self.personlista())
        for pid in self.P:
            if pid not in self.dold:
                w(f"personer/{pid}.html", self.personsida(pid))
        w("namn.html", self.namnsida())
        w("kallor.html", self.kallsida())
        if self.s.artiklar:
            (UT / "artiklar").mkdir()
            w("artiklar/index.html", self.artikelindex())
            for a in self.s.artiklar:
                w(f"artiklar/{a['id']}.html", self.artikelsida(a))
        if (ROT / "data" / "bilder.yaml").exists():
            w("bilder.html", self.bildsida())
        if not self.publik:
            w("fragor.html", self.fragesida())
            w("logg.html", self.loggsida())
            w("grenar.html", self.grensida())
        w("omraknare.html", self.omraknare())
        w("slaktforskning.ged", self.gedcom())
        w(".nojekyll", "")
        lackor = self.lackor()
        if lackor:
            shutil.rmtree(UT)
            print("\n".join("LEVANDE NAMNGES: " + l for l in lackor), file=sys.stderr)
            raise SystemExit("Den publika versionen togs bort. Ta bort namnen ur texterna ovan, eller rätta `levande` i personfilen.")
        if self.publik and (nummer := self.kontaktuppgifter()):
            shutil.rmtree(UT)
            print("\n".join("PERSONNUMMER ELLER TELEFONNUMMER: " + l for l in nummer), file=sys.stderr)
            raise SystemExit("Den publika versionen togs bort. Ta bort numren ur texterna i data/ och bygg igen.")
        for l in self.fornamn():
            print("FÖRNAMN PÅ LEVANDE, läs igenom före publicering: " + l)
        for l in self.las_igenom() if self.publik else []:
            print("LÄS IGENOM före publicering: " + l)
        print(f"Byggde {UT.relative_to(ROT)}/ ({'publik' if self.publik else 'fullständig'} version): "
              f"{len(self.P) - len(self.dold)} personsidor, {len(self.dold)} dolda levande.")
        if self.publik and not PROJEKT.get("publik_titel"):
            print("Den publika sajten heter bara 'Släktforskning'. Sätt publik_titel i data/projekt.yaml för en egen rubrik.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--publik", action="store_true", help="dölj levande personer, frågor och logg")
    ap.add_argument("--serva", action="store_true", help="visa sajten på http://localhost:8000 efter bygget (nästa lediga port om den är upptagen)")
    a = ap.parse_args()
    fel, _ = validera(Slakt())
    if fel:
        print("\n".join("FEL: " + f for f in fel))
        raise SystemExit("Avbryter: rätta felen (python3 system/scripts/kontrollera.py).")
    Bygg(a.publik).skriv()
    if a.serva:
        import functools, http.server
        h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(UT))
        for port in range(8000, 8011):
            try:
                server = http.server.ThreadingHTTPServer(("127.0.0.1", port), h)  # nås bara från den här datorn
                break
            except OSError:
                continue
        else:
            raise SystemExit("Portarna 8000–8010 är upptagna. Sajten är byggd men visas inte: stoppa en server som redan körs.")
        print(f"Öppna http://localhost:{port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
