"""Omräknaren: gamla mynt, rimliga gränser och att webbsidan räknar som skriptet."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import kpi  # noqa: E402


class Omraknare(unittest.TestCase):
    def test_varje_ar_fran_1500(self):
        index = kpi.las()
        self.assertEqual(sorted(index), list(range(1500, max(index) + 1)))
        for ar in index:
            self.assertIsNotNone(kpi.omrakna(1, ar, index=index), ar)

    def test_mynten_hanger_ihop_vid_reformerna(self):
        """1777: 1 riksdaler = 6 daler silvermynt = 18 daler kopparmynt = 72 mark. 1873: 1 krona = 1 riksdaler riksmynt."""
        self.assertAlmostEqual(kpi.varde("riksdaler specie", 1777), 6 * kpi.varde("daler silvermynt", 1777))
        self.assertAlmostEqual(kpi.varde("riksdaler specie", 1777), 18 * kpi.varde("daler kopparmynt", 1777))
        self.assertAlmostEqual(kpi.varde("daler silvermynt", 1640), 2 * kpi.varde("daler kopparmynt", 1640))
        self.assertAlmostEqual(kpi.varde("riksdaler specie", 1840), 4 * kpi.varde("riksdaler riksgälds", 1840))
        self.assertEqual(kpi.varde("riksdaler riksmynt", 1873), kpi.varde("kronor", 1873))

    def test_mynt_utanfor_sin_tid(self):
        for valuta, ar in (("kronor", 1850), ("daler silvermynt", 1600), ("riksdaler specie", 1810), ("påhittad", 1800)):
            self.assertIsNone(kpi.omrakna(100, ar, valuta=valuta), (valuta, ar))
        self.assertIsNone(kpi.omrakna(100, 1499))


if __name__ == "__main__":
    unittest.main()
