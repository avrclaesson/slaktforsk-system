# Foton

Foton kopplas till personer via filnamnet: personens id (`anna.jpg`) eller namnet som slug
(`anna-maria-andersson.jpg`). Flera bilder: `anna-2.jpg`. Format: jpg, png, webp.
Museibilder och bilder med fotograf och licens registreras i `data/bilder.yaml`.

Den publika versionen tar bara med foton som hör till en synlig person via filnamnet eller är registrerade i
`data/bilder.yaml`. Foton av levande och foton som inte hör till någon (t.ex. `brollop.jpg`) utelämnas. Ange `personer` för
alla som syns på en registrerad bild: är någon av dem levande utelämnas bilden. Skriptet ser inte vem som är på bilden, så
en levande person på ett foto av en avliden måste du upptäcka själv.
