# Släktforskning

Forskningsrepo för ett släktforskningsuppdrag: en person (proband), fyra grenar bakåt. Uppdraget
beskrivs i `data/projekt.yaml`.

Sajten som byggs har ett interaktivt släktträd, en sida per person med källa och konfidens för varje
uppgift, öppna frågor, grenarnas nuläge, källförteckning, forskningslogg, en omräknare för gamla
belopp (KPI) och GEDCOM-export (för Gramps, MyHeritage m.fl.).

## Kom igång

```bash
git clone --recurse-submodules <det här repots adress>
pip install pyyaml
python3 system/scripts/bygg.py --serva      # bygger sajten och visar den på http://localhost:8000
```
Har du redan klonat utan `--recurse-submodules`: `git submodule update --init`.

## Forska med Claude Code

Öppna repot i Claude Code och skriv `/forska` för att ta nästa prioriterade fråga, eller
`/forska <fråge-id>` för en specifik. Agenten söker själv med webbläsaren (Microsofts Playwright MCP)
och Riksarkivets öppna MCP-server, låter en granskare pröva fynden, för in dem i `data/`, loggar och bygger om sajten.

**Lokalt (rekommenderat):** webbläsaren öppnas synligt med en beständig profil. Logga in på
Riksarkivet, ArkivDigital och Geneanet första gången, så finns inloggningen kvar. Riksarkivets
robotkontroll klickar du i själv. Kräver Node.js.

**I Claude Code i molnet:** webbläsaren körs headless, och arkivsajterna måste läggas till bland
miljöns tillåtna värdar, även `riksarkivet-ra-mcp.hf.space` för Riksarkivets MCP. Riksarkivets sökning på webben och Geneanet stoppas av robotkontroller där.

## Struktur

| Sökväg | Innehåll |
|---|---|
| `data/projekt.yaml` | Uppdraget: titel, beskrivning, grennamn, särskilda källor |
| `data/personer/` | En YAML-fil per person – sanningskällan |
| `data/kallor.yaml` | Källregister |
| `data/platser.yaml` | Orternas koordinater för kartan |
| `data/handelser.yaml` | Nyckelhändelser i kartans film |
| `data/artiklar/` | Artiklar med bilder om släkter och ämnen (valfritt) |
| `data/fragor.yaml` | Öppna frågor, nästa steg, döda spår |
| `grenar/<gren>/` | En mapp per gren: specialistkontext, nuläge, logg och bilagor |
| `research/logg.md` | Gemensam forskningslogg |
| `system/` | Verktygen – submodul från `slaktforsk-system` |

## Uppdatera verktygen

```bash
git submodule update --remote system
git commit -am "Uppdatera system"
```

## Publicering

`python3 system/scripts/bygg.py --publik` bygger en version utan levande personer, frågor och logg.
GitHub-workflowen `Sajt` validerar varje push och kan publicera den publika versionen till GitHub
Pages (Actions → Sajt → Run workflow → publicera). Publicering ingår inte i systemet: den som publicerar ansvarar
själv för innehållet, särskilt om levande. Versionen döljer det som går automatiskt, men inte allt.
