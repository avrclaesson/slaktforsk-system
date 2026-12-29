---
name: forska
description: Kör en forskningsrunda på släktforskningens öppna frågor – välj fråga, skicka den till rätt grenmapp (grenar/<gren>/), sök i källor (webbläsaragent via Playwright MCP, webbsök), granska fynden, för in dem i data/ med källa och konfidens, uppdatera grenens läge och logg, och bygg. Använd när användaren skriver /forska, "forska vidare", "ta nästa fråga", "leta efter NAMN" eller vill att agenten själv driver forskningen framåt.
argument-hint: "[fråga-id | person-id | gren | fritext]  (tomt = högst prioriterade öppna frågan)"
---

# /forska – en forskningsrunda

Roten är dispatcher; varje gren i `grenar/` är en egen specialist (se rotens `CLAUDE.md`).
Läs skillen `slaktforskning` (datamodell och regler) och dess `referens/` vid behov.

## 1. Välj fråga och gren
- Argument är ett fråge-id i `data/fragor.yaml`: ta den.
- Argument är ett grennamn (farfar/farmor/morfar/mormor): kör `python3 system/scripts/gren.py <gren>`, läs
  grenens `LAGE.md` och ta den översta frågan i utskriften.
- Argument är ett person-id eller ett namn: ta personens öppna frågor, eller skapa en ny fråga.
- Inget argument: kör `python3 system/scripts/gren.py` och ta öppna frågor med lägst `prioritet`.
  Hoppa över `fraga_slakten: true` om inte användaren bett om det, och frågor vars nästa steg
  kräver en spärrad sajt i den här miljön.
- Grenen fås ur personernas `_gren` (eller listan i rotens `CLAUDE.md`).
- Läs frågans `bakgrund`, `nasta_steg`, `provat` **och grenens `logg.md`**. Upprepa aldrig ett
  prövat spår utan ny vinkel.

## 2. Planera (kort, i chatten)
2–5 rader: vilken person, vilka källor i vilken ordning, vad som räknas som svar. Kontrollera
nätverket och spärrarna. Pröva först Riksarkivets MCP (`mcp__riksarkivet__*`, ingen inloggning eller
robotkontroll) om den täcker länet eller källtypen – se `sajter.md`. Riksarkivets webbplats (ALTCHA), Geneanet och Anbytarforum (Cloudflare) kräver att
användaren klickar i kontrollen i en lokal session. Säg det direkt om det blockerar.

## 3. Sök – en forskare per gren
- En fråga: gör sökningen själv med grenens `CLAUDE.md` som kontext.
- Frågor i flera grenar: starta en `forskare`-agent per gren och ge den **grenmappen**
  (`grenar/<gren>/`), utskriften från `gren.py <gren>` (agenten kan inte köra skript), fråge-id och vilka källor den ska börja med.
  Agenten läser själv grenens `CLAUDE.md`, `LAGE.md` och `logg.md`.
- **Bara en agent åt gången får använda webbläsaren**; de andra arbetar med Riksarkivets MCP och WebSearch/WebFetch
  (se referens/webblasare.md).

## 4. Granska
Låt `granskare`-agenten pröva fynden (eller pröva själv med samma checklista om fyndet är litet).
Ett underkänt fynd förs in som `att verifiera` eller i `provat`, aldrig som `bekräftad`.

## 5. För in
För in **hela posten**: bostad, yrke, ekonomi (inkomst/förmögenhet), utbildning och hushållet – se
"Samla hela posten" i skillen `slaktforskning`. Följ sedan "Arbetsgång för ett fynd" i skillen `slaktforskning`: personfiler, `kallor.yaml`, `fragor.yaml`
(steg, `provat`, status). Kör sedan:

```bash
python3 system/scripts/kontrollera.py && python3 system/scripts/bygg.py
```

## 6. Lär grenen
För varje gren som berördes:
- `grenar/<gren>/logg.md`: ny post överst med datum – sökt, var, resultat, döda spår.
- `grenar/<gren>/LAGE.md`: skriv om så den kort visar nuläget (vad som är belagt, vad som kräver användaren).
  Öppna frågor och nästa steg skrivs bara i `data/fragor.yaml`.
- `grenar/<gren>/CLAUDE.md` → "Lärdomar": bara *varaktiga* insikter om källor och metod
  (agentens LÄRDOMAR-avsnitt), en daterad rad per insikt. Rätta fakta i grenens CLAUDE.md om de
  visat sig fel.

**Rensa det som blivit inaktuellt.** Kör `kontrollera.py` igen och åtgärda alla rader som börjar med `INAKTUELLT`; annars
stoppas committen. Skriptet ser datum, id och filer, men inte om en mening har blivit fel. Läs därför igenom grenens `LAGE.md` och
`CLAUDE.md` och `bakgrund` och `nasta_steg` i frågorna du rört, och jämför med personfilerna. Leta särskilt efter:
- "okänt", "inte belagt" eller "att verifiera" om något som nu är `bekräftad`, eller tvärtom,
- nästa steg som redan är gjorda, här eller i en annan gren,
- fallgropar och hypoteser som fyndet har avgjort.

Rader som börjar med `GRANSKA` är öppna frågor vars personer har ändrats. Läs varje sådan fråga mot personfilerna: är den
besvarad, delvis besvarad eller oförändrad? Rätta frågan, och markera den först därefter:
`python3 system/scripts/granska.py --klar <id>`. Använd inte `--klar alla` utan att ha läst alla.

Rör ett gemensamt pass en gren ska även den grenens `LAGE.md` skrivas om. Loggarna är historik och rättas inte i efterhand.

## 7. Avsluta
- Committa med ett svenskt meddelande som säger vad som hittades ("Farmors gren: Annas far
  identifierad som ...", "Morfars gren: Pers födelse bekräftad i Vimmerby C:6").
- Visa sajten och ge länken utan att bli ombedd, se steg 7 i "Arbetsgång för ett fynd" i skillen `slaktforskning`.
- Rapportera: vad som hittades och med vilken konfidens, vad som inte gav något, och vad som
  kräver användaren (CAPTCHA, inloggning, skärmdump, fråga släkten).
