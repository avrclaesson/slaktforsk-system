"""Gemensam kod: läs data/, räkna ut släktrelationer, validera, integritetsregler."""
from __future__ import annotations

import datetime as _dt
import difflib
import html
import pathlib
import re
import unicodedata

import yaml

import kpi

SYSTEM = pathlib.Path(__file__).resolve().parent.parent  # slaktforsk-system (submodulen system/)


def _hitta_projekt() -> pathlib.Path:
    """Forskningsrepot som skripten arbetar på. I ett forskningsrepo ligger systemet i system/,
    så projektet är mappen ovanför. SLAKTFORSK_PROJEKT kan peka ut ett annat. I själva
    systemrepot används mall/ som exempelprojekt."""
    import os
    if os.environ.get("SLAKTFORSK_PROJEKT"):
        return pathlib.Path(os.environ["SLAKTFORSK_PROJEKT"]).resolve()
    if (SYSTEM.parent / "data" / "personer").is_dir():
        return SYSTEM.parent
    cwd = pathlib.Path.cwd().resolve()
    for d in (cwd, *cwd.parents):
        if d != SYSTEM and (d / "data" / "personer").is_dir():
            return d
    return SYSTEM / "mall"


ROT = _hitta_projekt()  # forskningsrepots rot
DATA = ROT / "data"

KONFIDENS = ("bekräftad", "att verifiera", "osäker")
GRENAR = ("farfar", "farmor", "morfar", "mormor")
FAKTA = ("fodd", "dod", "begravd")
# Listor av daterade uppgifter. bostad/yrke/ekonomi/utbildning bildar personens livshistoria.
LISTOR = ("vigsel", "sambo", "bostad", "yrke", "ekonomi", "utbildning")
# Fälten en personfil får ha. Andra ger en varning, eftersom de annars tyst utelämnas från trädet och sajten.
PERSONFALT = {"id", "namn", "kon", "tilltal", "kortnamn", "fodd_namn", "andra_namn", "levande", "platshallare", "stamfader", "proband",
              "foraldrar", *FAKTA, *LISTOR, "ort", "anteckning", "kallor"}
_GEMENSAMT = {"datum", "kalla", "konfidens", "anm"}
FAKTAFALT = {"foraldrar": {"far", "mor"}, "fodd": {"ort", "forsamling"}, "dod": {"ort", "forsamling"}, "begravd": {"ort", "forsamling"},
             "vigsel": {"med", "ort", "forsamling"}, "sambo": {"med", "ort", "forsamling"},
             "bostad": {"adress", "forsamling", "ort"}, "yrke": {"titel", "arbetsgivare", "ort", "forsamling"},
             "ekonomi": {"inkomst", "formogenhet", "valuta", "ort", "forsamling"}, "utbildning": {"titel", "ort", "forsamling"}}
PRECISION = ("exakt", "by", "ort", "socken", "osäker")  # hur noga en plats i platser.yaml är utpekad
LEVANDE_GRANS_AR = 100  # okänd status + född inom så många år => behandla som levande
GREN_BAS = {"stam": "Proband och föräldrar", "farfar": "Farfars gren", "farmor": "Farmors gren",
            "morfar": "Morfars gren", "mormor": "Mormors gren", "övrigt": "Övriga"}


