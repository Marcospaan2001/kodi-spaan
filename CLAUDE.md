# Projectcontext

Eigen Kodi-setup van Marco: een eigen repository-addon (`repository.spaan`) op GitHub
Pages en een skin-mod op basis van Arctic Fuse 2 voor Kodi 21 en Arctic Fuse 3 voor Kodi 22 met TMDbHelper. Doel: Netflix-niveau
uiterlijk, met één bron-URL te installeren op elk apparaat.

## Over de gebruiker

- Microsoft 365/Intune-consultant. Kent PowerShell, Git en scripting.
- Kent geen Python en geen Kodi-internals: leg Kodi-specifieke keuzes kort uit en
  houd Python-scripts eenvoudig, met alleen de standaardbibliotheek waar dat kan.
- Voertaal is Nederlands. Gebruik in documenten geen gedachtestreepjes.

## Vastgelegde keuzes (fase 0)

- Doelapparaat: Nvidia Shield / Android TV, Kodi uit de Play Store.
- Kodi 21 (Omega) gebruikt Arctic Fuse 2 2.12.12, commit
  `e138a25fe11f24254c6456711d37ac9d1053f541`, met `xbmc.gui` 5.17.0.
  Upstream is gearchiveerd. Gebruik deze variant voor de Shield met Kodi 21.2.
- Kodi 22 (Piers) gebruikt Arctic Fuse 3, met `xbmc.gui` 5.18.0.
- Fuse 2 vereist `script.skinvariables` >= 2.1.28, `script.texturemaker` >= 0.2.9
  en `plugin.video.themoviedb.helper` >= 6.12.1, plus `resource.images.weathericons.white`,
  `resource.images.studios.coloured` en `resource.font.robotocjksc`.
- Afhankelijkheden van Fuse 3: `script.skinvariables` >= 2.2.18,
  `script.texturemaker` >= 0.2.9, `plugin.video.themoviedb.helper` >= 6.21.5,
  plus `resource.images.arctic.splash`, `resource.images.arctic.weather`,
  `resource.images.weathericons.white`, `resource.images.studios.coloured` en
  `resource.font.robotocjksc`. De uitgebrachte 3.4.22 eist `script.skinvariables`
  >= 2.2.15. Controleer deze lijst opnieuw bij elke upstream-merge.
- Afhankelijkheden hosten we niet zelf: `repository.spaan` verwijst door naar de
  repository van jurialmunkey.
- De bijgeleverde `repository.thecrew` was alleen een sjabloon voor de opbouw. Er
  worden geen bronnen van derden uit overgenomen.
- Licentie van de skin is CC BY-NC-SA 4.0: naamsvermelding behouden, niet-commercieel,
  mod onder dezelfde licentie.

## Keuzes voor de skin (fase 2)

- Naam "Familie Krispijn", id `skin.arctic.fuse.3.krispijn`, eigen versienummering
  vanaf 1.0.0 in `skin-mod/fuse3.json`. Kodi 21 gebruikt de naam
  "Familie Krispijn (Kodi 21)", id `skin.arctic.fuse.2.krispijn` en eigen versie
  1.0.0 in `skin-mod/fuse2.json`. Het thema staat in `skin-mod/mod.json`.
- Thema Bioscooprood: accent `ffe53935`, achtergrond `0b0e15`.
- Het gezin gebruikt Kodi alleen voor video-add-ons. Geen bibliotheek, muziek,
  live-tv of weer. Standaard-homescherm: één rij met video-add-ons.
- Geen "Wie kijkt er?"-scherm. Wel: af en toe (1 op 5) een gezichtje over de
  laad-spinner, plus gezichtje en laadtekst op het opstartscherm.
- Gezichtjes zijn tijdelijke tekeningen. Echte gezinsfoto's komen nooit in de repo:
  ze staan lokaal in `fotos/` (gitignored) en op het apparaat, gekozen via
  `Skin.SetPath(Krispijn.FacesPath)`.
