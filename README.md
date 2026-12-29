# slaktforsk-system

Gemensamt system för släktforskning med Claude Code: datamodell, validering, sajtbygge med
interaktivt släktträd, forskningsagenter och arbetsmetod. Resultatet är en egen webbplats
om släkten, som byggs från början och visas på användarens dator. Varje forskningsuppdrag – en person och
hennes eller hans anor – har ett eget repo, och det här repot ligger i det som git-submodul i `system/`.

```
august-slaktforsk/          tuva-slaktforsk/          ditt-repo/
├── data/  grenar/  …       ├── data/  grenar/  …     ├── data/  grenar/  …
└── system/  ───────────────┴── system/  ─────────────┴── system/   → slaktforsk-system
```

**Ny på Claude och GitHub?** Läs guiden [Släktforska med Claude](https://avrclaesson.github.io/slaktforsk-system/)
(källan är `docs/index.html`). Den visar hur man kommer igång utan att kunna programmera och hur systemet hänger ihop.

## Börja från början

Du behöver git, Python 3.10+ med PyYAML, och för webbläsaragenten Node.js och Chrome.

```bash
mkdir min-slaktforsk && cd min-slaktforsk && git init
git submodule add https://github.com/avrclaesson/slaktforsk-system system
python3 system/scripts/nytt_projekt.py
pip install pyyaml
python3 system/scripts/kontrollera.py
```

Öppna sedan mappen i Claude Code och skriv till exempel "starta uppdraget för Anna Andersson".
Claude frågar efter det du vet om personen och familjen, fyller i `data/`, bygger en webbplats med träd, karta och
källor och ger dig länken (`http://localhost:8000`, bara på din dator). Du behöver inte be om den. Skriv sedan
`/forska` för att ta nästa forskningsfråga. Se `mall/README.md` för hur ett forskningsrepo används.

På Windows kräver länkarna till skills och agenter att symboliska länkar är påslagna i git
(`git config --global core.symlinks true` och Utvecklarläge i Windows).

## Vad som finns här

| Sökväg | Innehåll |
|---|---|
| `scripts/slakt.py` | Datamodell: läser `data/`, räknar ut relation, gren och generation, validerar, integritetsregler |
| `scripts/kontrollera.py` | Validering – körs efter varje ändring |
| `scripts/inaktuellt.py` | Letar text som halkat efter `data/`: lösta frågor med steg kvar, gamla `LAGE.md`, okända id, lösa bilagor. Körs av `kontrollera.py` |
| `scripts/granska.py` | Listar öppna frågor vars personer ändrats sedan frågan granskades. Stoppar inget |
| `scripts/commitvakt.py` | Hook i Claude Code: stoppar `git commit` så länge det finns fel eller inaktuell text |
| `scripts/gren.py` | Skriver ut en grens anor och öppna frågor ur `data/` |
| `scripts/bygg.py` | Bygger sajten till `_site/` (fullständig eller `--publik` utan levande personer) |
| `scripts/kpi.py`, `data/kpi.yaml`, `data/kpi-historisk.yaml` | Omräkning av belopp från 1500 och framåt, även daler och riksdaler |
| `webb/karta.js`, `webb/karta-geo.json` | Kartan: släktens platser, filter per gren och år. Platserna står i `data/platser.yaml` |
| `scripts/playwright-mcp.sh` | Startar webbläsaragenten (synlig lokalt, headless i molnet) |
| `scripts/tailscale.sh` | Serverar sajten privat i ett tailnet |
| `scripts/nytt_projekt.py` | Startar ett nytt forskningsrepo från `mall/` och länkar skills och agenter |
| `webb/`, `vendor/` | Sajtens CSS och JavaScript, d3 och family-chart (pinnade) |
| `.claude/skills/` | `slaktforskning` (datamodell, källor, metod) och `/forska` (en forskningsrunda) |
| `.claude/agents/` | `forskare` (söker i arkiv) och `granskare` (prövar fynd innan de förs in) |
| `docs/index.html` | Guiden för nybörjare, visas med GitHub Pages. Ändras arbetssättet ska guiden följa med |
| `mall/` | Startfiler för ett nytt forskningsrepo – fungerar också som testprojekt |

## Riksarkivets MCP i ett befintligt repo

Nya repon får servern från `mall/`. I ett befintligt repo, efter att submodulen uppdaterats:

```bash
claude mcp add --transport http --scope project riksarkivet https://riksarkivet-ra-mcp.hf.space/mcp
```

Kopiera också raderna med `riksarkivet` från `system/mall/.claude/settings.json` till repots
`.claude/settings.json`. I molnet ska `riksarkivet-ra-mcp.hf.space` finnas bland miljöns tillåtna värdar.

## Rensa inaktuell text i ett befintligt repo

Efter att submodulen uppdaterats visar `python3 system/scripts/kontrollera.py` rader som börjar med `INAKTUELLT`. De
stoppar commits i Claude Code och GitHub-kontrollen, men inte sajtbygget. Avsnitten "Öppet" och "Nästa konkreta steg" i `LAGE.md` ska bort:
flytta först det som saknas i `data/fragor.yaml` dit.

Vakten slås på genom att kopiera `hooks` från `system/mall/.claude/settings.json` till repots `.claude/settings.json`, och
`--strikt` i `.github/workflows/sajt.yml`. Läs sedan frågorna mot personfilerna och kör `granska.py --klar alla` en gång.

## Omfattning och ansvar

Systemet är två saker: ett sätt att släktforska med Claude, och en webbplats om släkten på användarens egen dator. Att lägga ut
webbplatsen på nätet ingår inte. `bygg.py --publik` är ett hjälpmedel som döljer levande personer så långt det går automatiskt. Det är
ingen garanti och gör inte sajten förenlig med dataskyddsreglerna. Den som publicerar eller delar ansvarar själv för innehållet,
för samtycke och för rätten till bilderna.

## Licens och förväntningar

MIT, se `LICENSE`. Biblioteken i `vendor/` har egna licenser, se `vendor/README.md`. Systemet är gjort för svenska källor, med extra
stöd för Tornedalen, och är provat på Linux; Windows är inte provat. Det kommer utan support. Claude kan ha fel om släktskap: kontrollera källorna.

## Utveckla systemet

Skripten hittar forskningsrepot själva: mappen ovanför `system/`, eller `SLAKTFORSK_PROJEKT` om den
är satt. Körs de direkt i det här repot används `mall/` som exempel:

```bash
python3 scripts/kontrollera.py --strikt && python3 scripts/bygg.py   # testar mot mall/
python3 -m unittest discover tests
```

Ändringar här når forskningsrepona när de kör `git submodule update --remote system` och committar.
Håll repot fritt från verkliga personer: exempel använder påhittade namn.
