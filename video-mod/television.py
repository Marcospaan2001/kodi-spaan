"""Gratis Nederlandse tv via de onderhouden Kodi-add-on Retrospect."""
import json
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit

ADDON = 'plugin.video.retrospect'
BASE = 'plugin://' + ADDON + '/?'
NPO = 'channel.nos.nos2010-uzgjson'
NOS = 'channel.nos.nosnl-nosnl'
# Bevestigd via npo.nl/start/api/domain/guide-channels, 27 november 2026.
REGIONAL = ('RTV Noord', 'Omrop Fryslân', 'TV Drenthe', 'NHTV', 'Omroep Flevoland',
            'RTV Oost', 'RTV Utrecht', 'TV Gelderland', 'TV West', 'Omroep Zeeland',
            'TV Rijnmond', 'Omroep Brabant', 'L1 TV')
EXTRA = ('NPO1 Extra', 'NPO2 Extra', 'NPO Politiek en Nieuws')


class TelevisionError(Exception):
    pass


def route(channel=NPO, action='listfolder', **params):
    return BASE + urlencode(dict(action=action, channel=channel, **params))


def clean(value):
    return re.sub(r'\[/?(?:B|I|COLOR[^\]]*)\]', '', value or '', flags=re.I).strip()


def normalize(value):
    return re.sub(r'[^a-z0-9]', '', clean(value).lower())


def allowed(url):
    if not isinstance(url, str):return False
    try:parsed = urlsplit(url)
    except ValueError:return False
    return parsed.scheme == 'plugin' and parsed.netloc == ADDON


def directory(url, rpc=None):
    if not allowed(url):
        raise TelevisionError('Deze tv-route wordt niet ondersteund.')
    if rpc is None:
        import xbmc
        rpc = xbmc.executeJSONRPC
    try:
        response = json.loads(rpc(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory',
                      'params': {'directory': url, 'media': 'video', 'properties': ['title', 'plot', 'art']}})))
    except (ValueError, TypeError, RuntimeError):
        raise TelevisionError('De omroep gaf geen bruikbaar antwoord. Probeer opnieuw.') from None
    if not isinstance(response, dict):
        raise TelevisionError('De omroep gaf geen bruikbaar antwoord.')
    if response.get('error') or not isinstance(response.get('result', {}).get('files'), list):
        raise TelevisionError('De omroep kon niet worden geladen. Probeer opnieuw of controleer Retrospect bij Instellen.')
    return [r for r in response['result']['files'] if isinstance(r, dict) and allowed(r.get('file', ''))]


def live_url(name, rpc=None):
    roots = directory(route(), rpc)
    live = next((r for r in roots if normalize(r.get('label')) == 'livetv' and r.get('filetype') == 'directory'), None)
    if not live:
        raise TelevisionError('NPO Live TV is nu niet beschikbaar via Retrospect. Controleer of de add-on bijgewerkt is.')
    channels = directory(live['file'], rpc)
    found = next((r for r in channels if normalize(r.get('label')) == normalize(name) and r.get('filetype') != 'directory'), None)
    if not found:
        raise TelevisionError(name + ' is nu niet beschikbaar in de gratis zenderlijst.')
    return found['file']


def journal_url(rpc=None):
    results = directory(route(action='search', needle='NOS Journaal'), rpc)
    show = next((r for r in results if normalize(r.get('label')) == 'nosjournaal' and r.get('filetype') == 'directory'), None)
    if not show:
        raise TelevisionError('Het NOS Journaal is nu niet gevonden. Probeer later opnieuw.')
    return show['file']


def ensure_ready():
    import xbmc, xbmcaddon, xbmcgui
    if not xbmc.getCondVisibility('System.HasAddon(' + ADDON + ')'):
        xbmc.executebuiltin('InstallAddon(' + ADDON + ')')
        xbmcgui.Dialog().ok('Gratis TV & Nieuws', 'Voltooi de installatie van Retrospect uit de officiële Kodi-repository. Kies daarna de zender opnieuw. Er is geen betaald abonnement nodig.')
        return False
    # Gratis is een expliciete productkeuze. Verberg ook in de provider betaalde items.
    provider = xbmcaddon.Addon(ADDON)
    provider.setSetting('hide_premium', 'true')
    return True


def catalog(addon_path, view='home', url='', rpc=None):
    art = str(Path(addon_path) / 'resources/media/tv')
    def item(title, action, value='', image='tv', overview=''):
        return dict(title=title, krispijn_type='tv_channel', krispijn_group='Gratis TV & Nieuws',
                    tv_action=action, tv_value=value, poster_path=art + '/' + image + '.png', overview=overview)
    if url:
        rows = []
        for source in directory(url, rpc):
            title = clean(source.get('label') or source.get('title'))
            if not title or re.search(r'\b(premium|npo plus)\b', title, re.I):
                continue
            row = item(title, 'browse' if source.get('filetype') == 'directory' else 'play', source['file'], 'news', source.get('plot') or 'Gratis uitzending via de omroep.')
            row['poster_path'] = source.get('art', {}).get('poster') or source.get('art', {}).get('thumb') or row['poster_path']
            rows.append(row)
        return {'results': rows, 'status': f'{len(rows)} uitzendingen en mappen' if rows else 'Geen gratis uitzendingen beschikbaar.'}
    if view in ('regional', 'extra'):
        names = REGIONAL if view == 'regional' else EXTRA
        rows = [item(name, 'live', name, 'regional' if view == 'regional' else 'tv', 'Bekijk de gratis live-uitzending van ' + name + '.') for name in names]
    else:
        rows = [item('NPO ' + str(n), 'live', 'NPO' + str(n), 'npo' + str(n), 'Kijk live naar NPO ' + str(n) + '. Gratis via NPO Start; geen Real-Debrid nodig.') for n in (1, 2, 3)]
        rows += [item('NOS Journaal', 'journal', image='journal', overview='Kies een beschikbare uitzending van het NOS Journaal.'),
                 item('NOS Nieuws', 'browse', route(NOS), 'news', 'Nieuwsvideo’s en beschikbare live-uitzendingen van NOS.nl.'),
                 item('Regionale omroepen', 'regional', image='regional', overview='Dertien regionale Nederlandse omroepen uit de NPO-zenderlijst.'),
                 item('Meer NPO', 'extra', image='tv', overview='NPO 1 Extra, NPO 2 Extra en NPO Politiek en Nieuws.')]
    return {'results': rows, 'status': 'Gratis Nederlandse televisie en nieuws'}


def play(url):
    import xbmc
    if not allowed(url):
        raise TelevisionError('Ongeldig afspeeladres.')
    # Gebruik Kodi's plugin-resolver voor InputStream/DRM en actuele bronadressen.
    xbmc.Player().play(url)