- De eerste-start-wizard van upstream is uitgeschakeld; thema en homescherm worden
  direct gezet in `skinvariables-startup.json`. Bij Fuse 2 zet hetzelfde bestand
  `Wizard.FirstRun` en komt de video-addonrij uit het zijmenu.
- Ratings via MDBList, Trakt wordt nog aangemaakt.
- Er wordt geen eigen versie of aanpassing van The Crew of andere scraper-add-ons
  gebouwd of gehost, en er worden geen TMDbHelper-players voor zulke add-ons gemaakt.

## Opbouw van de mod

- `upstream/skin.arctic.fuse.2/` en `upstream/skin.arctic.fuse.3/` zijn onaangeroerde git subtrees. Nooit bewerken.
- Fuse 3 staat vast op de uitgebrachte commit `254f7fadd6` (3.4.22). De kop van
  branch `piers` eiste op 14-11-2026 `script.skinvariables` 2.2.18 terwijl alleen
  2.2.16 was uitgebracht. Draai daarom na elke upstream-update
  `python tools/check_deps.py`.
- `tools/make_skin.py` bouwt de mod naar `build/` (gitignored): kopie van upstream,
  id vervangen, `skin-mod/overlay/` eroverheen, daarna gerichte tekstvervangingen
  die elk hun aantal treffers controleren.
- Wijzigingen aan bestaande skin-bestanden horen als stap in `patch_skin()`, niet als
  volledig bestand in de overlay.
- Er is op de ontwikkel-pc geen Kodi geïnstalleerd. Skin-wijzigingen zijn dus
  alleen op geldige XML gecontroleerd en moeten op de Shield getest worden.

## Werkafspraken

- Elke publieke wijziging vraagt een versieverhoging (skin: `skin-mod/fuse2.json` of `skin-mod/fuse3.json`,
  repository: `repository.spaan/addon.xml`), daarna `python tools/build.py`, daarna
  commit en push.
- `docs/` is build-uitvoer. Niet met de hand bewerken, behalve `docs/SETUP.md` en `docs/TESTEN.md`.
- De mapnaam van een addon moet gelijk zijn aan zijn addon-id.
- `.gitattributes` zet regeleinde-conversie uit. Laat dat zo: de md5 van
  `addons.xml` moet exact overeenkomen met wat GitHub Pages serveert.
- De skin-zips zijn circa 63 MiB (Fuse 2) en 57 MiB (Fuse 3). Elke versie blijft in de git-historie staan. Bundel
  wijzigingen dus in een release in plaats van elke kleine aanpassing te pushen.
- Vraag eerst om akkoord voor iets dat publiek zichtbaar wordt of niet terug te
  draaien is.

## Fases

0. Inventarisatie (klaar)
1. Repository en hosting (klaar, live op GitHub Pages)
2. Skin-mod Familie Krispijn 1.0.0 voor Kodi 21 en 22. Beide builds zijn gemaakt.
   Op de Shield is alleen de installatie van Spaan Repository bevestigd.
   Fuse 3 is onzichtbaar op Kodi 21.2. De installatie en werking van Fuse 2
   moeten nog op de Shield worden getest.
3. `docs/SETUP.md` (klaar)
4. `docs/TESTEN.md`: testchecklist, bekende beperkingen, Kodi-updates (klaar)

Openstaand: eigen gezinsfoto's (levert Marco zelf, lokaal), een knop voor
`Krispijn.DisableFaces` in de skin-instellingen, en de checklist in TESTEN.md is nog
niet volledig doorlopen.

## Kodi 21: optimalisatie 1.0.1

De update schakelt dynamische blur eenmalig uit en kiest de Simple-achtergrondstijl.
De achtergrondafbeelding, widgets en sleutels blijven behouden.
Daarna gekozen achtergrondinstellingen worden niet opnieuw overschreven.

