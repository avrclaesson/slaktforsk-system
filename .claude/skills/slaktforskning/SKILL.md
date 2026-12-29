---
name: slaktforskning
description: Arbetssätt för släktforskningen i det här repot – datamodellen i data/, källor och konfidens, hur fynd förs in, loggas och valideras, och svensk/tornedalsk forskningsmetodik. Använd vid alla ändringar av personer, källor eller frågor, när ett fynd ska föras in, och innan du forskar om en person (anor, kyrkböcker, Sveriges Befolkning, Riksarkivet, Geneanet, farfar/farmor/morfar/mormor).
---

# Släktforskning i det här repot

All data ligger i `data/` som YAML. Sajten i `_site/` är genererad och ändras aldrig för hand.
Repot gäller **ett** forskningsuppdrag med **en** proband. Läs `data/projekt.yaml` först: där står
vem uppdraget gäller, grennamnen och de sekundärkällor som är särskilt viktiga just här.

Referenser (läs vid behov):
- `referens/metod.md` – namn- och ortslogik, bakåtmetoden, svenska och tornedalska källor.
- `referens/sajter.md` – sajter, URL-mönster, inloggning och vad som går att nå automatiskt.
- `referens/sajter.md` → "Riksarkivets MCP" – register, avskrivna domböcker och ortsdata utan webbläsare.
- `referens/webblasare.md` – att forska med Playwright MCP (webbläsarstyrning).

## Datamodell

### `data/projekt.yaml`
`titel` (sajtens rubrik), `beskrivning` (vem och vilka grenar), `grenar` (valfritt efternamn per
gren: `farfar`, `farmor`, `morfar`, `mormor`) och `sarskilda_kallor` (lista med fritext).
Valfritt: `publik_titel` och `publik_beskrivning`, som den publika sajten använder i stället för `titel` och `beskrivning`.
Namnge inga levande där.

### `data/personer/<id>.yaml`
`id` = filnamnet, gemener `a-z0-9_`. Exempel med alla fält:

```yaml
id: karl
namn: Karl Johan Andersson          # namnet enligt källan, inte släktens version. Gård, by och titel hör inte hit: skriv "Olof Jonsson" och lägg byn i ort
kon: M                            # M | F
tilltal: Johan                    # valfritt; fetstil om det ingår i namnet, annars inom parentes
kortnamn: Johan Andersson         # valfritt, namnet på filmens små kort (annars tilltalsnamn + sista efternamnet)
fodd_namn: Nilsson                # flicknamn, valfritt
andra_namn: [Carl Johan (stavning i SvB 1950)]
levande: false                    # true | false | okänt  (okänt + född < 100 år sedan = levande)
platshallare: true                # okänd person, eller far där bara förnamnet är känt (patronymikon)
stamfader: Berg                   # valfritt; släktens namn hos den som tog namnet eller är äldsta kända i släkten. Ger ★ i trädet (Stammoder för F)
proband: true                     # exakt en person
foraldrar:
  far: johan
  mor: maria
  kalla: [vimmerby-c-1909]
  konfidens: bekräftad            # hur väl själva släktskapen är belagd
  anm: Fritext.
fodd:    {datum: '1909-11-20', ort: Vimmerby, kalla: [vimmerby-c-1909], konfidens: bekräftad, anm: ...}
dod:     {datum: '1968', ort: Åre, kalla: [...], konfidens: ...}
begravd: {datum: '1968-06-15', ort: Åre, kalla: [...], konfidens: ...}
vigsel:  [{datum: '1938-12-04', med: elin, kalla: [...], konfidens: ...}]
sambo:   [{med: karl, kalla: [...], konfidens: ...}]   # levde ihop utan känd vigsel; räcker hos den ena, datum valfritt
yrke:    [{datum: '1930', titel: Linjearbetare, arbetsgivare: Televerket, kalla: [...], konfidens: ...}]
bostad:  [{datum: '1946', adress: Uranus 6, Storgatan 4, forsamling: Skara, ort: Skara, kalla: [...], konfidens: ...}]   # flyttkedja
ekonomi: [{datum: '1930', inkomst: 5700, formogenhet: 18000, kalla: [...], konfidens: ..., anm: Taxerad inkomst i kr}]
utbildning: [{datum: '1925', titel: Studentexamen, kalla: [...], konfidens: ...}]
ort: Åre                          # dödsort eller sista kända ort (visas på kortet)
anteckning: |
  Fritext: släktens version av namn, resonemang, syskon som inte är egna poster.
kallor: [hembygd-foto]         # övriga källor som inte hör till en enskild uppgift
```

