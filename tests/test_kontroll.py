"""Provar den strikta kontrollen, granskningslistan och commitvakten i en tillfällig kopia av mallen."""
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest

SYSTEM = pathlib.Path(__file__).resolve().parent.parent
FRAGA = """- id: prov-fraga
  prioritet: {prio}
  status: öppen
  personer: [proband]
  fraga: "Prov?"
  nasta_steg: ["Sök"]
"""


class Kontroll(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.rot = pathlib.Path(self.tmp.name).resolve() / "repo"
        shutil.copytree(SYSTEM / "mall", self.rot, ignore=shutil.ignore_patterns("_site"))
        shutil.copytree(SYSTEM, self.rot / "system", ignore=shutil.ignore_patterns(".git", "_site", "__pycache__"))
        subprocess.run(["git", "init", "-q", str(self.rot)], check=True)
        self.annat = self.rot.parent / "annat"
        subprocess.run(["git", "init", "-q", str(self.annat)], check=True)
        self.fraga(1)

    def fraga(self, prio):
        (self.rot / "data" / "fragor.yaml").write_text(FRAGA.format(prio=prio), encoding="utf-8")

    def kor(self, skript, *arg, **kw):
        miljo = {k: v for k, v in os.environ.items() if k != "SLAKTFORSK_PROJEKT"}
        return subprocess.run([sys.executable, f"system/scripts/{skript}", *arg], cwd=self.rot, env=miljo,
                              capture_output=True, text=True, **kw)

    def vakt(self, kommando, cwd=None):
        return self.kor("commitvakt.py", input=json.dumps({"cwd": str(cwd or self.rot), "tool_input": {"command": kommando}}))

    def test_strikt(self):
        self.assertEqual(self.kor("kontrollera.py", "--strikt").returncode, 0)
        self.fraga(4)
        self.assertEqual(self.kor("kontrollera.py").returncode, 0)
        self.assertEqual(self.kor("kontrollera.py", "--strikt").returncode, 1)

    def test_publik_namnger_inga_levande(self):
        d = self.rot / "data"
        (d / "projekt.yaml").write_text("titel: Släktforskning – Anna Provberg\nbeskrivning: Anor för Anna Provberg.\n", encoding="utf-8")
        (d / "personer" / "proband.yaml").write_text("id: proband\nnamn: Anna Maria Provberg\nkon: F\nproband: true\nlevande: true\n"
                                                     "foraldrar: {far: far, kalla: [egen-kannedom], konfidens: bekräftad}\n", encoding="utf-8")
        far = "id: far\nnamn: Karl Provberg\nkon: M\nlevande: false\nanteckning: {}\n"
        (d / "personer" / "far.yaml").write_text(far.format("Smed."), encoding="utf-8")
        r = self.kor("bygg.py", "--publik")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        text = "".join(f.read_text(encoding="utf-8") for f in (self.rot / "_site").rglob("*") if f.suffix in (".html", ".json", ".ged"))
        self.assertIn("Karl Provberg", text)
        self.assertNotIn("Anna Provberg", text)
        self.assertNotIn("FÖRNAMN", r.stdout)
        (d / "personer" / "far.yaml").write_text(far.format("Annas far."), encoding="utf-8")
        r = self.kor("bygg.py", "--publik")
        self.assertEqual(r.returncode, 0)
        self.assertIn("FÖRNAMN PÅ LEVANDE", r.stdout)
        (d / "personer" / "far.yaml").write_text(far.format("Far till Anna Provberg."), encoding="utf-8")
        r = self.kor("bygg.py", "--publik")
        self.assertEqual(r.returncode, 1)
        self.assertRegex(r.stderr, r"LEVANDE NAMNGES: proband i .*personer/far\.html")
        self.assertFalse((self.rot / "_site").exists())
        self.assertEqual(self.kor("bygg.py").returncode, 0)

    def test_okant_falt(self):
        fil = self.rot / "data" / "personer" / "proband.yaml"
        fil.write_text(fil.read_text(encoding="utf-8") + "föräldrar: {far: x}\nyrken: []\nfodd: {datum: '1990', årt: Skara}\n", encoding="utf-8")
        r = self.kor("kontrollera.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for text in ("'föräldrar', visas inte – menas 'foraldrar'?", "menas 'yrke'?", "proband.fodd: okänt fält 'årt'"):
            self.assertIn(text, r.stdout)

    def test_gamla_mynt(self):
        """Belopp från före kronan räknas om bara när det står vilket mynt det är."""
        fil = self.rot / "data" / "personer" / "proband.yaml"
        bas = fil.read_text(encoding="utf-8")
        skriv = lambda valuta: fil.write_text(bas + "ekonomi:\n- {datum: '1782', formogenhet: 450" + valuta + "}\n", encoding="utf-8")
        skriv("")
        self.assertIn("ange valuta", self.kor("kontrollera.py").stdout)
        self.assertEqual(self.kor("bygg.py").returncode, 0)
        sida = self.rot / "_site" / "personer" / "proband.html"
        self.assertIn("450 (okänt mynt)", sida.read_text(encoding="utf-8"))
        skriv(", valuta: riksdaler specie")
        self.assertNotIn("valuta", self.kor("kontrollera.py").stdout)
        self.assertEqual(self.kor("bygg.py").returncode, 0)
        self.assertRegex(sida.read_text(encoding="utf-8"), r"450 riksdaler specie \(≈ \d+ \d+ kr i 20\d\d års")
        skriv(", valuta: rdr")
        r = self.kor("kontrollera.py")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("okänd valuta 'rdr'", r.stdout + r.stderr)

    def test_serva_bara_lokalt(self):
        miljo = {k: v for k, v in os.environ.items() if k != "SLAKTFORSK_PROJEKT"}
        p = subprocess.Popen([sys.executable, "system/scripts/bygg.py", "--serva"], cwd=self.rot, env=miljo, stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        port = next(int(m.group(1)) for rad in p.stdout if (m := re.search(r"http://localhost:(\d+)", rad)))
        socket.create_connection(("127.0.0.1", port), 5).close()
        with self.assertRaises(OSError):  # en annan adress på samma dator: servern lyssnar inte på alla
            socket.create_connection(("127.0.0.2", port), 2)

    def test_vakt(self):
        self.assertEqual(self.vakt("git commit -m x").returncode, 0)
        self.fraga(4)
        r = self.vakt("git add -A && git commit -m x")
        self.assertEqual(r.returncode, 2)
        self.assertIn("prioritet 4", r.stderr)
        for k in ("(cd ../annat && ls); git commit -m x", "git -c user.name=x commit", f"cd /tmp && git -C {self.rot} commit"):
            self.assertEqual(self.vakt(k).returncode, 2, k)
        self.assertEqual(self.vakt(f'cd "{self.rot}" && git commit', cwd="/tmp").returncode, 2)
        for k in ("git status", "ls", "git commit-tree x", f"cd {self.annat} && git commit -m x", "git -C ../annat commit"):
            self.assertEqual(self.vakt(k).returncode, 0, k)

    def test_granska(self):
        self.assertIn("inte granskade än: prov-fraga", self.kor("kontrollera.py").stdout)
        self.kor("granska.py", "--klar", "prov-fraga")
        self.assertIn("Inget att granska", self.kor("granska.py").stdout)
        fil = self.rot / "data" / "personer" / "proband.yaml"
        fil.write_text(fil.read_text(encoding="utf-8") + "\nprov: 1\n", encoding="utf-8")
        r = self.kor("kontrollera.py")
        self.assertIn("GRANSKA: fråga prov-fraga: ändrat sedan", r.stdout)
        self.assertNotEqual(self.kor("granska.py", "--klar", "finns-inte").returncode, 0)


if __name__ == "__main__":
    unittest.main()