Onder Skin-instellingen > Menus staan schakelaars voor de ratings-service en
gezichtjes. Herstart Kodi na het wijzigen van de service. De keuze blijft bewaard.
Ratings blijven standaard aan. Kodi 22 en de familieafbeeldingen zijn ongewijzigd.

Kleurtextuurgeneratie blijft intact vanwege themawisselingen en profielen.
De prestatiewinst moet nog op de Shield worden gemeten.

## Extra installatiepakketten, repository 1.0.2

Op verzoek worden het originele The Crew-repositorypakket 0.3.8 en
OpenSubtitles.com 1.0.90 uit de officiele Kodi 21-repository aangeboden.
Dit vervangt de eerdere afspraak om geen The Crew-pakket aan te bieden.
Externe code wordt niet aangepast. De bouw controleert SHA256, zip-integriteit,
addon-id en versie. De pakketten staan onder docs/downloads.

Installeer via Add-ons > Installeren vanuit zip-bestand > spaan.
Kies The Crew Repository of OpenSubtitles.com, eventueel via downloads.
Installeer The Crew daarna vanuit zijn eigen repository.
OpenSubtitles.com installeert rechtstreeks en ontvangt updates via Kodi.

Vul je eigen OpenSubtitles.com-account in bij de add-oninstellingen.
Kies bij Instellingen > Speler > Taal Nederlands als ondertiteltaal en
OpenSubtitles.com als standaard ondertitelservice voor films en series.

Beide skins blijven ongewijzigd. Dit verhelpt geen Kodi-opstartcrash.
Accountgegevens en familieportretten blijven buiten de openbare repository.

## Actuele gebruikerskeuzes, release 1.0.6

Marco heeft toestemming gegeven om de zeven aangeleverde gestileerde portretten
uit portretten.zip openbaar mee te leveren. Deze staan in skin-mod/portraits.
Echte aanvullende fotos blijven lokaal. Dit vervangt de oude afspraak voor deze
zeven bestanden. Kodi 21 toont ze bij opstarten, het add-onstartmenu en laden.

Krispijn Video is nu een eigen GPL-3.0-fork van de vastgezette POV-bron.
Geen verplichte Trakt-, IMDb- of MDBList-registratie. Gebruik de meegeleverde
TMDb-scores en lokale kijkvoortgang. De gebruiker koppelt Real-Debrid zelf.
Nu in de bioscoop en Trending laden uitsluitend wanneer ze worden geopend.
Bronnen en licenties blijven behouden, ook waar de normale interface eigen
branding toont. De echte Kodi-interface moet op de Shield worden getest.

## Actuele release 1.1.0

De oude hub met drie gelijktijdige widgetproviders is vervangen door een zelfstandige
WindowXML-interface. RunScript gebruikt het addon-id en een eigen script-extension,
zodat de plugin-aanroep voor afspelen beschikbaar blijft. De interface opent direct
vanuit Krispijn Video. Eén werkthread verwerkt de laatst gekozen categorie.
Cataloguspagina's worden vijftien minuten lokaal gecachet; bij verbindingsproblemen
mag een cache van maximaal zeven dagen worden getoond, met zichtbare melding.
Geen per-titelmetadata of accountcontrole tijdens bladeren.

Belangrijke reparatie: provider.external betekent de meegeleverde bronzoekers.
Deze moeten aan staan. Een eenmalige migratie herstelt de fout van eerdere releases.
Real-Debrid heeft afzonderlijke acties voor controleren, koppelen en ontkoppelen.
Een bevestiging volgt pas nadat de account-API een geldig account teruggeeft.
Zichtbare POV-branding is vervangen; licenties en credits zijn behouden.
De portretten bewegen niet meer over de spinner. De Kodi 22-skin blijft ongewijzigd.