`bostad`, `yrke`, `ekonomi` och `utbildning` är personens **livshistoria**. Personsidan visar dem
som en tidslinje sorterad på `datum`, så sätt alltid ett årtal (året för källan räcker).
`inkomst`/`formogenhet` är tal (inga mellanslag eller "kr"). Belopp från före 1873 ska ha `valuta`, t.ex. `valuta: daler silvermynt`,
som källan anger: flera sorters daler och riksdaler gällde samtidigt. Framgår sorten inte, utelämna `valuta` och skriv det i `anm`.
Bygget räknar automatiskt om belopp från 1500 och framåt till dagens penningvärde (`system/data/kpi.yaml` och `kpi-historisk.yaml`);
`python3 system/scripts/kpi.py 450 1782 --valuta "riksdaler specie"` gör samma sak i terminalen och `python3 system/scripts/kpi.py --hamta` uppdaterar serien från SCB. Sajten har en omräknarsida. `adress` = kvarter och/eller
gata som källan skriver den; `forsamling` = hemförsamlingen; `ort` = stad/socken.

Datum: `ÅÅÅÅ`, `ÅÅÅÅ-MM`, `ÅÅÅÅ-MM-DD`, med prefix `ca `, `före ` eller `efter ` (alltid i citattecken).
Relation ("Farfars mor"), gren och generation **räknas ut** från `foraldrar`; skriv dem inte. Även anor som kommer in från flera håll hittas automatiskt: kortet får "2 vägar", och vägarna kan visas i trädet.

### `data/platser.yaml` (kartan)
En post per plats: `id`, `namn`, `lat`, `lon`, `precision` (`exakt` | `by` | `ort` | `socken`) och valfria
`alias`. Personfilernas `ort` (annars `forsamling`) kopplas via namn och alias; annars prövas kommaleden
från vänster, så "Gården, Socknen" hamnar på Socknen. `kontrollera.py` varnar för orter som saknar plats:
lägg in dem när du fört in ett fynd. Hittas inte byn i en karttjänst, låt den hamna på socknen – gissa aldrig
en punkt. Se "Koordinater" i `referens/sajter.md`.

Är ortens läge en gissning (t.ex. ett ortnamn i Amerika utan delstat): `precision: osäker` och `anm` med skälet.
Är orten inte identifierad alls, lägg inte in den; varningen får stå kvar tills frågan är löst. Läs personens
anmärkningar och öppna frågor innan du sätter ut en plats, så att en träff på ett likalydande namn inte blir en uppgift.

### `data/handelser.yaml` (kartans film)
Nyckelhändelser som filmen stannar vid: `datum`, `titel`, `text` (en–två meningar), `platser` (id; flera ritas som en
resa i ordning), `personer`, `kalla`, `konfidens`. Bara sådant som redan har stöd i personfilerna. Skriv ut i texten
om något är sägen eller osäkert. Händelser med levande personer visas inte publikt. Lägg till en rad när ett fynd är en bra scen.

### `data/film.yaml` (filmens kapitel, valfri)
Gör filmen till en berättelse: färgförklaring, agenda, ett kapitel per släktlinje, slutkort som visar linjen till probanden och sist hur grenarna möts (sista raden är probanden; med `slut: {personer: [...]}` även syskon).
Varje kapitel har `id`, `titel`, `gren`, `text` (inledning), `slut` (hur det hänger ihop med nästa) och `personer` (linjen, äldst först).
Varje händelse pekar då på sitt kapitel med `kapitel: <id>`. Händelser med `kort: true` bildar en kort version (sikta på 5 minuter, minst en per kapitel). Börja med linjen som går längst bak. Inga namn på levande i texterna.

### `data/bilder.yaml` (bildregister, valfritt)
Foton från museer och andra: `id`, `titel` (vad bilden visar), `upphov` (fotograf och museum), `licens`, `url` (museets sida), `fil` (i `bilder/`),
`datum` (när fotot togs) eller `taget` i fritext ("på 1890-talet", "1915–1916"), `personer`, `gren`, `anm`. Utan `fil` visas bara en länk, t.ex. när museet spärrar nedladdning. Bilderna visas på sidan Bilder, på personsidorna
och i filmen (`bild: <id>` på en händelse). Skriv i titeln om en plats är fotograferad långt efter händelsen. Koppla bara en person till en bild när
bildtexten eller släkten pekar ut personen; annars är det en öppen fråga.
Sidan Bilder visar grenens färg och klickbara personer med släktskap räknat från närmaste far- eller morförälder ("Karins morfars bror"). En platsbild utan `personer` får dem från händelsen i filmen som använder bilden.
Skriv i `anm` vad bilden visar, utifrån museets beskrivning: vilka som står var, platsen och vem som lämnat uppgifterna. Tiden visas först; saknas den står
"Året är inte känt". Säg när dateringen är museets uppskattning.
Skriv alltid `skal` på en platsbild: en mening om vem i släkten som hör ihop med platsen ("Karins pappa Johan föddes här"), utan namn på
levande. Ange `kalla` (käll-id ur `kallor.yaml`) för påståendet i `skal`; den visas som en liten länkad rad längst ner. Saknas `skal` visas filmens händelse i stället. Används bilden inte i filmen anger du även `gren` (`farfar`/`farmor`/`morfar`/`mormor`, eller en lista).