# ---------------------------------------------------------------- inläsning
def las_yaml(path: pathlib.Path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def las_projekt(rot: pathlib.Path = DATA) -> dict:
    """Uppdragets inställningar i data/projekt.yaml (titel, beskrivning, grennamn)."""
    f = rot / "projekt.yaml"
    p = (las_yaml(f) if f.exists() else None) or {}
    p.setdefault("titel", "Släktforskning")
    p.setdefault("beskrivning", "")
    p["grenar"] = p.get("grenar") or {}
    return p


def gren_namn(projekt: dict, gren: str, med_efternamn: bool = True) -> str:
    """'Mormors gren (Berg)' om projekt.yaml anger ett namn för grenen."""
    bas = GREN_BAS.get(gren, gren)
    extra = projekt["grenar"].get(gren) if med_efternamn else None
    return f"{bas} ({extra})" if extra else bas


def gren_mappar(projekt: dict) -> dict:
    """Varje gren har en egen mapp (folders as agents): grenar/<gren>-<efternamn>/ om projekt.yaml
    anger ett efternamn för grenen, annars grenar/<gren>/."""
    import unicodedata
    ut = {}
    for g in GRENAR:
        namn = projekt["grenar"].get(g)
        if namn:
            a = unicodedata.normalize("NFKD", str(namn).split("/")[-1]).encode("ascii", "ignore").decode()
            ut[g] = f"{g}-" + re.sub(r"[^a-z0-9]+", "-", a.lower()).strip("-")
        else:
            ut[g] = g
    return ut


GREN_MAPP = gren_mappar(las_projekt())


ARTIKELMARKOR = re.compile(r"!\[\[([a-z0-9-]+)\]\]|\[\[([a-z0-9_]+)(?:\|([^\]]+))?\]\]|\[\^([a-z0-9-]+)\]|\{\{(led|anor):([a-z0-9_]+)\}\}")


def las_artikel(f: pathlib.Path) -> dict:
    """En artikel i data/artiklar/<id>.md: YAML-huvud mellan två rader med ---, sedan brödtext i Markdown."""
    text = f.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    a = (yaml.safe_load(m.group(1)) if m else None) or {}
    a["id"], a["brod"] = f.stem, m.group(2) if m else text
    a["bilder"], a["lankar"], a["fotnoter"], a["leder"] = [], [], [], []
    for bild, person, _, kalla, typ, ana in ARTIKELMARKOR.findall(a["brod"]):
        for lista, x in (("bilder", bild), ("lankar", person), ("fotnoter", kalla), ("leder" if typ == "led" else "lankar", ana)):
            if x and x not in a[lista]:
                a[lista].append(x)
    return a


class Slakt:
    def __init__(self, rot: pathlib.Path = DATA):
        self.personer: dict[str, dict] = {}
        self.fil: dict[str, pathlib.Path] = {}
        for f in sorted((rot / "personer").glob("*.yaml")):
            p = las_yaml(f) or {}
            p.setdefault("id", f.stem)
            self.personer[p["id"]] = p
            self.fil[p["id"]] = f
        self.kallor = {k["id"]: k for k in (las_yaml(rot / "kallor.yaml") or [])}
        self.fragor = las_yaml(rot / "fragor.yaml") or []
        self.projekt = las_projekt(rot)
        self.platser = las_yaml(rot / "platser.yaml") if (rot / "platser.yaml").exists() else None
        self.handelser = (las_yaml(rot / "handelser.yaml") if (rot / "handelser.yaml").exists() else None) or []
        self.film = (las_yaml(rot / "film.yaml") if (rot / "film.yaml").exists() else None) or {}
        self.bilder = (las_yaml(rot / "bilder.yaml") if (rot / "bilder.yaml").exists() else None) or []
        self.artiklar = [las_artikel(f) for f in sorted((rot / "artiklar").glob("*.md"))]
        self.artiklar.sort(key=lambda a: (a.get("ordning", 99), a["id"]))
        self._platsindex = {}
        for x in self.platser or []:
            for n in [x.get("namn")] + (x.get("alias") or []):
                if n:
                    self._platsindex.setdefault(platsnyckel(n), x["id"])
        self._harled()

    # ------------------------------------------------------------ härledning
    def foraldrar(self, pid):
        f = self.personer[pid].get("foraldrar") or {}
        return [x for x in (f.get("far"), f.get("mor")) if x in self.personer]

    def _harled(self):
        P = self.personer
        for p in P.values():
            p["_barn"], p["_partner"] = [], []
        for p in P.values():
            par = self.foraldrar(p["id"])
            for x in par:
                P[x]["_barn"].append(p["id"])
            if len(par) == 2:
                a, b = par
                if b not in P[a]["_partner"]:
                    P[a]["_partner"].append(b)
                    P[b]["_partner"].append(a)
            for v in (p.get("vigsel") or []) + (p.get("sambo") or []):
                m = v.get("med")
                if m in P and m not in p["_partner"]:
                    p["_partner"].append(m)
                    P[m]["_partner"].append(p["id"])
        prob = [p["id"] for p in P.values() if p.get("proband")]
        self.proband = prob[0] if prob else None
        self._relationer()

    def ar_ana(self, a, b):
        """Är a förälder, farförälder osv. till b?"""
        ko, sedda = list(self.foraldrar(b)), set()
        while ko:
            x = ko.pop()
            if x == a:
                return True
            if x not in sedda and x in self.personer:
                sedda.add(x)
                ko += self.foraldrar(x)
        return False

    def _relationer(self):
        """Väg från proband uppåt: lista av 'far'/'mor'. Ger relation, gren och generation."""
        P = self.personer
        for p in P.values():
            p["_vag"] = None
            p["_vagar"] = []
        if not self.proband:
            return
        P[self.proband]["_vag"] = []
        ko = [self.proband]
        while ko:
            pid = ko.pop(0)
            f = P[pid].get("foraldrar") or {}
            for roll in ("far", "mor"):
                x = f.get(roll)
                if x in P and P[x]["_vag"] is None:
                    P[x]["_vag"] = P[pid]["_vag"] + [roll]
                    ko.append(x)
        self._alla_vagar(self.proband, [])
        for p in P.values():
            v = p["_vag"]
            if v is not None:
                p["_generation"] = len(v)
                p["_relation"] = relationsnamn(v) if v else "Proband"
                p["_gren"] = (v[0] + v[1]) if len(v) >= 2 else "stam"
                p["_ana"] = True
            else:
                p["_ana"] = False
        # syskon och andra icke-anor: relation via ett syskon som är ana
        for p in P.values():
            if p["_ana"]:
                continue
            par = set(self.foraldrar(p["id"]))
            syskon = [q for q in P.values() if q["_ana"] and par & set(self.foraldrar(q["id"]))]
            if syskon:
                q = min(syskon, key=lambda q: q["_generation"])
                ord_ = "bror" if p.get("kon") == "M" else "syster"
                halv = "halv" if par != set(self.foraldrar(q["id"])) else ""
                p["_relation"] = f"{q['_relation']}s {halv}{ord_}" if q["_vag"] else f"{halv}{ord_}".capitalize()
                p["_gren"] = q["_gren"]
                p["_generation"] = q["_generation"]
            else:
                p["_relation"] = "Släkting"
                p["_gren"] = "övrigt"
                p["_generation"] = None

    def slaktskap(self, pid, dolda=()) -> str:
        """Kort släktskap räknat från närmaste far- eller morförälder: "Karins mamma", "Karins morfars bror".
        Långt bort anges antalet led. Går namnet inte att visa används relationen till probanden."""
        P, p = self.personer, self.personer[pid]
        ana, bror = p, ""
        if not p["_ana"]:
            par = set(self.foraldrar(pid))
            syskon = [q for q in P.values() if q["_ana"] and par & set(self.foraldrar(q["id"]))]
            if not syskon:
                return ""
            ana = min(syskon, key=lambda q: q["_generation"])
            bror = ("halv" if par != set(self.foraldrar(ana["id"])) else "") + ("bror" if p.get("kon") == "M" else "syster")
        vag = ana["_vag"]
        if len(vag) < 2:
            return p["_relation"]
        x = self.proband
        for roll in vag[:2]:
            x = P[x]["foraldrar"][roll]
        if len(vag) == 2 and not bror:
            x = self.proband
        if x in dolda or P[x].get("platshallare"):
            return p["_relation"]
        namn = P[x].get("tilltal") or P[x]["namn"].split()[0]
        vems = namn if namn[-1] in "sxz" else namn + "s"
        rest = vag if x == self.proband else vag[2:]
        if not rest:
            return f"{vems} {bror}"
        if len(rest) == 1:
            if bror in ("bror", "syster"):
                return f"{vems} " + {("far", "bror"): "farbror", ("far", "syster"): "faster",
                                     ("mor", "bror"): "morbror", ("mor", "syster"): "moster"}[rest[0], bror]
            foralder = {"far": "pappa", "mor": "mamma"}[rest[0]]
            return f"{vems} {foralder}" + (f"s {bror}" if bror else "")
        if len(rest) > 5:
            sida = {"far": "pappans", "mor": "mammans"}[rest[0]]
            vem = f"Syskon till en ana till {namn}" if bror else f"{'Anfader' if p.get('kon') == 'M' else 'Anmoder'} till {namn}"
            return f"{vem}, {len(rest)} led bakåt på {sida} sida"
        r = relationsnamn(rest)
        return f"{vems} {r[0].lower()}{r[1:]}" + (f"s {bror}" if bror else "")

    def _alla_vagar(self, pid, vag):
        """Alla vägar från probanden till varje ana, som listor av id. Mer än en väg betyder anförlust."""
        vag = vag + [pid]
        self.personer[pid]["_vagar"].append(vag)
        for x in self.foraldrar(pid):
            if x not in vag:
                self._alla_vagar(x, vag)

    def vagar(self, p) -> list[list[str]]:
        """Vägarna till en ana som kommer in från flera håll, annars tom lista. Varje väg går från anan
        ned till den ättling där alla vägarna möts."""
        alla = sorted(p["_vagar"], key=len)
        if len(alla) < 2:
            return []
        n = 0
        while len({v[n] for v in alla}) == 1:
            n += 1
        return [v[n - 1:][::-1] for v in alla]

    def delar_linjer(self, p) -> bool:
        """Sant när linjerna delar sig just här: minst två av barnen är anor."""
        return len({v[-2] for v in p["_vagar"] if len(v) > 1}) > 1

    # ------------------------------------------------------------ platser
    def hitta_plats(self, *texter) -> tuple[str | None, bool]:
        """Slå upp en ortstext i data/platser.yaml. Returnerar (plats-id, exakt träff).

        Hela texten prövas först, sedan utan parenteser, sedan varje kommaled från vänster, så
        "Kvarteret 3, Församlingen, Staden" hamnar på det mest detaljerade led som har en plats.
        Exakt träff är False när det första ledet saknas i registret, dvs. platsen är grövre än texten."""
        for text in texter:
            if not text:
                continue
            utan = re.sub(r"\s*\(.*?\)", "", text)
            led = [x for x in utan.split(",") if x.strip()]
            for i, kandidat in enumerate([text, utan] + led):
                pid = self._platsindex.get(platsnyckel(kandidat))
                if pid:
                    return pid, i < 3
        return None, False

    # ------------------------------------------------------------ integritet
    def ar_levande(self, p) -> bool:
        lev = p.get("levande", "okänt")
        if lev is True:
            return True
        if lev is False:
            return False
        if p.get("dod") or p.get("begravd"):
            return False
        ar = artal((p.get("fodd") or {}).get("datum"))
        if ar is None and p.get("platshallare"):
            ar = self._senast_fodd(p["id"])
        if ar is None:
            return True
        return ar >= _dt.date.today().year - LEVANDE_GRANS_AR

    def _senast_fodd(self, pid, sedda=frozenset()) -> int | None:
        """Senaste rimliga födelseår: det egna, annars 15 år före äldsta barnet. En okänd förälder till en
        levande person räknas därför som levande, men inte en okänd ana på 1700-talet."""
        p = self.personer[pid]
        ar = artal((p.get("fodd") or {}).get("datum"))
        if ar is not None or pid in sedda:
            return ar
        barn = [a for b in p["_barn"] if (a := self._senast_fodd(b, sedda | {pid})) is not None]
        if barn:
            return min(barn) - 15
        return _dt.date.today().year if p.get("levande") is True else None

    def dod_utan_belagg(self) -> list[str]:
        """Personer med levande: false men utan dödsuppgift, om de är så sent födda att de kan leva."""
        grans = _dt.date.today().year - LEVANDE_GRANS_AR
        return [pid for pid, p in self.personer.items() if p.get("levande") is False and not p.get("dod") and not p.get("begravd")
                and (self._senast_fodd(pid) or 0) >= grans]

    def namner_levande(self, text: str) -> list[str]:
        """Id för de levande personer som nämns vid namn i en fritext."""
        ut = []
        for q in self.personer.values():
            ord_ = (q.get("namn") or "").split()
            if not ord_ or not self.ar_levande(q) or (q.get("platshallare") and len(ord_) < 2):
                continue
            namn = {q["namn"], f"{ord_[0]} {ord_[-1]}"}
            if q.get("tilltal"):  # ett smeknamn räcker ensamt, ett vanligt förnamn bara med efternamnet
                namn.add(f"{q['tilltal']} {ord_[-1]}" if self.tilltal_i_namn(q) else q["tilltal"])
            if len(ord_) >= 3:
                namn.add(" ".join(ord_[:2]))
            if any(re.search(rf"\b{re.escape(n)}\b", text) for n in namn):
                ut.append(q["id"])
        return ut

    # ------------------------------------------------------------ hjälp
    @staticmethod
    def tilltal_i_namn(p):
        """Var i namnet tilltalsnamnet står, som en regex-träff på helt ord, annars None."""
        t = p.get("tilltal")
        return re.search(rf"(?<!\w){re.escape(t)}(?!\w)", p["namn"]) if t else None

    def visningsnamn_html(self, p) -> str:
        """Som visningsnamn, men säker HTML med tilltalsnamnet i fetstil när det ingår i namnet."""
        n, m = self.visningsnamn(p), self.tilltal_i_namn(p)
        if not m:
            return html.escape(n)
        return (f'<span class="har-tilltal">{html.escape(n[:m.start()])}<b>{html.escape(m.group())}</b>'
                f'{html.escape(n[m.end():])}</span>')

    @staticmethod
    def stamtext(p) -> str:
        """"Stamfader: Berg" eller "Stammoder: Berg" för den som är markerad med fältet stamfader, annars tomt."""
        return f"{'Stammoder' if p['kon'] == 'F' else 'Stamfader'}: {p['stamfader']}" if p.get("stamfader") else ""

    def visningsnamn(self, p) -> str:
        """Namnet som ren text. Tilltalsnamnet skrivs inom parentes bara om det inte redan ingår i namnet."""
        n = p["namn"]
        if p.get("tilltal") and not self.tilltal_i_namn(p):
            n += f" ({p['tilltal']})"
        if p.get("fodd_namn") and p["fodd_namn"] not in p["namn"]:
            n += f", f. {p['fodd_namn']}"
        return n

    def fragor_for(self, pid):
        return [f for f in self.fragor if pid in (f.get("personer") or []) and f.get("status") != "löst"]

    def fragans_grenar(self, q) -> list[str]:
        """Grenarna en fråga hör till, räknat från dess personer. Tom lista: frågan gäller hela trädet."""
        g = {self.personer[x]["_gren"] for x in q.get("personer") or [] if x in self.personer}
        return [x for x in GRENAR if x in g]

    def fragor_i_gren(self, gren) -> list[dict]:
        """Öppna och pågående frågor i en gren (None: hela trädet), viktigast först."""
        fr = [q for q in self.fragor if q.get("status") in ("öppen", "pågår")
              and (gren in self.fragans_grenar(q) if gren else not self.fragans_grenar(q))]
        return sorted(fr, key=lambda q: q.get("prioritet") or 9)

    def konfidens(self, p) -> str:
        """Sämsta konfidens bland personens kärnuppgifter (för färgmarkering i trädet)."""
        if p.get("platshallare"):
            return "platshållare"
        nivaer = []
        for k in FAKTA:
            if p.get(k, {}).get("konfidens"):
                nivaer.append(p[k]["konfidens"])
        if (p.get("foraldrar") or {}).get("konfidens"):
            nivaer.append(p["foraldrar"]["konfidens"])
        for n in ("osäker", "att verifiera", "bekräftad"):
            if n in nivaer:
                return n
        return "okänd"


def platsnyckel(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).replace("?", "")).strip().lower()


