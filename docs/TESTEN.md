# Testen van Krispijn Video

## Op de Shield

- [ ] Werk repository 1.0.23, video 1.3.4 en skin Kodi 21 1.1.3 bij; herstart Kodi.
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

## Verwijderen TV & Nieuws 1.2.8

- [ ] TV & Nieuws ontbreekt in de hoofdnavigatie en onder Instellen.
- [ ] Sport blijft bereikbaar en bestaande sportuitzendingen openen zoals voorheen.
- [ ] Films, series, zoeken en Real-Debrid koppelen blijven bereikbaar.


## Herstel 1.3.1

45 automatische controles zijn geslaagd. Nieuwe controles dekken afgeschermde
API-sleutelinvoer, accountcontrole vóór opslag, behoud van oude gegevens bij een
ongeldige sleutel, annuleren, de teruggezette navigatie en familieportretten,
asynchroon trailerstarten, foutmeldingen, timeout en laat starten na sluiten.
Dit bewijst geen afspeelbeeld of geslaagde accountkoppeling op de Shield.

- [ ] Werk Krispijn Video bij naar 1.3.1 en de Kodi 21-skin naar 1.1.3.
- [ ] Herstart Kodi en controleer het vorige zijmenu en alle zeven portretten.
- [ ] Open Sport en controleer de vorige drie tegels.
- [ ] Test de Real-Debrid-codeaanvraag en noteer de zichtbare fout bij weigering.
- [ ] Koppel via de persoonlijke API-sleutel en controleer de accountbevestiging.
- [ ] Annuleer koppelen en controleer of een eerdere koppeling behouden blijft.
- [ ] Start een trailer, controleer beeld en geluid en sluit met Terug.
- [ ] Sluit tijdens het laden en controleer of de trailer daarna gestopt blijft.
- [ ] Bij een YouTube-fout blijft uitleg zichtbaar en kun je terug naar de hub.

Zonder beeld op de Shield is een kodi.log van één trailerpoging nodig om de
YouTube-resolver, InputStream en Android-weergave afzonderlijk te onderzoeken.
De koppelcodeaanvraag is ook vanuit deze omgeving geweigerd. De oorzaak daarvan
is met alleen deze HTTP 403 niet vastgesteld.


## Gebruiksgemak en snelheid 1.3.2

58 automatische controles slagen. De aanvullende controles dekken geannuleerde
catalogusaanvragen, een nieuw overzicht terwijl een eerdere aanvraag nog loopt,
ongeldige cachegegevens, een verkeerde klok, onvoldoende schrijfruimte voor de
cataloguscache, alternatieve sportkanalen, annuleren bij een gelijktijdig antwoord,
gedeelde sportcache, handmatig vernieuwen en verlopen bewaarde bronvermeldingen.

Een live broncontrole vond 44 voetbalvermeldingen, 3 voor Formule 1 en 1 voor darts.
Het eerste ophalen duurde hier 4,41 seconden. De drie sporten vervolgens opnieuw
opvragen vanuit de gedeelde cache duurde samen minder dan een milliseconde.
Dit meet de bronfunctie in deze omgeving. Het meet geen Kodi-schermopbouw of
Shield-snelheid en bevestigt geen afspeelbeeld van deze vermeldingen.

De verdere inrichting van een Kodi-runtimeomgeving is op verzoek beëindigd.
Er wordt geen geslaagde runtime- of Shield-test geclaimd voor deze update.

- [ ] Ga terug uit een serie en controleer of de posterselectie behouden is.
- [ ] Wissel snel van categorie terwijl een eerdere categorie nog ophaalt.
- [ ] Wissel tussen de drie sporten en ga weg uit Sport en weer terug.
- [ ] Vernieuw het sportoverzicht handmatig.
- [ ] Annuleer het starten van een sportstream en controleer dat niets later begint.
- [ ] Controleer tijdens een echt evenement of een alternatief kanaal afspeelt.
- [ ] Controleer Real-Debrid en trailers op de Shield volgens de vorige checklist.