Ett utsnitt ur en kyrkbok får `typ: dokument` och hamnar under "Ur kyrkböckerna".

### `data/artiklar/<id>.md` (artiklar med bilder, valfritt)
En berättelse om en släkt eller ett ämne, på sidan Artiklar. Överst ett YAML-huvud mellan två rader med `---`: `titel`, `ingress`, `gren` (lista),
`bild` (omslag, id ur `bilder.yaml`) och `ordning` (heltal). Sedan brödtext i Markdown med dessa tillägg:
- `[[karl]]` eller `[[karl|smeden Karl]]` länkar till en person. Levande personer får varken länkas eller nämnas.
- `![[stationen]]` på en egen rad visar en bild ur `bilder.yaml` med bildtext och fotograf.
- `[^vimmerby-c-1909]` direkt efter ett påstående ger en liten siffra och en rad i källistan längst ner. Minst en krävs.
- `{{led:karl}}` på en egen rad visar linjen från personen fram till det yngsta ledet som inte lever, med konfidens per led.
- `{{anor:karl}}` på en egen rad visar en liten antavla: föräldrar, far- och morföräldrar och deras föräldrar, med senaste yrket.
- En tabell skrivs med `|` mellan cellerna och raden `|---|---|` under rubrikerna. En cell som `=1400 kr` får en stapel, i skala mot tabellens största tal.
Skriv ut vad som är osäkert i löptexten och ge aldrig en artikel högre säkerhet än personfilen har. Ny uppgift? För in den i personfilen först.

### `data/kallor.yaml`
`id`, `titel`, `typ`, valfritt `url`, `referens` (exakt arkivreferens), `anm` och `kort` (kort namn i trädets källfilter). Typer:
`personlig` (probandens kännedom om närmaste familj), `primär` (kyrkbok, folkräkning, bouppteckning),
`register` (index byggt på primärkälla: Sveriges Befolkning, BiS, gravregister), `sekundär`
(släktböcker, andras träd, artiklar), `ledtråd` (släktens minne). Gör en ny källpost per konkret
post, t.ex. `vimmerby-c-1900-nr12`, och skriv källraden rakt av i `referens`
(t.ex. "Vimmerby (H) C:7 (1895–1905), bild 120, sida 11").

### `data/fragor.yaml`
`id`, `prioritet` (1–3), `status` (`öppen` / `pågår` / `löst` / `vilande`), `personer`, `fraga`,
`bakgrund`, `nasta_steg` (konkreta sökinstruktioner), `provat` (`{datum, var, kalla, resultat}`),
`fraga_slakten: true` om svaret troligast finns hos levande släktingar.

Det här är den enda platsen för öppna frågor och nästa steg. `python3 system/scripts/gren.py [gren]` skriver ut dem per gren.
En löst fråga har inga `nasta_steg`: ta bort de gjorda, och flytta det som är värt att göra ändå (t.ex. en primärkälla till
något som redan är säkert) till en annan öppen fråga, gärna en samlingsfråga per gren som `kompletteringar-morfar` med prioritet 3.
Det som inte ska göras nu får `status: vilande`, inte en lägre prioritet än 3.

## Konfidens – regler
- `bekräftad`: läst i primärkälla eller register, och identiteten säkrad (namn + datum + ort stämmer).
  Valideringen kräver minst en källa av typ primär/register (eller personlig för närmaste familjen).
- `att verifiera`: från sekundärkälla, index med låsta fält, eller primärkälla där identiteten inte
  är helt säker.
- `osäker`: slutledning, motstridiga uppgifter eller bara släktens minne.
- Höj aldrig konfidens utan att ha läst posten själv. Sänk den när källor motsäger varandra och
  beskriv motsägelsen i `anm`.

