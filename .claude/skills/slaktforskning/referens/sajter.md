# Sajter och ingångar

"Inloggning" = användaren loggar in själv i webbläsaren som Playwright MCP styr (se webblasare.md).

**I Claude Code i molnet** måste miljön släppa igenom sajterna nedan (tillåtna värdar).
Testat 2026-12-13: Riksarkivets startsida går att nå headless, men sökning, NAD och bildvisning
visar en ALTCHA-robotkontroll ("Jag är inte en robot"). Originalbilderna går däremot att hämta från bildservern, se "Läsa originalbilder". Geneanet visar Cloudflares robotkontroll
("Just a moment…") och går inte att använda i molnet – kör Geneanet-sökningar lokalt, där
användaren klarar kontrollen i det synliga fönstret. Försök aldrig kringgå kontrollen.

| Sajt | Vad | Inloggning | Tips |
|---|---|---|---|
| sok.riksarkivet.se | Kyrkböcker (bildvisning), Sveriges Befolkning, dödbok, BiS | Delvis (gratis konto) | Sök församling → serie → volym; navigera till år via INNEHÅLL-trädet; zooma för handstil |
| app.arkivdigital.se | Färgfotade kyrkböcker, Sveriges Befolkning 1860–1960 (namnsök) | Ja (betal) | Bäst för namnsök i SvB; "Länktips" ger volym |
| www.svenskagravar.se | Gravregister med gravsatta | Nej, men JS-sida | Kräver riktig webbläsare (Playwright), inte WebFetch |
| www.gravar.se | Gravregister (andra kommuner) | Nej | Komplement till SvenskaGravar, täcker andra pastorat. Pröva båda. Visar födelse-, döds- och gravsättningsdag, hemort, gravplats och ibland foto av stenen |
| sv.geneanet.org | Register och andras träd | Delvis (premium låser fält) | Register: `https://sv.geneanet.org/fonds/individus/?go=1&nom=EFTERNAMN&prenom=FÖRNAMN&place__0__=ORT&size=50` |
| gw.geneanet.org | Öppna GeneWeb-träd | Nej | `https://gw.geneanet.org/ANVÄNDARE?n=efternamn&p=förnamn&type=fiche` – föräldrar och syskon i klartext. Alltid `att verifiera` |
| www.familysearch.org | Index och bildfilmer | Ja (gratis) | Sök "Sweden, Births and Baptisms"; ger ofta bara index |
| www.myheritage.se | SvB-index, träd | Ja (betal) | SvB-index (t.ex. 1940) |
| forum.rotter.se | Anbytarforum | Nej för läsning | Bästa stället att efterlysa en person eller ett gårdsnamn |
| ortnamnsregistret.isof.se | Ortnamn | Nej | Kontrollera gårds- och bynamn per socken |
| digitaltmuseum.se, samlingar.vbm.se | Foton | Nej | Namngivna personfoton; kontrollera licens innan de läggs i `bilder/` |
| tidningar.kb.se | Svenska dagstidningar, men även fria böcker (släktböcker, matriklar, elevlistor): dödsnotiser, kungörelser, rättsmål | Nej till ca 1906, nyare på bibliotek | Fungerar i molnet via `https://data.kb.se/search?searchGranularity=part&q=ORD` med `Accept: application/json`; sidbild via `imageServiceId` + `/full/2480,/0/default.jpg` |
| stockholmskallan.stockholm.se | Stockholms adresskalender 1882–1926: yrke och adress | Nej | PDF med maskinläst text per namnintervall. Filerna ligger på sklivedata.blob.core.windows.net. Följ telefonnumret mellan åren |
| erikkuoksu.se | Släktutredningar för övre Tornedalen (PDF): birkarlar, gårdar, bouppteckningar, namnskick | Nej | Listan finns på sidan "Forskning och källmaterial". Sök på gårdsnamnet i flera PDF:er; en gård nämns ofta i en annan släkts utredning |
| familjenbostrom.se/genealogi/norrbotten/ | Lokalforskning om Tornedalen som PDF: Torneå kompanis soldater 1700–1721 med utdrag ur rullor och domböcker | Nej | Stora filer; kör `pdftotext -layout` och sök på gård och namn |
| familjenbostrom.se/genealogi/ (Bure, Rehn m.fl.) | Stora stamtavlor för Skellefteå, Piteå och Luleå: Johan Bures släktbok jämförd med skattelängder | Nej | Hänvisar per uppgift och skriver ut "möjligen" och avvikande åsikter. Läs den bredvid Kuoksus antavlor, som är kortare och utan reservationer |
| runeberg.org/hernosandh/ | Hernösands stifts herdaminne (Bygdén): präster i hela Norrland, med föräldrar, hustrur, barn och barnens makar | Nej | Sidfilens nummer är tryckt sidnummer + 2. Andra stift har egna herdaminnen; sök stiftets namn + "herdaminne" Hela delens OCR-text laddas ner med `runeberg.org/download.pl?mode=ocrtext&work=hernosandh/1` (–4) och kan sökas på gårdar, bynamn och svärsöner. |
| runeberg.org | Vem är Vem, matriklar, Sveriges statskalender | Nej | Hela texten: `https://runeberg.org/download.pl?mode=ocrtext&work=VERK` (UTF-8). Felläsningar förekommer |
| digital.ub.umu.se | Sveriges taxeringskalender 1912 och 1919: inkomst | Nej | Stänger anslutningen från molnet; öppna i vanlig webbläsare |
| hiski.genealogia.fi | Finska kyrkboksutdrag (HisKi) | Nej | Ylitornio/Alatornio för Tornedalen före 1809 |
| digi.narc.fi / astia.narc.fi | Finska Riksarkivets digitaliserade kyrkböcker | Delvis | Komplement till HisKi |

