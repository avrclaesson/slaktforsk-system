# Tredjepartsbibliotek

Incheckade så att sajten fungerar utan CDN och inte ändras oväntat.

| Fil | Paket | Version | Licens |
|---|---|---|---|
| `d3.min.js` | d3 | 7.9.2 | ISC |
| `family-chart.min.js`, `family-chart.css` | family-chart | 0.9.0 | MIT |

Uppdatera: `npm pack family-chart@<ver> d3@<ver>`, packa upp och kopiera filerna från `package/dist/`.

Kartunderlaget `webb/karta-geo.json` är framtaget ur Natural Earth (fri användning) via npm-paketen
`world-atlas` 2.0.2 (ISC) och `sane-topojson` 4.0.0 (MIT), förenklat med `scripts/kartunderlag.js`.