Er is een geïsoleerde Linux Kodi 21.2 gebruikt om de nieuwe interface werkelijk te
openen, posters en scores te bekijken en de melding bij ontbrekende koppeling te
controleren. Op verzoek van Marco zijn verdere tests gestopt. Real-Debrid-afspelen,
annuleren, hervatten en Shield-prestaties zijn voor deze release niet live bevestigd.


## Herstel vorige weergave, video 1.3.1 en Kodi 21-skin 1.1.3

De indeling van vóór 1.3.0 is terug. Links staan Filmavond, Trending, Bioscoop,
Series, Sport, Genres en filters, Verder kijken, Afspelen stoppen en Instellen.
De vaste achtergrond en de zeven familieportretten zijn teruggezet. Ook Sport
gebruikt weer de vorige drie tegels. Zoeken blijft rechtsboven.

Real-Debrid biedt koppelen met code en koppelen met een persoonlijke API-sleutel.
Bij een geweigerde codeaanvraag verschijnt een melding met de alternatieve methode.
Kies Instellen > Real-Debrid > Persoonlijke API-sleutel gebruiken. Open zelf
https://real-debrid.com/apitoken terwijl je bent ingelogd en voer de sleutel in Kodi
in. De invoer is afgeschermd. Het account wordt gecontroleerd voordat de sleutel
lokaal wordt opgeslagen. Een fout of annulering behoudt de eerdere koppeling.
Een geslaagde koppeling toont een melding en een accountbevestiging.
De sleutel en accountgegevens horen uitsluitend in het privéprofiel op het apparaat.

De trailer gebruikt nu een gewoon videovenster. YouTube start via de asynchrone
PlayMedia-opdracht nadat het venster is geopend. Laden, afspeelfouten, afloop en een
start die langer dan 45 seconden duurt krijgen zichtbare tekst. Sluiten stopt de
speler. Een laat afspeelsignaal na sluiten stopt eveneens de trailer.
De kleine speler, pauzeknop en sluitknop blijven beschikbaar.

De codeaanvraag gaf tijdens de controle nog HTTP 403 met wrong_parameter.
De alternatieve sleutelmethode is automatisch getest met gesimuleerde antwoorden.
Een echte accountkoppeling en YouTube-beeld op de Shield zijn nog niet bevestigd.


## Gebruiksgemak en snelheid, Krispijn Video 1.3.2

De bestaande indeling en afbeeldingen zijn behouden. De hub onthoudt tijdens
gebruik je posterselectie per overzicht en pagina. Teruggaan vanuit een serie
brengt je daardoor naar dezelfde poster. Sport onthoudt de laatst gekozen sport
zolang de hub open is. Vernieuwen blijft handmatig beschikbaar.

Een verouderde catalogusaanvraag houdt de afhandeling van een nieuw gekozen
overzicht niet meer onnodig vast. Er zijn maximaal twee catalogusaanvragen tegelijk.
De diskcache blijft vijftien minuten geldig. Bij tijdelijk geen verbinding mogen
resultaten van maximaal zeven dagen oud worden getoond met een zichtbare melding.
Herhaalde focusgebeurtenissen laden dezelfde detailposter niet opnieuw.
De tijdelijke verzameling filmmetadata wordt ook tijdens gebruik begrensd.

Sport deelt de twee bronaanvragen tussen Formule 1, Voetbal en Darts. Een geslaagd
overzicht wordt twee minuten bewaard. Bij bronproblemen wordt na twintig seconden
opnieuw geprobeerd. Uitgevallen bronnen mogen hun laatst geslaagde vermeldingen
maximaal vijftien minuten blijven tonen, met de melding dat deze bewaard zijn.
Hun oorspronkelijke ouderdom blijft daarbij behouden.

Bij het starten van een uitzending worden maximaal drie aangeboden kanalen
geprobeerd. Als het eerste kanaal offline is, kan het volgende worden gebruikt.
Ophalen en controleren gebruiken samen een tijdsbudget van vijftien seconden,
met afzonderlijke korte netwerktimeouts. Annuleren voorkomt afspelen, ook wanneer
een antwoord precies tegelijk binnenkomt. Er worden geen sportstreams gecontroleerd
zolang je alleen door de overzichten bladert.

