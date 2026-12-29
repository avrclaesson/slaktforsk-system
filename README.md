# slaktforsk-system

Gemensamt system för släktforskning med Claude Code: datamodell, validering, sajtbygge med
interaktivt släktträd, forskningsagenter och arbetsmetod. Varje forskningsuppdrag – en person och
hennes eller hans anor – har ett eget repo, och det här repot ligger i det som git-submodul i `system/`.

```
august-slaktforsk/          tuva-slaktforsk/          ditt-repo/
├── data/  grenar/  …       ├── data/  grenar/  …     ├── data/  grenar/  …
└── system/  ───────────────┴── system/  ─────────────┴── system/   → slaktforsk-system
```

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
Claude frågar efter det du vet om personen och familjen, och fyller i `data/`. Skriv sedan
`/forska` för att ta nästa forskningsfråga. Se `mall/README.md` för hur ett forskningsrepo används.

På Windows kräver länkarna till skills och agenter att symboliska länkar är påslagna i git
(`git config --global core.symlinks true` och Utvecklarläge i Windows).

## Vad som finns här

| Sökväg | Innehåll |
|---|---|
| `scripts/slakt.py` | Datamodell: läser `data/`, räknar ut relation, gren och generation, validerar, integritetsregler |
| `scripts/kontrollera.py` | Validering – körs efter varje ändring |
| `scripts/inaktuellt.py` | Letar text som halkat efter `data/`: lösta frågor med steg kvar, gamla `LAGE.md`, okända id, lösa bilagor. Körs av `kontrollera.py` |
| `scripts/gren.py` | Skriver ut en grens anor och öppna frågor ur `data/` |
| `scripts/bygg.py` | Bygger sajten till `_site/` (fullständig eller `--publik` utan levande personer) |
| `scripts/kpi.py`, `data/kpi.yaml` | Omräkning av gamla belopp med SCB:s KPI |
| `webb/karta.js`, `webb/karta-geo.json` | Kartan: släktens platser, filter per gren och år. Platserna står i `data/platser.yaml` |
| `scripts/playwright-mcp.sh` | Startar webbläsaragenten (synlig lokalt, headless i molnet) |
| `scripts/tailscale.sh` | Serverar sajten privat i ett tailnet |
| `scripts/nytt_projekt.py` | Startar ett nytt forskningsrepo från `mall/` och länkar skills och agenter |
| `webb/`, `vendor/` | Sajtens CSS och JavaScript, d3 och family-chart (pinnade) |
| `.claude/skills/` | `slaktforskning` (datamodell, källor, metod) och `/forska` (en forskningsrunda) |
| `.claude/agents/` | `forskare` (söker i arkiv) och `granskare` (prövar fynd innan de förs in) |
| `mall/` | Startfiler för ett nytt forskningsrepo – fungerar också som testprojekt |

## Riksarkivets MCP i ett befintligt repo

Nya repon får servern från `mall/`. I ett befintligt repo, efter att submodulen uppdaterats:

```bash
claude mcp add --transport http --scope project riksarkivet https://riksarkivet-ra-mcp.hf.space/mcp
```

Kopiera också raderna med `riksarkivet` från `system/mall/.claude/settings.json` till repots
`.claude/settings.json`. I molnet ska `riksarkivet-ra-mcp.hf.space` finnas bland miljöns tillåtna värdar.

## Rensa inaktuell text i ett befintligt repo

Efter att submodulen uppdaterats visar `python3 system/scripts/kontrollera.py` rader som börjar med `INAKTUELLT`. De är
varningar och stoppar varken bygget eller workflowen. Avsnitten "Öppet" och "Nästa konkreta steg" i `LAGE.md` ska bort:
flytta först det som saknas i `data/fragor.yaml` dit.

## Utveckla systemet

Skripten hittar forskningsrepot själva: mappen ovanför `system/`, eller `SLAKTFORSK_PROJEKT` om den
är satt. Körs de direkt i det här repot används `mall/` som exempel:

```bash
python3 scripts/kontrollera.py && python3 scripts/bygg.py   # testar mot mall/
```

Ändringar här når forskningsrepona när de kör `git submodule update --remote system` och committar.
Håll repot fritt från verkliga personer: exempel använder påhittade namn.
