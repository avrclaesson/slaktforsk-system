# Forska med webbläsaren (Playwright MCP)

Repot har Microsofts Playwright MCP konfigurerad i `.mcp.json` (servern heter `playwright`), och
startas via `system/scripts/playwright-mcp.sh`:
- **Lokalt** öppnas en synlig Chrome med en beständig profil. Användaren loggar in på Riksarkivet,
  ArkivDigital, Geneanet m.fl. en gång, och inloggningen finns kvar till nästa session.
- **I molnet** körs en headless Chromium utan sparade inloggningar, och nätverket släpper bara
  igenom tillåtna värdar.

## Alternativ: Claude in Chrome
Har användaren tillägget Claude in Chrome anslutet (verktygen heter `mcp__claude-in-chrome__*`) går det att använda i stället,
när användaren ber om det eller när en sajt kräver en inloggning som bara finns i användarens egen Chrome.
- Det är användarens riktiga webbläsare med alla inloggningar. Arbeta i en ny flik, bara på arkivsajterna, och öppna aldrig
  bank, vård, myndighetskonton eller e-post.
- Reglerna om inloggning och CAPTCHA nedan gäller även här. Agenten `forskare` har inte verktygen; huvudsessionen söker själv.

## Arbetsloop
1. `browser_navigate` till sökingången (URL-mönster i sajter.md).
2. `browser_snapshot` för att läsa sidan som text (tillgänglighetsträd). Det är billigare och
   säkrare än skärmdumpar för att hitta fält och länkar.
3. Fyll i sökformulär med `browser_fill_form` / `browser_type`, klicka med `browser_click` på
   referensen (`ref`) från ögonblicksbilden.
4. Läs resultatlistan i ögonblicksbilden. Öppna bara de träffar där namn, år och ort stämmer.
5. För **handskrivna kyrkboksbilder**: `browser_take_screenshot` av bildvisaren (zooma först).
   Läs bilden och skriv av den relevanta raden ordagrant i loggen. Ange osäkra läsningar med [?].
6. Spara bevis: kopiera skärmdumpen från `.playwright-mcp/` till
   `grenar/<gren>/bilagor/<person-id>-<källa>.png` om posten är ett belägg.

## Inloggning, CAPTCHA och spärrar
- Möts du av en inloggningssida: stanna och be användaren logga in i det öppna fönstret, och
  fortsätt sedan. Skriv aldrig in lösenord själv och spara inga inloggningsuppgifter i repot.
- CAPTCHA/ALTCHA löser användaren. Försök aldrig kringgå den.
- Premiumlåsta fält: notera att de finns och var. Föreslå att användaren läser dem.

## Parallellt arbete
Alla subagenter delar samma webbläsare. Låt därför bara **en** agent i taget använda
webbläsarverktygen. Parallella agenter kan använda Riksarkivets MCP (se sajter.md) och WebSearch/WebFetch för öppna sidor
(Geneanet-träd, Anbytarforum, artiklar).

## Effektivitet
- Ta inte skärmdump av varje sida. Ögonblicksbild först, skärmdump bara för handstil och bevis.
- Stäng flikar du inte behöver (`browser_tabs`).
- Om samma sökning misslyckas två gånger: byt ingång (annan källa, annan namnform, moderna
  församlingsnamnet) eller lägg frågan som `provat` och gå vidare.
