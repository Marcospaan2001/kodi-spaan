"""Krispijn Sport: eigen sportmenu, bronzoekers en speler zonder andere sport-add-on."""
import json
import threading
from pathlib import Path
from urllib.parse import urlencode, urlsplit


def wait_job(title, function, heading='Krispijn Sport', error_types=(), cancellable=False):
    import xbmc, xbmcgui
    progress = xbmcgui.DialogProgress()
    progress.create(heading, title)
    finished = threading.Event()
    cancelled = threading.Event()
    result = {}
    def run():
        try:
            result['value'] = function(cancelled.is_set) if cancellable else function()
        except Exception as error:
            result['error'] = error
        finally:
            finished.set()
    threading.Thread(target=run, daemon=True).start()
    monitor = xbmc.Monitor()
    try:
        while not finished.wait(0.1):
            if progress.iscanceled() or monitor.abortRequested():
                return None
        if progress.iscanceled() or monitor.abortRequested():
            return None
        if 'error' in result:
            from modules.krispijn_sport_sources import SportError
            error = result['error']
            message = str(error) if isinstance(error, (SportError,) + error_types) else 'Ophalen mislukt. Probeer het later opnieuw.'
            progress.close()
            xbmcgui.Dialog().ok(heading, message)
            return None
        return result.get('value')
    finally:
        cancelled.set()
        progress.close()


def play(name, stream):
    import xbmc, xbmcgui
    quality = stream.get('quality') or 'Kwaliteit onbekend: de bron vermeldt geen resolutie.'
    if not xbmcgui.Dialog().yesno('Streamkwaliteit', name + '[CR]' + quality, nolabel='Annuleren', yeslabel='Afspelen'):
        return False
    address = stream['url']
    if stream.get('headers'):
        address += '|' + urlencode(stream['headers'])
    item = xbmcgui.ListItem(label=name, path=address)
    item.getVideoInfoTag().setTitle(name)
    item.setProperty('IsPlayable', 'true')
    if '.m3u8' in stream['url']:
        item.setMimeType('application/vnd.apple.mpegurl')
        item.setContentLookup(False)
    xbmc.Player().play(address, item)
    if stream.get('quality'):
        xbmcgui.Dialog().notification('Krispijn Sport', stream['quality'], time=5000)


def open_sports(close_hub=None, custom_only=False):
    import xbmcaddon, xbmcgui, xbmcvfs
    from modules.krispijn_sport_sources import SPORTS, events, find_stream
    dialog = xbmcgui.Dialog()
    addon = xbmcaddon.Addon('plugin.video.krispijn')
    profile = Path(xbmcvfs.translatePath(addon.getAddonInfo('profile')))
    file = profile / 'sports-streams.json'
    try:
        data = json.loads(file.read_text(encoding='utf-8'))
    except (ValueError, OSError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    while True:
        choice = dialog.select('Krispijn Sport', list(SPORTS))
        if choice < 0:
            return
        sport = SPORTS[choice]
        while True:
            streams = data.get(sport, [])
            if not isinstance(streams, list):
                streams = []
            streams = [r for r in streams if isinstance(r, dict) and isinstance(r.get('name'), str) and isinstance(r.get('url'), str)]
            options = (['Eigen livestream toevoegen', 'Eigen livestream verwijderen'] if custom_only else ['Uitzendingen bekijken', 'Uitzendingen vernieuwen', 'Eigen livestream toevoegen', 'Eigen livestream verwijderen'])
            selected = dialog.select(sport, options + [r['name'] for r in streams])
            if selected < 0:
                break
            if custom_only:
                selected += 2
            if selected in (0, 1):
                result = wait_job('Uitzendingen ophalen…', lambda cancel: events(sport, profile, refresh=selected == 1, cancelled=cancel), cancellable=True)
                if result is None:
                    continue
                rows, errors = result
                if errors:
                    dialog.notification('Sportbron niet bereikbaar', ', '.join(errors))
                if not rows:
                    dialog.ok(sport, 'Geen uitzendingen gevonden. Er hoeft op dit moment geen evenement te zijn. Probeer later opnieuw of voeg een eigen livestream toe.')
                    continue
                while True:
                    index = dialog.select(sport + ' | Uitzendingen', [r['title'] + ' | ' + r['detail'] + ' | ' + r['provider'] for r in rows])
                    if index < 0:
                        break
                    row = rows[index]
                    stream = wait_job('Beschikbare stream controleren…', lambda cancel: find_stream(row, cancel), cancellable=True)
                    if stream is not None:
                        play(row['title'], stream)
                        return
            elif selected == 2:
                name = dialog.input('Naam van de livestream').strip()
                if not name:
                    continue
                url = dialog.input('Stream-URL (https:// of http://)').strip()
                try:
                    parsed = urlsplit(url)
                    valid = parsed.scheme in ('http', 'https') and parsed.hostname and '\n' not in url and '\r' not in url
                except ValueError:
                    valid = False
                if not valid:
                    dialog.ok('Stream toevoegen', 'Vul een geldig http- of https-streamadres in.')
                    continue
                streams.append({'name': name, 'url': url})
                save(file, data, sport, streams)
                dialog.notification('Sport', 'Livestream toegevoegd')
            elif selected == 3:
                index = dialog.select('Welke livestream verwijderen?', [r['name'] for r in streams])
                if index >= 0:
                    streams.pop(index)
                    save(file, data, sport, streams)
            else:
                stream = streams[selected - 4]
                play(stream['name'], stream)
                return

def save(file,data,sport,streams):
    data[sport]=streams;file.parent.mkdir(parents=True,exist_ok=True)
    temporary=file.with_suffix('.tmp')
    temporary.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    temporary.replace(file)