## Läsa originalbilder (Riksarkivets IIIF-server)
Fungerar utan robotkontroll när `lbiiif.riksarkivet.se` är tillåten värd i miljön. Testad 2026-12-27.
- Adress: `https://lbiiif.riksarkivet.se/arkis!BILDID/full/1900,/0/default.jpg`, där BILDID är t.ex. `A0000001_00041`. Bildnumret har alltid fem siffror.
- Volymens id finns i länken `sok.riksarkivet.se/bildvisning/<id>` i MCP-svaren (`browse_document` på referenskoden).
- Hämta **en bild i taget** med paus och omförsök. Parallella anrop ger 500 och 503.
- Hitta rätt uppslag: ta två bilder, läs år och sidnummer och räkna fram resten. Bildnummer och sidnummer glider isär inom volymen.
- 401 och 403 betyder att volymen är spärrad (yngre församlings- och födelseböcker, ofta id som börjar på 8000, och en del C-id). Lämna den åt användaren.
- Folkräkningarnas avskrift på webben visar i hushållslistan bara födelseår. Dagen står i originalet (knappen Bild) eller i födelseboken.
- Födelsebokens kolumn "sida i församlingsboken" leder till hushållet, med vigseldatum, inflyttning och barn som dog små.
- Kontrollera en förälders födelsedag i flera syskons poster. Prästen skrev ofta av fel.
- Stämmer förnamn och datum i dopboken men inte patronymikonet är det troligen en annan person.
- Kontrollera att bilden är hel: servern kan svara 200 med en avhuggen fil. Öppna den med Pillow `load()` och hämta om vid fel.
- Sidnumret och bildnumret följs åt med fast avstånd inom en volym. Läs en sida, räkna ut skillnaden och hoppa direkt till rätt bild.
- Församlingsböcker från omkring 1900 är ibland öppna även när äldre husförhörslängder i samma socken är spärrade. Pröva båda.