def ortsuppgifter(p: dict):
    """Alla uppgifter hos en person som har en ort: (typ, fakta, ortstexter i fallande detaljgrad)."""
    for k in FAKTA + LISTOR:
        v = p.get(k)
        for f in v if isinstance(v, list) else [v]:
            if isinstance(f, dict) and (f.get("ort") or f.get("forsamling")):
                yield k, f, (f.get("ort"), f.get("forsamling"))
    if p.get("ort"):
        yield "ort", {}, (p["ort"],)


# ---------------------------------------------------------------- relationsnamn
PAR = {("far", "far"): "farfar", ("far", "mor"): "farmor", ("mor", "far"): "morfar", ("mor", "mor"): "mormor"}


def relationsnamn(vag: list[str]) -> str:
    delar = []
    i = 0
    while i < len(vag):
        if i + 1 < len(vag):
            delar.append(PAR[(vag[i], vag[i + 1])])
            i += 2
        else:
            delar.append(vag[i])
            i += 1
    s = "s ".join(delar)
    return s[0].upper() + s[1:]


# ---------------------------------------------------------------- datum
DATUM_RE = re.compile(r"^(ca |före |efter )?(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$")


def artal(datum) -> int | None:
    if datum is None:
        return None
    m = re.search(r"\d{4}", str(datum))
    return int(m.group()) if m else None


