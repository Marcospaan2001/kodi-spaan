# Testen van Krispijn Video 1.1.0

## Op de Shield

- [ ] Werk repository 1.0.7, video 1.1.0 en skin Kodi 21 1.1.0 bij; herstart Kodi.
- [ ] Open Krispijn Video: de eigen interface verschijnt direct.
- [ ] Wissel snel tussen Trending, Actie en Sciencefiction. Een laat antwoord mag nooit de nieuwere keuze vervangen.
- [ ] Open dezelfde categorie opnieuw. Eerder geladen titels komen uit de cache.
- [ ] Zoek een bekende film en een serie, ook met spaties, accenten en een ampersand.
- [ ] Open de volgende pagina en keer terug; selectie en titel horen bij de juiste pagina.
- [ ] Controleer lege resultaten, offline netwerk, opnieuw proberen en teruggaan met de afstandsbediening.
- [ ] Real-Debrid koppelen geeft een expliciete uitslag; annuleren bewaart een bestaande koppeling.
- [ ] Een opgeslagen koppeling zonder recente controle wordt niet als geverifieerd gepresenteerd.
- [ ] Klik een film: de meegeleverde bronzoeker is actief. Een ontbrekende koppeling, geen bronnen en weggefilterde bronnen geven verschillende uitleg.
- [ ] Speel een beschikbare bron, stop halverwege en hervat via Verder kijken.
- [ ] Open een serie, seizoen en aflevering; controleer hervatten van de juiste aflevering.
- [ ] Familieportretten verschijnen bij welkom en er draait geen gezicht over de laadindicator.
- [ ] Geen POV-naam of logo in gewone menu's, meldingen of laadvensters.
- [ ] Ondertitels kunnen via de optionele OpenSubtitles.com-add-on worden gedownload.

## Prestaties meten

Gebruik hetzelfde netwerk en wis de caches niet. Meet drie keer en noteer de middelste tijd:

| Handeling | Vorige versie | 1.1.0 |
|---|---|---|
| Kodi koud starten tot bedienbaar | | |
| Krispijn Video openen tot bedienbaar menu | | |
| Eerste keer Trending laden | | |
| Tweede keer Trending openen | | |
| Van film terug naar overzicht | | |

De geteste Linux-omgeving bewijst geen snelheid op een Shield. Netwerk, afbeeldingscache en bronnen hebben invloed.
Er zijn geen per-titelverzoeken nodig om een cataloguslijst te tekenen. Het zoeken naar afspeelbronnen gebeurt pas bij kiezen van een titel.

## Bouwcontroles

Voer `python tools/build.py`, `python -m unittest discover -s tests` en `python tools/check_deps.py` uit.
Controleer na publicatie de versies in addons.xml, de MD5 en de zipdownloads.
Behoud de Kodi 22-zip zolang die variant niet wordt gewijzigd.

## Sport 1.2.4

Bouw en 18 automatische controles geslaagd. De live broncontrole vond 7
voetbalvermeldingen bij FawaNews en 10 bij StreamsCenter. Bij een FawaNews-bron
zijn het HLS-manifest en het eerste MPEG-TS-fragment opgehaald (HTTP 200).
Een gevonden StreamsCenter-streamadres was niet bereikbaar. Er zijn tijdens
deze controle geen Formule 1- of dartsuitzendingen gevonden.
Dit bevestigt bronextractie en mediabereikbaarheid, geen langdurige weergave
met beeld en geluid op de Shield.

- [ ] Open Sport zonder The Loop geïnstalleerd en bekijk de drie sporten.
- [ ] Selecteer een beschikbare uitzending; controleer beeld, geluid en stoppen.
- [ ] Annuleer ophalen: er mag later niet alsnog een stream starten.
- [ ] Verbreek netwerk: meldingen blijven leesbaar en de hub blijft bereikbaar.
- [ ] Eigen streamadressen uit vorige versies blijven beschikbaar.
- [ ] Test Formule 1 en darts tijdens een daadwerkelijk evenement.

## Sporthub en broncontrole 1.2.5

