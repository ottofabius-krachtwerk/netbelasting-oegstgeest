# Openstaande punten rekenmodel netbelasting Oegstgeest

Dit is de enige plek voor openstaande punten. De app toont ze niet. Werk een punt hier bij zodra het is opgelost: haal het weg en zet de bron of keuze in `data/*/parameters.csv` of in de uitleg van de stap.

Per tab, in de nummering van de app.

## 1 Woningen basis
- Aandeel woningen met warmtepomp of EV in de NEDU-steekproef voor E1A_AZI_A (2021 tot 2023) nagaan. Bij een groot aandeel is het profiel voor puur huishoudelijk verbruik lager.

## 2 Elektrisch koken
- Geen.

## 3 Warmteoplossing
- Warmtevraag nieuwbouwwoning (4.000 kWh per jaar) is een beste inschatting; onderbouwen met netbewuste nieuwbouw (BENG-niveau).
- Gas niet-woningen: de 32 TJ publiek en 51 TJ commercieel (opdrachtgever) zijn niet geverifieerd; per sector verdeeld naar m² BVO, dus procesgas (industrie Buitengebied) valt mogelijk verkeerd uit. Gebouwen zonder oppervlak in het bebouwingsbestand zijn in de versie van 11-12-2026 geschat.
- Aandeel ruimteverwarming niet-woningen (90 %) is een aanname; mogelijk lager voor industrie.
- Netverlies en pompvermogen per niet-woning gelijk aan die per woning (aanname).
- Gas per woning Oranje Nassau vergelijken met de BAT-cijfers.

## 4 Laden personenauto's
- Aandeel publiek laden (40 %) is een aanname.
- Aantal EV's in 2025: ElaadNL en Klimaatmonitor verschillen. We gebruiken de ElaadNL Outlook scenariotool (2.833 EV's in de gemeente), die completer is dan de Klimaatmonitor (1.201).
- Slim thuisladen (vlak van 01:00 tot 06:00) is een aanname.
- Laadenergie per auto (8 kWh per dag, ElaadNL Outlook 2035) geldt nu voor alle zichtjaren; eventueel per jaar onderbouwen.
- 95 %-grens met aanpak A (opslag per profiel × aandeel) ligt bij een mix van profielen iets te hoog; aanpak B (onafhankelijk optellen) is een mogelijke verfijning.

## 5 Laden logistiek
- Laadprofielen per voertuigtype uit een bron halen (nu schetsprofielen).
- Aantallen e-bestelbussen: ElaadNL naast de laadvisie leggen; locatie van de trucks (De Boeg) nagaan.

## 6 MKB en grootverbruik
- Verdeling over de buurten is nu gelijk; verfijnen met BAG-gebruiksoppervlak per gebruiksfunctie (bijvoorbeeld de BVO-sleutel van de niet-woningen) of grote verbruikers op hun eigen adres.
- Verloop over de dag is vlak, alleen werkdagen (aanname).

## 7 Zonne-opwek
- Huidige opwek niet-woningen = Zonnedakje voor alle overige panden: alle daken min de woningen (nu nog mock). Controle toevoegen: opwek woningen + overige panden = totaal Zonnedakje voor de buurt.

## 8 Thuisbatterij
- Verwachte adoptiegraad per zichtjaar onderbouwen.

## 9 Stapeling
- Spreiding (95 %-grens) nu alleen voor laden personenauto's.

## Algemeen
- Aannames in `data/*/parameters.csv` met status "mock" of "aanname" langslopen en waar mogelijk een bron geven.
