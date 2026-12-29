# Släktforskning

Repo för ett släktforskningsuppdrag: strukturerad data, en forskningslogg och en statisk sajt som
byggs från datan. Arbetsspråk är svenska. **Vem uppdraget gäller står i `data/projekt.yaml`.**

Verktygen ligger i **`system/`**, en git-submodul (repot `slaktforsk-system`) som delas av alla
forskningsrepon. Ändra inte i `system/` härifrån – förbättringar görs i `slaktforsk-system` och
hämtas med `git submodule update --remote system`. Skillsen och agenterna i `.claude/` är länkar in i
`system/`. Saknas `system/` efter en klon: `git submodule update --init`.

## Nytt uppdrag?
Om `data/projekt.yaml` fortfarande innehåller `FÖRNAMN EFTERNAMN` är uppdraget inte startat. Fråga
då användaren om probanden (namn, kön, födelseår och -ort), föräldrar och far-/morföräldrar som
probanden känner till, vem som är uppdragsgivare och om de samtycker till publicering. Fyll sedan i
`projekt.yaml`, byt namn på `data/personer/proband.yaml`, lägg in de kända personerna, skriv de
första frågorna i `data/fragor.yaml`, döp om grenmapparna efter efternamnen och skriv en första
post i `research/logg.md`.

Avsluta uppstarten med att visa sajten (se nedan), utan att användaren ber om det, även om trädet bara har några få personer.

## Sajten – visa den utan att bli ombedd
Resultatet av arbetet är en webbplats med träd, karta, personer och källor. Användaren kanske inte vet att den finns, så
berätta det och ge länken när uppdraget startas, efter varje pass som ändrat `data/` och när någon säger "visa sajten".
1. Kör `python3 system/scripts/bygg.py --serva` **i bakgrunden** (kommandot avslutas inte av sig självt).
2. Läs adressen i utskriften, normalt `http://localhost:8000`, och skriv den som en länk med en mening om vad som är nytt.
3. Är den redan igång i den här sessionen: kör bara `python3 system/scripts/bygg.py` och be användaren ladda om sidan.

- Sajten ligger på användarens dator och nås bara därifrån. Länken slutar fungera när sessionen stängs; starta den igen nästa gång.
- Öppna inte `_site/index.html` som fil, och be inte användaren göra det: då blir trädet och kartan tomma.
- Gör ingen artefakt och lägg inte ut sajten på nätet om inte användaren ber om det.
- I en molnsession når användaren inte localhost. Säg det och föreslå att mappen öppnas i Claude på den egna datorn.

## Karta
- `data/projekt.yaml` – uppdragets titel, beskrivning, grennamn och särskilda källor.
- `data/personer/<id>.yaml` – en fil per person. **Enda sanningskällan.** Relation, gren och
  generation räknas ut automatiskt från `foraldrar`; skriv dem inte för hand.
- `data/platser.yaml` – orternas koordinater för kartan. `data/handelser.yaml` – händelser i kartans film.
- `data/film.yaml` – filmens kapitel. `data/bilder.yaml` – bildregister. `data/artiklar/<id>.md` – artiklar med
  bilder om släkter och ämnen (alla tre valfria).
- `data/kallor.yaml` – källregister. `data/fragor.yaml` – öppna frågor, nästa steg och döda spår.
  `data/granskat.yaml` – när varje fråga senast jämfördes med personfilerna. Skrivs av `granska.py`.
- `grenar/<gren>/` – **en mapp per gren, en agent per mapp** (se nedan). `research/logg.md` – gemensam
  logg för pass som rör hela trädet eller flera grenar.
- `bilder/` – foton av personer. `arkiv/` – orörda originalfiler från tidigare arbete. Ändra aldrig.
- `system/` – verktygen (submodul): `scripts/` (validering, sajtbygge, KPI), `webb/`, `vendor/`,
  skills och agenter, och den gemensamma KPI-serien `system/data/kpi.yaml`.

## Grenar – mappen är agenten
Roten är dispatcher. Forskning om en gren görs *i* grenens mapp, som har:
`CLAUDE.md` (specialistkontext: arkiv, fallgropar, lärdomar), `LAGE.md` (kort nuläge – skrivs
om efter varje pass), `logg.md` (grenens logg, nyaste först) och `bilagor/` (skärmdumpar).

Mappnamnet är `grenar/<gren>-<efternamn>/` enligt `grenar` i `data/projekt.yaml` (t.ex.
`grenar/mormor-berg/`), eller bara `grenar/<gren>/` om grenen saknar efternamn. Byter du efternamn
i `projekt.yaml` ska mappen döpas om.

Datan ligger ändå bara i `data/`. Grenmapparna innehåller kunskap om *hur* man forskar i grenen,
inte personuppgifter. Efter ett pass: uppdatera grenens `LAGE.md` och `logg.md`, och lägg varaktiga
lärdomar om källorna under "Lärdomar" i grenens `CLAUDE.md`.

## Regler
- Läs skillen `slaktforskning` innan du ändrar data eller forskar. `/forska` kör en forskningsrunda.
- Varje uppgift har `kalla` och `konfidens` (`bekräftad` / `att verifiera` / `osäker`).
  `bekräftad` kräver primär- eller registerkälla. Andras träd och släktböcker är `att verifiera`.
- Släktens minne är en ledtråd. Vid avvikelse gäller källans version; släktens noteras i `anteckning`.
- Levande personer: aldrig adresser, telefonnummer eller personnummer. Den publika sajten
  (`--publik`) döljer levande och de med okänd status födda de senaste 100 åren. Gå igenom "Före publicering" i skillen
  `slaktforskning` innan den läggs ut.
- Skriv varje uppgift på ett ställe. Fakta om personer står i personfilen, öppna frågor och nästa steg i
  `data/fragor.yaml`. Grenens lista skrivs ut av `gren.py`; kopiera den aldrig till `LAGE.md` eller `CLAUDE.md`.
- Efter varje ändring i `data/`: kör `python3 system/scripts/kontrollera.py` (0 fel och 0 inaktuella,
  annars stoppas committen) och logga i
  grenens `logg.md` (eller `research/logg.md` om ändringen rör flera grenar).
- Ett repo per uppdrag. För aldrig in personer, källor eller anteckningar från ett annat
  uppdrag, även om släkterna möts. Notera i så fall bara att en koppling finns.
- CAPTCHA och inloggning sköts av användaren. Kringgå aldrig spärrar.

## Kommandon (från repots rot)
```bash
python3 system/scripts/kontrollera.py          # validera, och leta inaktuell text
python3 system/scripts/granska.py              # öppna frågor som kan ha blivit besvarade
python3 system/scripts/gren.py                 # öppna frågor per gren
python3 system/scripts/gren.py morfar          # en grens anor, frågor och nästa steg
python3 system/scripts/bygg.py                 # bygg fullständig sajt till _site/
python3 system/scripts/bygg.py --publik        # bygg publik version
python3 system/scripts/bygg.py --serva         # bygg och visa på http://localhost:8000 (kör i bakgrunden)
python3 system/scripts/kpi.py 5700 1930        # räkna om ett belopp till dagens penningvärde
system/scripts/tailscale.sh start              # servera privat i ditt tailnet (stop för att sluta)
git submodule update --remote system           # hämta senaste versionen av verktygen
```
Kräver Python 3.10+ med PyYAML (`pip install pyyaml`).
