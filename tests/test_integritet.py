"""Den publika sajten får inte röja levande personer. Alla namn är påhittade.

    python3 -m unittest discover tests
"""
import datetime
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml

SYSTEM = pathlib.Path(__file__).resolve().parent.parent
I_AR = datetime.date.today().year

PERSONER = [
    {"id": "tuvalisa_1990", "namn": "Tuvalisa Påhittsson", "kon": "F", "proband": True, "levande": True,
     "foraldrar": {"far": "bosse", "mor": "majken_1960", "konfidens": "osäker"}, "kallor": ["personbevis"]},
    {"id": "majken_1960", "namn": "Majken Påhittsson", "kon": "F", "fodd": {"datum": str(I_AR - 60)},
     "foraldrar": {"far": "gammelkarl", "mor": "okand_mormor", "konfidens": "osäker"}},
    # platshållare: nära i tiden räknas de som levande, långt bak inte
    {"id": "bosse", "namn": "Bosse Hemligsson", "kon": "M", "platshallare": True},
    {"id": "okand_mormor", "namn": "Hemfrid Doldsdotter", "kon": "F", "platshallare": True},
    {"id": "gammelkarl", "namn": "Gammelkarl Påhittsson", "kon": "M", "levande": False,
     "fodd": {"datum": "1890", "ort": "Exempelby", "kalla": ["dopbok"], "konfidens": "bekräftad"},
     "vigsel": [{"datum": "1950", "med": "majken_1960"}],
     "foraldrar": {"far": "uraldrig", "konfidens": "osäker"}},
    {"id": "uraldrig", "namn": "Olof", "kon": "M", "platshallare": True},
    # avliden namne till en levande: ett foto med bara namnet är tvetydigt
    {"id": "majken_1850", "namn": "Majken Påhittsson", "kon": "F", "levande": False},
]
KALLOR = [{"id": "dopbok", "titel": "Exempelby C:1", "typ": "primär"},
          {"id": "personbevis", "titel": "Personbevis för Tuvalisa", "typ": "primär"}]
BILDER = ["tuvalisa_1990.jpg", "tuvalisa_1990-2.jpg", "tuvalisa-pahittsson.jpg", "tuvalisa-pahittsson-brollop.jpg",
          "majken-pahittsson.jpg", "gammelkarl.jpg", "gammelkarl-2.jpg", "majken_1850.jpg"]
HEMLIGT = ["tuvalisa", "majken_1960", "bosse", "hemligsson", "hemfrid", "doldsdotter", "okand_mormor",
           "personbevis", "uppdragsgivare"]