## Riksarkivets MCP (`mcp__riksarkivet__*`)
Riksarkivets egen öppna server ([ra-mcp](https://github.com/AI-Riksarkivet/ra-mcp)). Ingen inloggning och ingen robotkontroll. Testad 2026-12-26.

**Är servern nere?** Den drivs som ett öppet försök och kan vara pausad ("The space is paused", 503; så var det 2026-12-29). Då saknas
verktygen eller ger fel. Säg det till användaren, försök inte starta den, och sök i stället på `sok.riksarkivet.se` i webbläsaren och med
WebSearch. En sökning som inte gick att göra är inget dött spår: skriv den inte i `provat`.

| Verktyg | Vad | När |
|---|---|---|
| `dds_search_fodelse`, `_doda`, `_vigsel` | Namnregister över födda, döda och vigda, 1600-tal till 1914/1951/1929 | Bara län med täckning, se nedan |
| `search_transcribed`, `browse_document` | Fritext i AI-avskrivna handskrifter, mest domstolar på 1600–1700-talen; hela sidans text | Personer, gårdar och brott före husförhören |
| `search_metadata` | Arkivkatalogen: kyrkoarkiv, serier, volymer och referenskoder | Hitta rätt volym |
| `rosenberg_search_rosenberg` | Rosenbergs lexikon: byar och gårdar med socken och härad | Identifiera ett gårdsnamn |
| `tora_search_tora` | Koordinater för historiska bebyggelser | `platser.yaml` |
| `court_search_*`, `sjomanshus_search_*`, `faltjagare_search_faltjagare`, `specialsok_search_*`, `aktiebolag_search_*`, `search_sbl` | Domboksregister (Västra härad, Medelstad), sjömän, Jämtlands fältjägare, fångar och kurhuspatienter, bolag och styrelser, biografier | När yrke eller ort pekar dit |

**Vad smalregistren faktiskt ger** (prövat 2026-12-26): fordonsregistret (`wincars`) har hemort men inga ägarnamn.
Rösträttslistorna 1913–14 täcker bara några län. SBL-verktyget ger titel men inte alltid text. Styrelseregistret blandar
namnar: slå alltid upp bolagets säte och ändamål (`aktiebolag_search_bolag`) innan en träff knyts till en person.

**Rätt kyrkbok direkt:** `search_metadata` med "<socken> kyrkoarkiv" (bläddra med `offset`) ger volym, årtal och bildvisningslänk även
för socknar som inte är avskrivna. Ge användaren länken till rätt födelse- eller vigselbok i stället för bara volymnamnet.
"Hovrätternas brottmål" (`search_transcribed` på ett ovanligt släktnamn) är ofta avskrivna för 1800-talet.

**Stockholms stadsarkiv** (sok.stadsarkivet.stockholm.se, Rotemansarkivet) bryter anslutningen från molnet. Sök i användarens webbläsare.

**Bruk och gruvor:** sök bergstingens protokoll med `search_transcribed` (Bergskollegium SE/RA/420013/02 och bergmästarnas
arkiv). De har årliga arbetarlängder med titlar och släktnamn, medan dop- och vigselregistren ofta bara har förnamn. Så kan
en "Erik, gruvfogde" få sitt efternamn.

**Födda, döda och vigda – täckning per län** (sökning på "Anna" i alla län):
- God: Blekinge, Kristianstad, Malmöhus, Västernorrland, Jämtland. Det gäller länet, inte varje församling eller år.
- Delvis: Gotland (döda och vigda, inga födda), Halland (enstaka födda och döda, inga vigda).
- Inga träffar: övriga län, bland dem Norrbotten, Västerbotten, Kalmar, Stockholm och Göteborg.

Täckningen skiljer sig mellan församlingar i samma län. Kontrollerat 2026-12-26 (sökning på "Andersson"/"Nils" i födda):
- God från 1600–1700-talet: Åre, Undersåker, Kall, Mörsil, Sunne; Boteå. Resele och Ådals-Liden har vigda och döda.
- Inget: Själevad, Anundsjö, Sidensjö, Nätra, Arnäs, Härnösand.
- Slutåret varierar. Åre har födda till omkring 1880, trots att registret som helhet går till 1914.

Pröva först en vanlig sökning ("Andersson") i församlingen. Noll träffar där täckning saknas är inget dött spår. Skriv det inte i `provat`.

**Födda, döda och vigda – sökteknik**
- `forsamling` matchar delar av namn: "Lid" (Södermanland) ger Ådals-Liden. Läs alltid län i svaret.
- Träfflistan är luddig och tar med poster där bara ett av namnen stämmer. Räkna bara rader där barn, far och mor stämmer.
- Födelseposter saknar ofta by, vigselposter har den för båda. Ta vigseln först (by, titel, "bondeson"), sedan barnen, sedan döda i byn.
- Sök även bara på byns namn i vigda och döda: det ger alla hushåll och visar om det finns en rival med samma namn.
- Skriv faderns namn med alla stavningar (Göransson/Jöransson, Per/Pehr/Pär, Märta/Märet). Ställ frågorna en i taget; parallella anrop hänger sig.

**Kungliga brev och präster**
- Riksregistraturet (`SE/RA/1112.1/B`) och dess register är avskrivna. Präster och tjänstemän syns vid tillsättning, gåva och tvist, ofta med sådant som
  herdaminnet utelämnar. Sök på latinska kasus: -ius, -io, -ij, -ium. Läs även bilden före och efter.

**Sökteknik**
- Alla ord måste finnas med. `AND`, `OR` och citerade fraser fungerar inte i `search_transcribed`; gör en sökning per stavning.
- Använd `ord~1` för felläsningar och `ord*` för ändelser. Pröva gammal stavning.
- Kyrkoarkiv: sök `"<socken> kyrkoarkiv"` i `search_metadata`, eller serien i `keyword` och socknen i `place`.
  Husförhörslängder är i regel inte avskrivna; där ger servern bara volymen.
- TORA söker på byn, inte socknen: "Övertorneå" ger inget, "Matarengi" ger träff.
- `view_bild` (Bild ID från registret) och `view_document` ger en bildadress. Bildservern har svarat 403 i molnet; be då
  användaren öppna bilden.

**Som källa:** registret är typ `register` och AI-avskriften en maskinläsning med fel. För in som `att verifiera` tills
originalbilden är läst. Ange referenskod, sida och Bild ID i `referens`.

**Integritet:** servern är extern. Sök bara på avlidna, och håll `research_context` allmänt ("dödsuppgift i Jämtland, 1800-tal"),
utan namn på levande eller på uppdragsgivaren.

## Släktböcker och sekundärkällor för uppdraget
Står i `data/projekt.yaml` under `sarskilda_kallor`. De är `att verifiera` tills de är belagda.

## När en sajt inte går att nå
- Sök samma verk på annat håll först: en avskrift på en privat sajt finns ofta i original på Runeberg eller KB.
- WebSearch kan återge innehållet i en sida som inte går att öppna. Använd det som ledtråd och läs sedan originalet.
- Certifikatfel: stäng aldrig av kontrollen. Använd en annan källa.

CAPTCHA, ALTCHA, robots-spärr eller premiumlås: kringgå inte. Be användaren öppna posten och
skicka en skärmdump på **hela** posten (inklusive Samma hushåll och källraden). Det är ofta snabbast.

## tornedalians.com (EMUS) – emigranter från Tornedalen
`https://www.tornedalians.com/alla/Emigrants2.pdf` (572 sidor, fungerar med curl + `pdftotext -layout`). Namn, födelseår, utvandringsår,
församling, destination och yrke. Sök alla stavningar av gårdsnamnet. Inte fullständig: saknad träff bevisar inget.

## jenson.se – ansedlar för övre Tornedalen och Turtola
Jens Lindströms utredning, en sida per person med dop, död, dödsorsak och anor. Hitta rätt via ortsregistret: `4-<n>.htm` (en sida per
bokstav). Fungerar med curl. Få källor är utskrivna, så `att verifiera`. Jämför födelsedagar med andra utredningar: samma dag på två håll
kan avslöja gemensamma anor.

## stenbanken.com – "Jannes släktsidor" (Tåsjö, Vilhelmina, Åsele, Dorotea, Stensele, Anundsjö, Junsele)
TNG-databas med byar och datum, ofta till 1600-talet. Fungerar med curl. Hela antavlan på en sida:
`https://stenbanken.com/tng/ahnentafel.php?personID=<id>&tree=lindh&generations=12`. Hitta id via webbsökning på namn + by.
Privat sida utan utskrivna källor, så `att verifiera`. Jämför dagarna med gravregistret först för att veta att det är rätt person.
Samma program (TNG) används av många släktsidor; `ahnentafel.php` och `pedigreetext.php` finns oftast.

## tietonki.fi – släkttabeller för Tornedalen (finska)
`https://www.tietonki.fi/www/taulut/vaara/index.htm`: över 3 600 tabeller på en sida (10 MB), svenska och finska sidan av älven, 1600–1900-tal.
Fungerar med curl. Ta bort taggarna, dela på "| Taulu N" och sök på födelsedag i formen `d.m.åååå`; det är säkrare än namn.
Ordlista: s. = född, k. = död, o.s. = född som, e. = tidigare/även, Puoliso = make/maka, Vihitty = vigd, Vanhemmat = föräldrar, Lapset = barn.
Makens eller makans föräldrar står i samma tabell. Inga källor är utskrivna, så `att verifiera`.

## Koordinater till kartan
- Svenska byar och gårdar: `tora_search_tora` i Riksarkivets MCP. Kontrollera socken och län i svaret.
- OpenStreetMaps ortsökning: `https://nominatim.openstreetmap.org/search?q=<ort>, <kommun>&format=json&limit=3`.
  Högst en fråga per sekund, neutral User-Agent, bara ortnamn (aldrig personuppgifter). Kontrollera län och land i svaret:
  bynamn finns ofta på flera håll. För socknar, sök "<socken> kyrka". Fungerar även för finska byar.

## Utvandrare till Amerika (hela Sverige)
- **Emihamn**: polisens utvandrarlistor från Göteborg, Malmö, Stockholm m.fl. hamnar 1869–1951. Ligger hos Ancestry (konto; fråga
  biblioteket om de har Ancestry). Ger hemort, ålder, resmål och datum. **Emibas** bygger på församlingarnas utflyttningslängder.
- **Ellis Island**: `https://www.statueofliberty.org`, "Passenger Search", ankomster till New York 1820–1957. Gratis, kräver konto.
  Samma listor finns hos FamilySearch. Pröva flera stavningar (Eriksson, Ericson, Erickson; Erik, Eric).
- **Återvändare** syns snabbast i folkräkningarna: barn med födelseort i Amerika och inflyttningsår därifrån (tydligast 1930).
- Rootsweb-sidan `~gwgustaf/emig_ut` (utflyttningslängder där Jönköpings, Kalmar och Östergötlands län möts) svarar 403 på
  automatisk hämtning. Användaren kan öppna den i sin webbläsare.

## Länsmuseernas fotosamlingar
**Börja med K-samsök**, museernas gemensamma sökning, som är öppen och tål automatiska frågor:
`https://kulturarvsdata.se/ksamsok/api?method=search&version=1.1&hitsPerPage=50&query=text="NAMN" AND text="ORT" AND thumbnailExists=j`
med `Accept: application/json`. Svaret har hela bildtexten, fotograf, licens och länkar, även när museets egen sajt spärrar hämtning.
Sätt ett ord per `text=`; flera ord i samma citattecken söks som lösa ord. Sök på gårdsnamn, smeknamn och uppgiftslämnare (barn lämnade ofta in
föräldrarnas foton). Jämför flera bildtexter om samma familj: årtalen kan skilja sig. Bilderna går att ladda ner från `ems.dimu.org`
(Digitalt Museum) och `samlingar.norrbottensmuseum.se`. Licensen `inc` betyder upphovsrätt: länka, ladda inte ner. Wikimedia stoppar ofta delade adresser (429).

Bildtexter kan bygga på uppgifter från släkten själv och innehålla yrke, hus, barn och Amerikaresor. Sök på gårdsnamn + ort eller på
personnamn. Jämtland: Jamtli, `https://jlm.kulturhotell.se` (bryter anslutningen vid automatisk hämtning; användaren öppnar själv).
Västerbotten: `samlingar.vbm.se`. Övriga: `digitaltmuseum.se`. En bildtext är sekundär källa: `att verifiera`.