De extra trailercontroles bewijzen dat een ontbrekende trailer de huidige film
niet stopt, dat annuleren na een gelijktijdig antwoord geen trailer start,
dat alleen een videovlag de laadcontrole niet voortijdig beëindigt en dat een
afspeelfout zijn eigen foutmelding behoudt. De URL-parameters zijn gecontroleerd
tegen de officiële YouTube 7.4.4-broncode. Die controle bevestigt de aanroep,
niet de bereikbaarheid of daadwerkelijke decodering van een YouTube-video.

## Zoektijd bij films en series vanaf 1.3.4

Zoek twee keer naar streams voor dezelfde titel. Vergelijk in kodi.log de regels met `Krispijn zoektijd`. Die tonen de tijd voor voorbereiden, bronnen zoeken en beschikbaarheid controleren als de betreffende stap wordt uitgevoerd. Noteer ook wanneer de keuzelijst op de Shield verschijnt.

## Controles voor 1.3.5

De regressiecontroles omvatten vernieuwen na HTTP 401, behoud van oude tokens bij
een geweigerd nieuw token, verlopen persoonlijke sleutels, releasefilters in de
cache, 1080p boven 720p, terugval bij een offline variant en behoud van externe audio.

Het geïsoleerde Linux-lab draait Kodi 21.2. Een lokale H.264/AAC-testvideo speelt
in het kleine trailervenster; openen en sluiten laten Kodi draaien. Er is een
fout gevonden en hersteld bij sluiten voordat onInit de speler kon maken.
De officiële YouTube-add-on 7.4.4 en InputStream Adaptive 21.5.9 zijn geïnstalleerd.
De online YouTube-proef bereikte een instelscherm en bevestigt nog geen trailerbeeld.
Er is geen bewezen reproductie van de Shield-crash en geen persoonlijke
Real-Debrid-accountkoppeling getest. De tests gebruiken geen privéaccounts.

Op de Shield: werk Krispijn Video bij, herstart Kodi, controleer Real-Debrid,
open en sluit een trailer, bekijk Trending en start een sportstream via de nieuwe
kwaliteitsmelding. Bij een resterende crash is kodi.log van die poging nodig.

Brede controle: de opstartservice doet nog uitsluitend lokale initialisatie;
blur en de TMDbHelper-service blijven in de snelle configuratie uit. De bestaande
Engelse audio- en Nederlandse ondertitelvoorkeuren, handmatig vernieuwen,
annuleren van bronzoeken en beperkte cataloguscache blijven behouden.
Dit is een controle van onze build en relevante integraties, geen volledige
controle van alle Kodi-kerncode of instellingen op het fysieke apparaat.

De uiteindelijke build, 71 automatische controles en de afhankelijkheidscontrole
zijn geslaagd. Beide skinpakketten zijn ongewijzigd ten opzichte van de vorige release.

## Labcontrole 1.3.6

71 regressiecontroles slagen. Verouderde tests voor de verwijderde trailerwerker
zijn vervangen door controles van de nieuwe venstereigenaar en de uitgestelde start.
Nieuwe controles dekken een nog niet beschikbaar native lijstitem, een onvolledige
sportcache en behoud van resultaten als één bronparser faalt.

In Kodi 21.2 met een lokale H.264/AAC-testvideo zijn afspelen, sluiten en terugkeer
naar de oorspronkelijke lijst getest: twee items en geselecteerde index 1 bleven
behouden. Een andere actieve Kodi-pagina tijdens afspelen wordt door het
trailervenster hersteld. Het sportoverzicht leverde vanuit Kodi 54 voetbalitems op.
Deze gecontroleerde proef bootst een vensterwissel na, maar bewijst geen volledige
YouTube-resolutie op de Shield. De precieze oorzaak van de sportfout op de Shield
is zonder diens log niet vastgesteld; de gevonden kwetsbare paden zijn hersteld.


## Video 1.3.7: trailers verwijderd

De trailerknop, het trailervenster en de YouTube-instellingen zijn op verzoek verwijderd. Hele beschrijving staat nu direct naast de afspeelknop. De hub start geen YouTube-trailers meer. Een bestaande losse YouTube-installatie blijft behouden. Eerdere trailerinstructies hierboven gelden niet meer.

Validatie: 63 tests geslaagd; verouderde trailertests verwijderd. Navigatie en sportdetails blijven getest. Beide skin-zips zijn bytegelijk gebleven. De nieuwe video-zip bevat geen eigen trailervenster of trailerconfiguratiemodule.