Real-Debrid behoudt beide koppelmethoden uit 1.3.1. De melding bij een geweigerde
codeaanvraag en de persoonlijke API-sleutel blijven beschikbaar. De trailer gebruikt
het aangepaste videovenster met zichtbare voortgang en foutmeldingen.
Een persoonlijke accountkoppeling en de weergave op de Shield zijn nog niet bevestigd.

## Betrouwbaarheid en bronkwaliteit, Krispijn Video 1.3.5

Trending verbergt toekomstige releases en titels zonder geldige releasedatum, ook
wanneer resultaten uit de cache komen. De TMDb-trendingvolgorde blijft behouden.
Een verstreken releasedatum bewijst geen digitale beschikbaarheid of afspeelbare bron.

Instellen > Real-Debrid > Koppeling controleren vernieuwt bij HTTP 401 een verlopen
OAuth-toegangstoken wanneer vernieuwgegevens beschikbaar zijn. Het nieuwe token
wordt eerst bij de account-API gecontroleerd en pas daarna opgeslagen. Annuleren
of een fout laat de bestaande gegevens staan. Een ingetrokken persoonlijke sleutel
kan niet worden vernieuwd. Voer dan via Persoonlijke API-sleutel gebruiken de actuele
sleutel van https://real-debrid.com/apitoken in. Deel deze sleutel niet in een chat.

Sport probeert aangeboden HD-kanalen eerst en controleert de hoogste HLS-videovariant.
Bij een onbereikbare variant volgt een lagere binnen het bestaande tijdsbudget.
Een masterplaylist blijft behouden wanneer losse audio of ondertitels die vereisen.
Vóór afspelen verschijnt de geselecteerde of maximaal aangeboden resolutie. Bij
ontbrekende metadata staat er Kwaliteit onbekend. Je kunt starten of annuleren.
Een slechte opname wordt hierdoor niet scherper en Full HD is niet gegarandeerd.

De kleine trailerspeler en bestaande indeling blijven behouden. De speler bestaat
nu al vóór het openen van het venster. Herhaald of vroeg sluiten is veilig.
Afspeelcallbacks sturen alleen status door en wijzigen geen vensterobjecten direct.
De statuswerker stopt bij sluiten; een late start wordt via Kodi gestopt.

## Trailer-overgang en Sport, video 1.3.6

Het trailervenster wordt nu pas geopend nadat de klikafhandeling van de hub is
teruggekeerd. De hub bewaart de gekozen film en focus. De eigenaar van het
trailervenster regelt starten, status en sluiten, zonder een GUI-slot te delen
met afspeelcallbacks. Als YouTube de focus verplaatst, keert het kleine venster
terug zodra video speelt en er geen dialoog actief is. Sluiten brengt de hub terug.

Sportdetails gebruiken de opgehaalde metadata direct, zonder te wachten op een
geselecteerd native Kodi-lijstitem. Onvolledige cacheregels worden genegeerd.
Een onverwacht gewijzigde bronpagina verhindert de resultaten van een andere
bron niet. Foutlogs bevatten fouttype en bestandslocaties, geen tokens of bron-URLs.

Werk Krispijn Video bij naar 1.3.6 en herstart Kodi. Controleer een trailer en
open daarna Sport > Voetbal > Vernieuwen. De bestaande indeling blijft behouden.


## Video 1.3.7: trailers verwijderd

De trailerknop, het trailervenster en de YouTube-instellingen zijn op verzoek verwijderd. Hele beschrijving staat nu direct naast de afspeelknop. De hub start geen YouTube-trailers meer. Een bestaande losse YouTube-installatie blijft behouden. Eerdere trailerinstructies hierboven gelden niet meer.