class Integritet(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.rot = pathlib.Path(tmp.name) / "repo"
        shutil.copytree(SYSTEM / "mall", self.rot, ignore=shutil.ignore_patterns("_site"))
        (self.rot / "data/personer/proband.yaml").unlink()
        for p in PERSONER:
            self.skriv(f"data/personer/{p['id']}.yaml", p)
        self.skriv("data/kallor.yaml", KALLOR)
        self.skriv("data/projekt.yaml", {"titel": "Släktforskning – Tuvalisa Påhittsson",
                                         "beskrivning": "Uppdragsgivare: Tuvalisa Påhittsson"})
        for b in BILDER:
            (self.rot / "bilder" / b).write_bytes(b"x")

    def skriv(self, fil, data):
        (self.rot / fil).write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")

    def kor(self, skript, *arg):
        r = subprocess.run([sys.executable, str(SYSTEM / "scripts" / skript), *arg], capture_output=True, text=True,
                           env={**os.environ, "SLAKTFORSK_PROJEKT": str(self.rot), "PYTHONIOENCODING": "utf-8"},
                           encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_inget_om_levande_i_nagon_publik_fil(self):
        self.kor("bygg.py", "--publik")
        for f in (self.rot / "_site").rglob("*"):
            rel = str(f.relative_to(self.rot / "_site"))
            if f.is_dir() or rel.startswith("assets"):
                continue
            text = (rel + "\n" + f.read_text(encoding="utf-8")).lower()
            for ord_ in HEMLIGT:
                self.assertNotIn(ord_, text, f"{ord_} finns i {rel}")

    def test_publika_foton(self):
        self.kor("bygg.py", "--publik")
        self.assertEqual({f.name for f in (self.rot / "_site/bilder").iterdir()},
                         {"gammelkarl.jpg", "gammelkarl-2.jpg", "majken_1850.jpg"})
        self.assertNotIn("majken-pahittsson.jpg", (self.rot / "_site/personer/majken_1850.html").read_text("utf-8"))

    def test_filnamn_med_mellanslag(self):
        (self.rot / "bilder/Gammelkarl Påhittsson 2.jpg").write_bytes(b"x")
        (self.rot / "bilder/Tuvalisa Påhittsson.jpg").write_bytes(b"x")
        (self.rot / "bilder/kalas-2019.jpg").write_bytes(b"x")
        ut = self.kor("bygg.py", "--publik")
        foton = {f.name for f in (self.rot / "_site/bilder").iterdir()}
        self.assertIn("Gammelkarl Påhittsson 2.jpg", foton)
        self.assertFalse(foton & {"Tuvalisa Påhittsson.jpg", "kalas-2019.jpg"})
        self.assertIn("kalas-2019.jpg", ut)

    def test_nummer_stoppar_publikt_bygge(self):
        fil = "data/personer/gammelkarl.yaml"
        gammelkarl = next(p for p in PERSONER if p["id"] == "gammelkarl")
        def bygg(text):
            self.skriv(fil, {**gammelkarl, "fodd": {**gammelkarl["fodd"], "datum": "1890-03-01"}, "anteckning": text})
            return subprocess.run([sys.executable, str(SYSTEM / "scripts/bygg.py"), "--publik"], capture_output=True, text=True,
                                  env={**os.environ, "SLAKTFORSK_PROJEKT": str(self.rot), "PYTHONIOENCODING": "utf-8"}, encoding="utf-8")
        for text in ("tel 0511-123 45", "ring 070-123 45 67", "0701234567", "+46 70 123 45 67", "telefon 08 123 456 78",
                     "19600203-1234", "600203-1234"):
            r = bygg(text)
            self.assertEqual(r.returncode, 1, text)
            self.assertIn("PERSONNUMMER ELLER TELEFONNUMMER", r.stderr)
            self.assertFalse((self.rot / "_site").exists())
        for text in ("18900301-1234", "telefon 12 34", "född 1890-03-01, död 1950-10-10", "C:7 (1895-1905), bild 120", "A0000001_00041",
                     "SE/RA/420013/02", "1914-1918", "https://exempel.se/0511-12345"):
            r = bygg(text)
            self.assertEqual(r.returncode, 0, text + r.stderr)

    def test_id_vid_anforlust(self):
        self.skriv("data/personer/okand_mormor.yaml", {"id": "okand_mormor", "namn": "Hemfrid Doldsdotter", "kon": "F", "platshallare": True,
                                                       "foraldrar": {"far": "uraldrig", "konfidens": "osäker"}})
        self.kor("bygg.py", "--publik")
        d = json.loads((self.rot / "_site/data.json").read_text("utf-8"))
        vagar = [x for p in d["personer"] for v in p["vagar"] for x in v]
        self.assertTrue(vagar)
        self.assertLessEqual(set(vagar), {p["id"] for p in d["personer"]})

    def test_att_lasa_igenom(self):
        self.skriv("data/personer/bosse.yaml", {"id": "bosse", "namn": "Bosse Hemligsson", "kon": "M", "levande": False})
        self.skriv("data/bilder.yaml", [
            {"id": "kalas", "titel": "Kalaset", "upphov": "Familjen", "licens": "privat", "fil": "gammelkarl.jpg", "kalla": ["museet"]}])
        self.skriv("data/kallor.yaml", KALLOR + [{"id": "museet", "titel": "Museet", "typ": "sekundär"}])
        ut = self.kor("bygg.py", "--publik")
        self.assertIn("LÄS IGENOM före publicering: bosse har levande: false", ut)
        self.assertIn("bilden kalas (Kalaset) saknar personer", ut)
        self.assertNotIn("uraldrig", ut)
        self.assertIn("bosse: levande: false men ingen dödsuppgift", self.kor("kontrollera.py"))
        self.assertIn('id="museet"', (self.rot / "_site/kallor.html").read_text("utf-8"), "länken från bilden ska fungera")

    def test_tradet_hanger_ihop(self):
        self.kor("bygg.py", "--publik")
        d = json.loads((self.rot / "_site/data.json").read_text("utf-8"))
        ids = {p["id"] for p in d["personer"]}
        self.assertEqual(len(ids), len(PERSONER))
        self.assertIn(d["start"], ids)
        for p in d["personer"]:
            refs = p["foraldrar"] + p["barn"] + p["partner"] + [v["med"] for v in p["vigsel"]]
            self.assertLessEqual(set(refs), ids)
        self.assertTrue((self.rot / "_site/personer/uraldrig.html").exists(), "gammal platshållare ska synas")

    def test_fullstandig_version_visar_allt(self):
        self.kor("bygg.py")
        self.assertEqual({f.name for f in (self.rot / "_site/bilder").iterdir()}, set(BILDER))
        self.assertIn("Tuvalisa", (self.rot / "_site/index.html").read_text("utf-8"))
        self.assertIn('../bilder/tuvalisa_1990.jpg', (self.rot / "_site/personer/tuvalisa_1990.html").read_text("utf-8"))
        self.assertIn("Personbevis", (self.rot / "_site/kallor.html").read_text("utf-8"))

    def test_varnar_for_levande_i_text_som_publiceras(self):
        self.skriv("data/kallor.yaml", [{**KALLOR[0], "anm": "Avfotad av Tuvalisa Påhittsson"}, KALLOR[1]])
        self.skriv("data/projekt.yaml", {"publik_titel": "Anor till Tuvalisa Påhittsson"})
        ut = self.kor("kontrollera.py")
        self.assertIn("källa dopbok: texten nämner tuvalisa_1990", ut)
        self.assertIn("projekt.yaml: texten nämner tuvalisa_1990", ut)
        self.assertNotIn("källa personbevis: texten nämner", ut)


if __name__ == "__main__":
    unittest.main()
