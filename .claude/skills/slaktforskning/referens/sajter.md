# Sajter och ingångar

"Inloggning" = användaren loggar in själv i webbläsaren som Playwright MCP styr (se webblasare.md).

**I Claude Code i molnet** måste miljön släppa igenom sajterna nedan (tillåtna värdar).
Testat 2026-12-13: Riksarkivets startsida går att nå headless, men sökning, NAD och bildvisning
visar en ALTCHA-robotkontroll ("Jag är inte en robot"), och IIIF-bildservern svarar 403. Geneanet visar Cloudflares robotkontroll
("Just a moment…") och går inte att använda i molnet – kör Geneanet-sökningar lokalt, där
användaren klarar kontrollen i det synliga fönstret. Försök aldrig kringgå kontrollen.

| Sajt | Vad | Inloggning | Tips |
|---|---|---|---|
| sok.riksarkivet.se | Kyrkböcker (bildvisning), Sveriges Befolkning, dödbok, BiS | Delvis (gratis konto) | Sök församling → serie → volym; navigera till år via INNEHÅLL-trädet; zooma för handstil |
| app.arkivdigital.se | Färgfotade kyrkböcker, Sveriges Befolkning 1860–1960 (namnsök) | Ja (betal) | Bäst för namnsök i SvB; "Länktips" ger volym |
| www.svenskagravar.se | Gravregister med gravsatta | Nej, men JS-sida | Kräver riktig webbläsare (Playwright), inte WebFetch |
| www.gravar.se | Gravregister (andra kommuner) | Nej | Komplement till SvenskaGravar |
| sv.geneanet.org | Register och andras träd | Delvis (premium låser fält) | Register: `https://sv.geneanet.org/fonds/individus/?go=1&nom=EFTERNAMN&prenom=FÖRNAMN&place__0__=ORT&size=50` |
| gw.geneanet.org | Öppna GeneWeb-träd | Nej | `https://gw.geneanet.org/ANVÄNDARE?n=efternamn&p=förnamn&type=fiche` – föräldrar och syskon i klartext. Alltid `att verifiera` |
| www.familysearch.org | Index och bildfilmer | Ja (gratis) | Sök "Sweden, Births and Baptisms"; ger ofta bara index |
| www.myheritage.se | SvB-index, träd | Ja (betal) | SvB-index (t.ex. 1940) |
| forum.rotter.se | Anbytarforum | Nej för läsning | Bästa stället att efterlysa en person eller ett gårdsnamn |
| ortnamnsregistret.isof.se | Ortnamn | Nej | Kontrollera gårds- och bynamn per socken |
| digitaltmuseum.se, samlingar.vbm.se | Foton | Nej | Namngivna personfoton; kontrollera licens innan de läggs i `bilder/` |
| hiski.genealogia.fi | Finska kyrkboksutdrag (HisKi) | Nej | Ylitornio/Alatornio för Tornedalen före 1809 |
| digi.narc.fi / astia.narc.fi | Finska Riksarkivets digitaliserade kyrkböcker | Delvis | Komplement till HisKi |

## Släktböcker och sekundärkällor för uppdraget
Står i `data/projekt.yaml` under `sarskilda_kallor`. De är `att verifiera` tills de är belagda.

## När en sajt inte går att nå
CAPTCHA, ALTCHA, robots-spärr eller premiumlås: kringgå inte. Be användaren öppna posten och
skicka en skärmdump på **hela** posten (inklusive Samma hushåll och källraden). Det är ofta snabbast.