def giltigt_datum(datum) -> bool:
    return bool(DATUM_RE.match(str(datum)))


def visa_datum(datum) -> str:
    """'1909-11-20' -> '20.11.1909', 'ca 1872' -> 'ca 1872'."""
    if datum is None:
        return ""
    m = DATUM_RE.match(str(datum))
    if not m:
        return str(datum)
    pre, y, mo, d = m.groups()
    s = f"{int(d)}.{int(mo)}.{y}" if d else (f"{int(mo)}.{y}" if mo else y)
    return (pre or "") + s


def gedcom_datum(datum) -> str:
    m = DATUM_RE.match(str(datum or ""))
    if not m:
        return ""
    pre, y, mo, d = m.groups()
    mon = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    s = " ".join(x for x in [str(int(d)) if d else "", mon[int(mo) - 1] if mo else "", y] if x)
    prefix = {"ca ": "ABT ", "före ": "BEF ", "efter ": "AFT "}.get(pre or "", "")
    return prefix + s


# ---------------------------------------------------------------- validering
def okanda_falt(var: str, poster: dict, kanda: set) -> list[str]:
    """En varning per fält som systemet inte känner till, med det fält som troligen avsågs."""
    ut = []
    for k in poster:
        if k in kanda or str(k).startswith("_"):
            continue
        ren = unicodedata.normalize("NFKD", str(k).lower()).encode("ascii", "ignore").decode()
        nara = difflib.get_close_matches(ren, sorted(kanda), 1, 0.7)
        ut.append(f"{var}: okänt fält '{k}', visas inte" + (f" – menas '{nara[0]}'?" if nara else ""))
    return ut


