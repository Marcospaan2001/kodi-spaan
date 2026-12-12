"""Real-Debrid met zichtbare voortgang en veilige annulering. GPL-3.0."""
import json
import threading
import time
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError

# Gelijk aan de vastgezette RealDebridAPI voor afspelen en tokenvernieuwing.
BASE = 'https://app.real-debrid.com/'
CLIENT = 'X245A4XAIBGVM'


class AccountError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class Cancelled(Exception):
    pass


def request(path, data=None, token='', pending=False):
    headers = {'User-Agent': 'Krispijn/1.2', 'Accept': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if data is not None:
        headers['Content-Type'] = 'application/x-www-form-urlencoded'
    try:
        req = Request(BASE + path, data=urlencode(data).encode() if data is not None else None, headers=headers)
        with urlopen(req, timeout=8) as response:
            result = json.load(response)
    except HTTPError as error:
        try:
            body = json.loads(error.read(8192))
        except (OSError, ValueError):
            body = {}
        if not isinstance(body, dict):
            body = {}
        # Een fout in parameters is geen normale wachttijd op goedkeuring.
        if pending and error.code in (400, 403) and (body.get('error') in ('authorization_pending', 'bad_token') or body.get('error_code') == 9):
            return None
        if error.code == 429:
            message = 'Real-Debrid ontvangt te veel aanvragen. Wacht even en probeer opnieuw.'
        elif body.get('error') == 'wrong_parameter':
            message = 'Real-Debrid weigert de koppelcode voor deze toepassing (HTTP %s). Kies Persoonlijke API-sleutel gebruiken bij Instellen > Real-Debrid.' % error.code
        elif error.code == 401:
            message = 'Real-Debrid accepteert deze aanmelding niet meer (HTTP 401). Controleer je koppeling of vervang de persoonlijke API-sleutel. De oude gegevens worden niet gewist.'
        elif error.code == 403:
            message = 'Real-Debrid weigert deze aanvraag (HTTP %s). Controleer je verbinding en probeer opnieuw. Je bestaande koppeling blijft bewaard.' % error.code
        else:
            message = 'Real-Debrid is tijdelijk niet beschikbaar (HTTP %s). Probeer later opnieuw.' % error.code
        raise AccountError(message, status=error.code) from None
    except (OSError, ValueError):
        raise AccountError('Real-Debrid is nu niet bereikbaar of gaf een ongeldig antwoord. Controleer internet en de datum en tijd van het apparaat. Je bestaande koppeling blijft bewaard.') from None
    if pending and isinstance(result, dict) and result.get('error') in ('authorization_pending', 'bad_token'):
        return None
    if not isinstance(result, dict) or result.get('error'):
        raise AccountError('Real-Debrid gaf geen geldig antwoord. Probeer opnieuw.')
    return result


def offline_status(addon=None):
    if addon is None:
        import xbmcaddon
        addon = xbmcaddon.Addon('plugin.video.krispijn')
    if not addon.getSetting('rd.token'):
        return 'Real-Debrid koppelen'
    try:
        recent = 0 <= time.time() - float(addon.getSetting('krispijn.rd.checked')) < 3600
    except ValueError:
        recent = False
    if recent:
        return 'Real-Debrid: ' + addon.getSetting('krispijn.rd.state')
    return 'Real-Debrid opgeslagen; controle via Instellen'


def verify(addon, token=None, persist=True):
    token = token or addon.getSetting('rd.token')
    if not token:
        raise AccountError('Er is nog geen Real-Debrid-koppeling.')
    user = request('rest/1.0/user', token=token)
    if not isinstance(user.get('username'), str) or not user['username']:
        raise AccountError('Real-Debrid gaf geen geldig account terug.')
    state = 'actief abonnement' if user.get('type') == 'premium' and int(user.get('premium', 0)) > 0 else 'gekoppeld, geen actief abonnement'
    if persist:
        addon.setSetting('krispijn.rd.state', state)
        addon.setSetting('krispijn.rd.checked', str(time.time()))
    return user, state



def check_connection(addon):
    """Netwerkwerk zonder writes: vernieuw verlopen OAuth-toegang en verifieer eerst."""
    values = {}
    try:
        user,state = verify(addon, persist=False)
    except AccountError as error:
        if error.status != 401:raise
        refresh = addon.getSetting('rd.refresh')
        client = addon.getSetting('rd.client_id')
        secret = addon.getSetting('rd.secret')
        if not (refresh and client and secret):
            raise AccountError('Deze aanmelding is ongeldig of ingetrokken (HTTP 401) en kan niet automatisch worden vernieuwd. Open real-debrid.com/apitoken en voer de huidige sleutel opnieuw in via Persoonlijke API-sleutel gebruiken.',status=401) from None
        data = request('oauth/v2/token', {'client_id':client,'client_secret':secret,'code':refresh,'grant_type':'http://oauth.net/grant_type/device/1.0'})
        if not isinstance(data.get('access_token'),str) or not data['access_token']:
            raise AccountError('Real-Debrid kon de aanmelding niet vernieuwen. Koppel opnieuw.')
        user,state = verify(addon,data['access_token'],persist=False)
        values['rd.token'] = data['access_token']
        if isinstance(data.get('refresh_token'),str) and data['refresh_token']:values['rd.refresh'] = data['refresh_token']
    values.update({'krispijn.rd.state':state,'krispijn.rd.checked':str(time.time())})
    return user,state,values


def _await(function, progress, monitor):
    """Alleen netwerkwerk in de werker; annuleren schrijft nooit later instellingen."""
    if progress.iscanceled() or monitor.abortRequested():
        raise Cancelled()
    ready, result = threading.Event(), {}
    def run():
        try:
            result['value'] = function()
        except Exception as error:
            result['error'] = error
        finally:
            ready.set()
    threading.Thread(target=run, daemon=True).start()
    while not ready.is_set():
        if progress.iscanceled() or monitor.waitForAbort(0.1):
            raise Cancelled()
    if progress.iscanceled() or monitor.abortRequested():
        raise Cancelled()
    if 'error' in result:
        raise result['error']
    return result['value']


def _invalidate():
    try:
        from modules import kodi_utils
        kodi_utils.clear_property('pov_settings')
    except (ImportError, AttributeError, RuntimeError):
        pass


def _store(addon, values):
    previous = {key: addon.getSetting(key) for key in values}
    try:
        for key, value in values.items():
            addon.setSetting(key, str(value))
    except Exception:
        for key, value in previous.items():
            try:
                addon.setSetting(key, value)
            except Exception:
                pass
        raise AccountError('De koppeling kon niet worden opgeslagen. Controleer of Kodi zijn instellingen kan bewaren.') from None
    _invalidate()


def connect(addon):
    import xbmc, xbmcgui
    progress, monitor = xbmcgui.DialogProgress(), xbmc.Monitor()
    # Dit venster verschijnt ook tijdens de eerste aanvraag of een netwerkstoring.
    progress.create('Real-Debrid koppelen', 'Koppelcode ophalen… Je kunt annuleren.')
    try:
        response = _await(lambda: request('oauth/v2/device/code?' + urlencode({'client_id': CLIENT, 'new_credentials': 'yes'})), progress, monitor)
        if not all(isinstance(response.get(k), str) and response[k] for k in ('device_code', 'user_code')):
            raise AccountError('De koppelcode kon niet worden gemaakt.')
        duration = min(int(response.get('expires_in', 0)), 900)
        if duration <= 0:
            raise AccountError('Real-Debrid gaf een verlopen koppelcode. Probeer opnieuw.')
        deadline = time.monotonic() + duration
        interval = max(3, min(int(response.get('interval', 5)), 60))
        next_poll = time.monotonic() + interval
        credentials = None
        while time.monotonic() < deadline:
            if progress.iscanceled() or monitor.abortRequested():
                raise Cancelled()
            left = max(0, int(deadline - time.monotonic()))
            progress.update(int(100 * (duration - left) / duration),
                            'Ga naar https://real-debrid.com/device[CR]Code: [B]' + response['user_code'] + '[/B][CR]Nog %d:%02d om te koppelen.' % divmod(left, 60))
            if time.monotonic() >= next_poll:
                credentials = _await(lambda: request('oauth/v2/device/credentials?' + urlencode({'client_id': CLIENT, 'code': response['device_code']}), pending=True), progress, monitor)
                if credentials and credentials.get('client_id') and credentials.get('client_secret'):
                    break
                next_poll = time.monotonic() + interval
            if monitor.waitForAbort(0.2):
                raise Cancelled()
        if not credentials or not credentials.get('client_id') or not credentials.get('client_secret'):
            raise AccountError('De koppelcode is verlopen. Probeer opnieuw.')
        progress.update(95, 'Koppeling ontvangen. Account controleren…')
        data = _await(lambda: request('oauth/v2/token', {'client_id': credentials['client_id'], 'client_secret': credentials['client_secret'], 'code': response['device_code'], 'grant_type': 'http://oauth.net/grant_type/device/1.0'}), progress, monitor)
        if not all(isinstance(data.get(k), str) and data[k] for k in ('access_token', 'refresh_token')):
            raise AccountError('Real-Debrid gaf geen volledige koppeling terug. Probeer opnieuw.')
        user, state = _await(lambda: verify(addon, data['access_token'], persist=False), progress, monitor)
        values = {'rd.' + k: v for k, v in {'client_id': credentials['client_id'], 'secret': credentials['client_secret'], 'token': data['access_token'], 'refresh': data['refresh_token'], 'account_id': user['username'], 'enabled': 'true', 'torrent.enabled': 'true'}.items()}
        values.update({'krispijn.rd.state': state, 'krispijn.rd.checked': str(time.time())})
        _store(addon, values)
    except Cancelled:
        return False
    finally:
        progress.close()
    xbmcgui.Dialog().notification('Real-Debrid', 'Account gekoppeld', time=5000)
    xbmcgui.Dialog().ok('Real-Debrid gekoppeld', user['username'] + '[CR]' + state)
    return True


def connect_key(addon):
    """Controleer de persoonlijke sleutel vóór het vervangen van een koppeling."""
    import xbmc, xbmcgui
    dialog = xbmcgui.Dialog()
    dialog.ok('Real-Debrid API-sleutel',
              'Open https://real-debrid.com/apitoken terwijl je bent ingelogd. '
              'Voer de persoonlijke sleutel in het volgende venster in. Bewaar deze privé.')
    token = dialog.input('Persoonlijke Real-Debrid API-sleutel',
                         type=xbmcgui.INPUT_ALPHANUM, option=xbmcgui.ALPHANUM_HIDE_INPUT).strip()
    if not token:
        return False
    progress = xbmcgui.DialogProgress()
    progress.create('Real-Debrid controleren', 'Persoonlijke sleutel controleren…')
    try:
        user, state = _await(lambda: verify(addon, token, persist=False), progress, xbmc.Monitor())
        values = {'rd.token': token, 'rd.refresh': '', 'rd.secret': '', 'rd.client_id': '',
                  'rd.account_id': user['username'], 'rd.enabled': 'true', 'rd.torrent.enabled': 'true',
                  'krispijn.rd.state': state, 'krispijn.rd.checked': str(time.time())}
        _store(addon, values)
    finally:
        progress.close()
    dialog.notification('Real-Debrid', 'Account gekoppeld', time=5000)
    dialog.ok('Real-Debrid gekoppeld', user['username'] + '[CR]' + state)
    return True


def manage():
    import xbmc, xbmcaddon, xbmcgui
    dialog = xbmcgui.Dialog()
    try:
        addon = xbmcaddon.Addon('plugin.video.krispijn')
        choice = dialog.select('Real-Debrid', ['Koppeling controleren', 'Koppelen met code', 'Ontkoppelen', 'Persoonlijke API-sleutel gebruiken']) if addon.getSetting('rd.token') else dialog.select('Real-Debrid koppelen', ['Koppelen met code', 'Persoonlijke API-sleutel gebruiken'])
        if not addon.getSetting('rd.token'):
            choice = {0: 1, 1: 3}.get(choice, -1)
        if choice == 0:
            progress = xbmcgui.DialogProgress()
            progress.create('Real-Debrid controleren', 'Account controleren…')
            try:
                user, state, values = _await(lambda: check_connection(addon), progress, xbmc.Monitor())
                _store(addon, values)
            finally:
                progress.close()
            dialog.ok('Real-Debrid gecontroleerd', user['username'] + '[CR]' + state)
        elif choice == 1:
            connect(addon)
        elif choice == 3:
            connect_key(addon)
        elif choice == 2 and dialog.yesno('Real-Debrid', 'Wil je deze koppeling verwijderen?'):
            values = {'rd.' + key: '' for key in ('token', 'refresh', 'secret', 'client_id', 'account_id')}
            values.update({'krispijn.rd.checked': '', 'krispijn.rd.state': ''})
            _store(addon, values)
            dialog.ok('Real-Debrid', 'De koppeling is verwijderd.')
    except Cancelled:
        pass
    except Exception as error:
        # Geen URLs, codes, tokens of antwoorden van de server in het logboek.
        xbmc.log('Krispijn Real-Debrid: ' + type(error).__name__, xbmc.LOGERROR)
        dialog.ok('Real-Debrid', str(error) if isinstance(error, AccountError) else 'Koppelen is niet voltooid. Herstart Kodi en probeer opnieuw. Fouttype: ' + type(error).__name__)