## Samla hela posten – inte bara namnet
Varje gång du läser en post (folkräkning, husförhör, SvB, gravregister, Vem är vem, bouppteckning)
ska **allt** den säger om personen in, inte bara det som besvarar frågan:
- **Bostad** med år, adress (kvarter/gata/gård), församling och ort – en rad per källa och år.
  Ger flyttkedjan.
- **Yrke** med år (och arbetsgivare om det står). Yrket ändras över livet; spara varje titel.
- **Ekonomi**: inkomst och förmögenhet (FR 1930 har båda; bouppteckningar ger tillgångar och skulder;
  taxeringslängder och mantalslängder ger inkomst/taxering).
- **Utbildning**: skolbildning (FR 1930), examina och studier (Vem är vem).
- **Civilstånd, inflyttningsår och "inflyttad från"** – i `anm` eller `anteckning`.
- **Hemort vid döden och gravplats** från gravregistret – `dod`/`begravd` + `bostad`.
- **Hushållets övriga medlemmar** – syskon som egna personer, tjänstefolk och inneboende i `anteckning`.
Se `referens/metod.md` → "Vad varje källa ger".

## Arbetsgång för ett fynd
1. **Identitet först.** Stämmer namn (med varianter), födelsedatum, ort och familj? Två av tre räcker
   inte om ett namn är vanligt. Vid tvekan: `att verifiera` och skriv varför.
2. **För in** i personfilen. Ny person: ny fil, och peka om barnets `foraldrar` om en platshållare
   ersätts (ta bort platshållarfilen). Syskon från "samma hushåll" läggs in som egna personer.
3. **Källa:** ny post i `kallor.yaml` med exakt referens. Spara gärna en skärmdump av posten i
   `grenar/<gren>/bilagor/<person-id>-<kort-beskrivning>.png` och skriv filnamnet i källans `anm`.
4. **Frågor:** uppdatera `fragor.yaml`: bocka av steg, lägg till nya steg, för in döda spår i
   `provat`, sätt `status: löst` och töm `nasta_steg` när frågan är besvarad.
5. **Logga** i grenens `grenar/<gren>/logg.md` under dagens datum: vad som söktes, var, vad som
   hittades, och vad som *inte* gav något. Skriv om grenens `LAGE.md` så att den visar nuläget, och
   lägg varaktiga lärdomar om källorna under "Lärdomar" i grenens `CLAUDE.md`. Ändringar som rör
   hela trädet loggas i `research/logg.md`.
6. **Validera:** `python3 system/scripts/kontrollera.py` ska ge 0 fel. Läs varningarna: åldersvarningar
   kan avslöja förväxlingar. Rader med `INAKTUELLT` pekar ut text som halkat efter `data/` och stoppar committen.
   Rader med `GRANSKA` är öppna frågor som kan ha blivit besvarade, se steg 6 i skillen `forska`.
7. **Bygg** `python3 system/scripts/bygg.py`, kontrollera personsidan och ge användaren länken till sajten utan att bli
   ombedd. Är den inte redan igång: kör `python3 system/scripts/bygg.py --serva` i bakgrunden och ge adressen som skrivs ut
   (normalt `http://localhost:8000`). Annars räcker det att användaren laddar om sidan. I en molnsession når användaren inte
   localhost; säg det. Gör en artefakt eller publicera bara om användaren ber om det.

## Integritet
- Levande personer: namn och årtal räcker. Aldrig adresser, telefonnummer, personnummer eller
  exakta åldrar från telefonbokssajter (eniro, hitta.se, ratsit).
- Sätt `levande: false` bara när döden är belagd (eller personen är begravd).
- Den publika sajten (`bygg.py --publik`) döljer levande personer samt frågor och logg. Okända föräldrar (`platshallare`) till
  nutida personer räknas som levande tills de har `dod` eller `levande: false`. Uppgifter om döda visas.
- Bygget avbryts och säger var om en levande persons hela namn, ett personnummer eller ett telefonnummer står kvar i en text.
  Skriv om texten; kringgå inte.
- **Före publicering:** läs raderna `FÖRNAMN PÅ LEVANDE` och `LÄS IGENOM` från bygget. Läs sedan själv alla anteckningar, `anm`,
  artiklar och bildtexter som visas, och leta efter sådant skriptet inte ser: födelsedag, adress, hälsa, tro eller annat om en
  levande utan att namnet står där ("sonen, född 1960, är sjuk"). Titta på varje foto. Berätta för användaren vad du ändrat och
  vad som är tveksamt, och publicera först när användaren sagt ja.

## Svara användaren
Säg vad som hittades och med vilken säkerhet, vad som inte gick att hitta, och vilket nästa steg
som kräver användaren (inloggning, CAPTCHA, fråga släkten, skärmdump av en låst post).
