# slaktforsk-system

Gemensamt system för släktforskningsrepon. Det används som git-submodul i `system/` i varje
forskningsrepo (t.ex. `august-slaktforsk`, `tuva-slaktforsk`). Arbetsspråk är svenska.

- Allt här ska fungera för vilket uppdrag som helst. Inga verkliga personer, släkter eller
  uppdragsspecifika källor – sådant hör hemma i forskningsrepots `data/projekt.yaml` och `grenar/`.
- Skripten skiljer på `SYSTEM` (det här repot: `scripts/`, `webb/`, `vendor/`, `data/kpi.yaml`) och
  `ROT` (forskningsrepot: `data/`, `grenar/`, `research/`, `bilder/`, `_site/`). Se `scripts/slakt.py`.
- Skills och agenter i `.claude/` länkas in i forskningsrepona av `scripts/nytt_projekt.py`. Kommandon
  i dem skrivs som de körs från forskningsrepots rot: `python3 system/scripts/...`.
- `mall/` är startfilerna för ett nytt forskningsrepo. Ändras datamodellen ska mallen följa med.
- Testa: `python3 scripts/kontrollera.py && python3 scripts/bygg.py && python3 scripts/bygg.py --publik`
  (kör mot `mall/`), och `python3 -m unittest discover tests` (påhittad familj; att levande inte läcker), och helst även i ett riktigt forskningsrepo.