def validera(s: Slakt) -> tuple[list[str], list[str]]:
    fel, varn = [], []
    P = s.personer
    if not s.proband:
        fel.append("Ingen person har proband: true")
    elif sum(1 for p in P.values() if p.get("proband")) > 1:
        fel.append("Mer än en person har proband: true")
    if not (DATA / "projekt.yaml").exists():
        varn.append("data/projekt.yaml saknas – sajten får standardtitel och grennamn")
    for g in s.projekt["grenar"]:
        if g not in GRENAR:
            fel.append(f"projekt.yaml: okänd gren '{g}' (använd {', '.join(GRENAR)})")
    for pid, p in P.items():
        if s.fil[pid].stem != pid:
            fel.append(f"{pid}: filnamnet ({s.fil[pid].name}) matchar inte id")
        if not re.fullmatch(r"[a-z0-9_]+", pid):
            fel.append(f"{pid}: id får bara innehålla a-z, 0-9 och _")
        if p.get("kon") not in ("M", "F"):
            fel.append(f"{pid}: kon måste vara M eller F")
        if not p.get("namn"):
            fel.append(f"{pid}: saknar namn")
        if "stamfader" in p and not (isinstance(p["stamfader"], str) and p["stamfader"].strip()):
            fel.append(f"{pid}: stamfader ska vara släktens namn, t.ex. stamfader: Berg")
        varn += okanda_falt(pid, p, PERSONFALT)
        f = p.get("foraldrar") or {}
        for roll, kon in (("far", "M"), ("mor", "F")):
            x = f.get(roll)
            if x and x not in P:
                fel.append(f"{pid}: foraldrar.{roll} pekar på okänt id '{x}'")
            elif x and P[x].get("kon") != kon:
                fel.append(f"{pid}: foraldrar.{roll} ({x}) har fel kön")
        if f and (f.get("far") or f.get("mor")) and not f.get("konfidens") \
                and not any(P.get(x, {}).get("platshallare") for x in (f.get("far"), f.get("mor"))):
            varn.append(f"{pid}: föräldralänken saknar konfidens")
        fakta = [(k, p.get(k)) for k in FAKTA if p.get(k)]
        for lista in LISTOR:
            v_ = p.get(lista)
            if v_ is not None and not isinstance(v_, list):
                fel.append(f"{pid}.{lista}: ska vara en lista")
                continue
            fakta += [(f"{lista}[{i}]", v) for i, v in enumerate(v_ or [])]
        for i, v in enumerate(p.get("sambo") or []):
            if isinstance(v, dict) and v.get("med") not in P:
                fel.append(f"{pid}.sambo[{i}]: med pekar på okänt id '{v.get('med')}'")
        for i, e in enumerate(p.get("ekonomi") or []):
            if isinstance(e, dict):
                for k in ("inkomst", "formogenhet"):
                    if e.get(k) is not None and not isinstance(e[k], (int, float)):
                        fel.append(f"{pid}.ekonomi[{i}].{k}: ska vara ett tal (kronor), t.ex. 5700")
                ar_, val = artal(e.get("datum")), e.get("valuta")
                belopp = e.get("inkomst") is not None or e.get("formogenhet") is not None
                if val and val not in kpi.mynt():
                    fel.append(f"{pid}.ekonomi[{i}].valuta: okänd valuta '{val}' (använd {', '.join(kpi.mynt())})")
                elif val and ar_ and kpi.varde(val, ar_) is None:
                    varn.append(f"{pid}.ekonomi[{i}]: {val} har ingen kurs år {ar_}, beloppet räknas inte om")
                elif belopp and not val and ar_ and ar_ < 1873:
                    varn.append(f"{pid}.ekonomi[{i}]: beloppet är från före kronan (1873), ange valuta, t.ex. valuta: riksdaler riksgälds")
                if e.get("inkomst") is None and e.get("formogenhet") is None and not e.get("anm"):
                    varn.append(f"{pid}.ekonomi[{i}]: varken inkomst, förmögenhet eller anm")
        if f.get("far") or f.get("mor"):
            fakta.append(("foraldrar", f))
        for namn, fakt in fakta:
            if not isinstance(fakt, dict):
                fel.append(f"{pid}.{namn}: ska vara en mappning")
                continue
            varn += okanda_falt(f"{pid}.{namn}", fakt, _GEMENSAMT | FAKTAFALT[namn.split("[")[0]])
            tomma = [k for k, v in fakt.items() if v is None]
            if tomma:
                fel.append(f"{pid}.{namn}: fält utan värde ({', '.join(map(str, tomma))}) – troligen ett kommatecken "
                           "i en {...}-rad; sätt citattecken runt värdet")
            if fakt.get("datum") is not None and not giltigt_datum(fakt["datum"]):
                fel.append(f"{pid}.{namn}: ogiltigt datum '{fakt['datum']}' (använd ÅÅÅÅ, ÅÅÅÅ-MM-DD, 'ca ÅÅÅÅ')")
            if fakt.get("konfidens") and fakt["konfidens"] not in KONFIDENS:
                fel.append(f"{pid}.{namn}: okänd konfidens '{fakt['konfidens']}'")
            for k in fakt.get("kalla") or []:
                if k not in s.kallor:
                    fel.append(f"{pid}.{namn}: okänd källa '{k}'")
            if fakt.get("konfidens") == "bekräftad":
                typer = {s.kallor[k].get("typ") for k in fakt.get("kalla") or [] if k in s.kallor}
                if not typer & {"primär", "register", "personlig"}:
                    fel.append(f"{pid}.{namn}: 'bekräftad' kräver minst en primär-, register- eller personlig källa")
                if typer == {"personlig"} and (p.get("_generation") or 0) > 2:
                    fel.append(f"{pid}.{namn}: personlig kännedom räcker inte för 'bekräftad' bortom far-/morföräldrar")
            if fakt.get("med") and fakt["med"] not in P:
                fel.append(f"{pid}.{namn}: med pekar på okänt id '{fakt['med']}'")
        for k in p.get("kallor") or []:
            if k not in s.kallor:
                fel.append(f"{pid}.kallor: okänd källa '{k}'")
        # rimlighet: förälder minst 14 och högst 60 år äldre
        fa = artal((p.get("fodd") or {}).get("datum"))
        for x in s.foraldrar(pid):
            xa = artal((P[x].get("fodd") or {}).get("datum"))
            if fa and xa and not (14 <= fa - xa <= 60):
                varn.append(f"{pid}: åldersskillnad mot förälder {x} är {fa - xa} år")
        if p["_vag"] is None and p["_relation"] == "Släkting":
            varn.append(f"{pid}: är inte kopplad till probanden")
    # fritext hos personer som visas publikt får inte nämna levande personer
    levande = {pid for pid, p in P.items() if s.ar_levande(p)}
    synliga_kallor = {k for a in s.artiklar for k in a["fotnoter"]}
    synliga_kallor |= {k for x in s.bilder + s.handelser if not levande & set(x.get("personer") or []) for k in x.get("kalla") or []}
    fritext = {}
    for pid, p in P.items():
        if pid in levande:
            continue
        synliga_kallor |= {k for f in [p.get(k) or {} for k in FAKTA + ("foraldrar",)]
                           + [v for lista in LISTOR for v in p.get(lista) or []] for k in f.get("kalla") or []}
        synliga_kallor |= set(p.get("kallor") or [])
        texter = [p.get("anteckning") or ""] + [str((p.get(k) or {}).get("anm", "")) for k in FAKTA]
        texter += [str((p.get("foraldrar") or {}).get("anm", ""))]
        texter += [str(v.get("anm", "")) for lista in LISTOR for v in p.get(lista) or []]
        fritext[pid] = " ".join(texter)
    for h in s.handelser:
        if not levande & set(h.get("personer") or []):
            fritext[f"handelser.yaml, {h.get('titel')}"] = f"{h.get('titel')} {h.get('text')}"
    fritext["film.yaml"] = " ".join(str(x.get(f) or "") for x in [s.film, s.film.get("slut") or {}, *(s.film.get("kapitel") or [])]
                                    for f in ("titel", "text", "slut") if isinstance(x.get(f), str))
    for b in s.bilder:
        if not levande & set(b.get("personer") or []):
            fritext[f"bilder.yaml, {b.get('id')}"] = f"{b.get('titel')} {b.get('anm') or ''} {b.get('skal') or ''}"
    for a in s.artiklar:
        fritext[f"artiklar/{a['id']}.md"] = f"{a.get('titel')} {a.get('ingress')} {a['brod']}"
    for k in synliga_kallor & set(s.kallor):
        fritext[f"källa {k}"] = " ".join(str(s.kallor[k].get(x) or "") for x in ("titel", "kort", "referens", "anm"))
    for x in s.platser or []:
        fritext[f"plats {x.get('id')}"] = f"{x.get('namn')} {x.get('anm') or ''}"
    fritext["projekt.yaml"] = " ".join(str(s.projekt.get(k) or "") for k in ("publik_titel", "publik_beskrivning"))
    for var, text in fritext.items():
        for q in s.namner_levande(text):
            varn.append(f"{var}: texten nämner {q}, som räknas som levande (syns i publik version)")
    for pid in s.dod_utan_belagg():
        varn.append(f"{pid}: levande: false men ingen dödsuppgift (dod eller begravd) – visas i publik version")
    # platsregistret för kartan
    if s.platser is not None:
        sedda, namnagare = set(), {}
        for x in s.platser:
            i = x.get("id")
            if not re.fullmatch(r"[a-z0-9-]+", str(i or "")) or i in sedda:
                fel.append(f"platser.yaml: id '{i}' saknas, är en dubblett eller har andra tecken än a-z, 0-9 och -")
            sedda.add(i)
            if not x.get("namn"):
                fel.append(f"platser.yaml: {i} saknar namn")
            lat, lon = x.get("lat"), x.get("lon")
            if not (isinstance(lat, (int, float)) and isinstance(lon, (int, float))
                    and -80 <= lat <= 80 and -180 <= lon <= 180):
                fel.append(f"platser.yaml: {i} har ogiltiga koordinater (lat {lat}, lon {lon})")
            if x.get("precision") not in PRECISION:
                fel.append(f"platser.yaml: {i} har okänd precision (använd {', '.join(PRECISION)})")
            for n in {platsnyckel(n) for n in [x.get("namn")] + (x.get("alias") or []) if n}:
                if namnagare.setdefault(n, i) != i:
                    fel.append(f"platser.yaml: '{n}' pekar på både {namnagare[n]} och {i}")
        utan = sorted({next(t for t in texter if t) for p in P.values()
                       for _, _, texter in ortsuppgifter(p) if not s.hitta_plats(*texter)[0]})
        if utan:
            varn.append(f"platser.yaml: {len(utan)} orter saknar plats på kartan: " + "; ".join(utan))
    # nyckelhändelser till kartans film
    plats_id = {x.get("id") for x in s.platser or []}
    for i, h in enumerate(s.handelser):
        var = f"handelser.yaml: händelse {i + 1} ({h.get('titel', 'utan titel')})"
        if not h.get("titel") or not h.get("text"):
            fel.append(f"{var} saknar titel eller text")
        if not giltigt_datum(h.get("datum")):
            fel.append(f"{var} har ogiltigt datum '{h.get('datum')}'")
        if h.get("konfidens") not in KONFIDENS:
            fel.append(f"{var} har okänd konfidens '{h.get('konfidens')}'")
        if h.get("kort") not in (None, True, False):
            fel.append(f"{var}: kort ska vara true eller false")
        if not h.get("kalla"):
            fel.append(f"{var} saknar källa")
        for namn, kanda in (("kalla", s.kallor), ("personer", P), ("platser", plats_id)):
            for x in h.get(namn) or []:
                if x not in kanda:
                    fel.append(f"{var}: okänt id '{x}' i {namn}")
        if h.get("bild") and h["bild"] not in {b.get("id") for b in s.bilder if b.get("fil")}:
            fel.append(f"{var}: bilden '{h['bild']}' finns inte i bilder.yaml eller saknar fil")
    # bildregistret
    bild_id = set()
    for b in s.bilder:
        var = f"bilder.yaml: {b.get('id', 'bild utan id')}"
        if b.get("id") in bild_id:
            fel.append(f"{var}: dubblett-id")
        bild_id.add(b.get("id"))
        for falt in ("id", "titel", "upphov", "licens"):
            if not b.get(falt):
                fel.append(f"{var} saknar {falt}")
        if not b.get("fil") and not b.get("url"):
            fel.append(f"{var} behöver fil eller url")
        if b.get("fil") and not (ROT / "bilder" / b["fil"]).is_file():
            fel.append(f"{var}: filen bilder/{b['fil']} saknas")
        if b.get("url") and not str(b["url"]).startswith("https://"):
            fel.append(f"{var}: url ska börja med https://")
        for x in b.get("personer") or []:
            if x not in P:
                fel.append(f"{var}: okänd person '{x}'")
        for x in b.get("kalla") or []:
            if x not in s.kallor:
                fel.append(f"{var}: okänd källa '{x}'")
        for g in [b["gren"]] if isinstance(b.get("gren"), str) else b.get("gren") or []:
            if g not in GRENAR:
                fel.append(f"{var}: okänd gren '{g}' (använd {', '.join(GRENAR)})")
        if b.get("typ") not in (None, "dokument"):
            fel.append(f"{var}: okänd typ '{b['typ']}' (använd dokument eller utelämna fältet)")
    # artiklarna
    for a in s.artiklar:
        var = f"artiklar/{a['id']}.md"
        if not re.fullmatch(r"[a-z0-9-]+", a["id"]):
            fel.append(f"{var}: filnamnet får bara ha a-z, 0-9 och -")
        for falt in ("titel", "ingress"):
            if not a.get(falt):
                fel.append(f"{var} saknar {falt}")
        if not a["fotnoter"]:
            fel.append(f"{var} saknar källhänvisningar ([^källa])")
        for g in a.get("gren") or []:
            if g not in GRENAR:
                fel.append(f"{var}: okänd gren '{g}' (använd {', '.join(GRENAR)})")
        for x in a["fotnoter"]:
            if x not in s.kallor:
                fel.append(f"{var}: okänd källa '{x}'")
        for x in a["bilder"] + ([a["bild"]] if a.get("bild") else []):
            if x not in {b.get("id") for b in s.bilder if b.get("fil")}:
                fel.append(f"{var}: bilden '{x}' finns inte i bilder.yaml eller saknar fil")
        for x in a["lankar"] + a["leder"]:
            if x not in P:
                fel.append(f"{var}: okänd person '{x}'")
            elif s.ar_levande(P[x]):
                fel.append(f"{var}: länkar till {x}, som räknas som levande")
        for x in a["leder"]:
            if x in P and not P[x].get("_vag"):
                fel.append(f"{var}: {x} har ingen väg till probanden")
    # filmens kapitel
    kapitel = s.film.get("kapitel") or []
    kap_id = [k.get("id") for k in kapitel]
    if len(set(kap_id)) != len(kap_id):
        fel.append("film.yaml: två kapitel har samma id")
    for x in (s.film.get("slut") or {}).get("personer") or []:
        if x not in P:
            fel.append(f"film.yaml: okänd person '{x}' i slut")
    for k in kapitel:
        var = f"film.yaml: kapitel {k.get('id', 'utan id')}"
        for falt in ("id", "titel", "text"):
            if not k.get(falt):
                fel.append(f"{var} saknar {falt}")
        if k.get("gren") and k["gren"] not in GRENAR:
            fel.append(f"{var} har okänd gren '{k['gren']}'")
        led = k.get("personer") or []
        for x in led:
            if x not in P:
                fel.append(f"{var}: okänd person '{x}'")
        for a, b in zip(led, led[1:]):
            if a in P and b in P and not s.ar_ana(a, b):
                fel.append(f"{var}: '{a}' är inte ana till '{b}'")
        if not any(h.get("kapitel") == k.get("id") for h in s.handelser):
            varn.append(f"{var} har inga händelser och visas inte")
    for i, h in enumerate(s.handelser):
        if kapitel and h.get("kapitel") not in kap_id:
            fel.append(f"handelser.yaml: händelse {i + 1} ({h.get('titel')}) saknar giltigt kapitel ur film.yaml")
    ids_fr = set()
    for q in s.fragor:
        if q.get("id") in ids_fr:
            fel.append(f"fråga {q.get('id')}: dubblett-id")
        ids_fr.add(q.get("id"))
        for x in q.get("personer") or []:
            if x not in P:
                fel.append(f"fråga {q.get('id')}: okänd person '{x}'")
        for x in q.get("nasta_steg") or []:
            if not isinstance(x, str):
                fel.append(f"fråga {q.get('id')}: nasta_steg ska vara text – sätt citattecken runt raden {x}")
        if q.get("status") not in ("öppen", "pågår", "löst", "vilande"):
            fel.append(f"fråga {q.get('id')}: ogiltig status")
    anvanda = {k for h in s.handelser for k in h.get("kalla") or []}
    for p in P.values():
        for k in FAKTA:
            anvanda |= set((p.get(k) or {}).get("kalla") or [])
        for lista in LISTOR:
            for v in p.get(lista) or []:
                anvanda |= set(v.get("kalla") or [])
        anvanda |= set((p.get("foraldrar") or {}).get("kalla") or [])
        anvanda |= set(p.get("kallor") or [])
    for q in s.fragor:
        for pr in q.get("provat") or []:
            kk = pr.get("kalla") or []
            if isinstance(kk, str):
                fel.append(f"fråga {q.get('id')}: provat.kalla ska vara en lista, t.ex. [{kk}]")
                kk = [kk]
            for k in kk:
                anvanda.add(k)
                if k not in s.kallor:
                    fel.append(f"fråga {q.get('id')}: okänd källa '{k}'")
    anvanda |= {k for a in s.artiklar for k in a["fotnoter"]} | {k for b in s.bilder for k in b.get("kalla") or []}
    for k in s.kallor:
        if k not in anvanda:
            varn.append(f"källa {k}: används inte av någon person")
    for g, mapp in GREN_MAPP.items():
        for fil in ("CLAUDE.md", "LAGE.md", "logg.md"):
            if not (ROT / "grenar" / mapp / fil).exists():
                varn.append(f"grenar/{mapp}/{fil} saknas ({g}s gren)")
    return fel, varn