Bij Duitsland tegen Nederland gaven beide gevonden FawaNews-adressen tijdens de
controle HTTP 404. De gebruiker meldde daarna dat afspelen wel werkte, vermoedelijk
na de start van de stream. De patch verandert daarom de beschikbaarheidscontrole,
niet de codecs of de resolutie van die bron.

24 automatische controles dekken onder andere een offline eerste CDN, een werkend
alternatief, lege playlists, HTML-fouten, relatieve videovarianten na redirects,
kwaliteitlabels en het openen van Sport zonder netwerkverzoeken.
De sporttegels en het laden van voetbalkaarten zijn bekeken in het Kodi 21.2-lab.
De daadwerkelijke beeldkwaliteit en langdurige weergave moeten op de Shield worden
beoordeeld. Een niet actieve of laagwaardige bron wordt niet door deze patch verbeterd.

- [ ] Kies Sport, vervolgens F1, Voetbal en Darts met de afstandsbediening.
- [ ] Bekijk bronvermelding en tijden, open een uitzending en ga terug naar de hub.
- [ ] Controleer dat een niet actieve uitzending een duidelijke melding geeft.
- [ ] Controleer dat een beschikbaar alternatief automatisch wordt gebruikt.
- [ ] Bij een masterplaylist met resoluties verschijnt de aangeboden maximale kwaliteit.

## Real-Debrid 1.2.6

Automatische tests controleren een leeg profiel, het venster vóór de eerste
netwerkaanvraag, codeweergave, succesvolle accountbevestiging, annuleren tijdens
een aanvraag, behoud van bestaande tokens bij fouten, terugdraaien van een
mislukte opslag, veilige foutmeldingen en aanklikbare status in beide hubvarianten.
De tests gebruiken gesimuleerde API-antwoorden, geen persoonlijk account.

De externe codeaanvraag gaf vanuit de cloudomgeving HTTP 403 met wrong_parameter
op zowel api.real-debrid.com als app.real-debrid.com. Het nieuwe adres is vastgesteld
uit de meegeleverde upstream-aanmeld- en afspeelcode. De 403 kan hiermee in deze
omgeving niet als opgelost worden beschouwd. Een echte koppeling en het renderen
van het venster op het nieuwe Kodi 21-apparaat moeten nog worden bevestigd.

- [ ] Open op Kodi 21 Real-Debrid via de statusknop bovenin en via Instellen.
- [ ] Controleer de actie in de gewone add-oninstellingen.
- [ ] Een venster verschijnt meteen; daarna verschijnt een code of een foutmelding.
- [ ] Annuleer een aanvraag; een bestaande koppeling blijft behouden.
- [ ] Bevestig de code op real-debrid.com/device en wacht op Kodi's accountbevestiging.
- [ ] Speel daarna een beschikbare filmbron af.

## TV & Nieuws 1.2.7

De NPO guide-channels-API is op 27 november 2026 bereikt en bevatte de zes NPO-
kanalen plus dertien regionale omroepen. De officiële Kodi 21-catalogus biedt
Retrospect 5.7.40. De gebruikte kanaal-, zoek- en maproutes zijn nagegaan in de
Retrospect-broncode. Dit bevestigt de catalogus en integratieroutes, niet het
volledig afspelen van alle kanalen op een Shield.

Automatische tests controleren de lokale starttegels, exacte zenderselectie
(NPO 1 versus NPO 1 Extra), NOS Journaal-zoekroute, ontbrekende resultaten,
providerfouten, uitsluiten van externe routes, het gratis filter en de speler.

- [ ] Open TV & Nieuws zonder Real-Debrid: de zendertegels zijn beschikbaar.
- [ ] Voltooi een eventuele Retrospect-installatie en kies NPO 1 opnieuw.
- [ ] Speel NPO 1, 2 en 3 en een regionale omroep af, inclusief geluid en stoppen.
- [ ] Open NOS Journaal, kies een uitzending en keer terug naar de zendertegels.
- [ ] Open NOS Nieuws en een beschikbaar videobericht.
- [ ] Annuleer het ophalen: er mag later geen uitzending starten.
- [ ] Controleer gedrag bij geografische blokkades of een ontbrekende omroep.
