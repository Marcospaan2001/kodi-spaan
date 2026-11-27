"""Eén lokaal familieportret per Kodi-sessie, zonder netwerk of diavoorstelling."""
import json
from pathlib import Path


def prepare():
    import xbmcaddon, xbmcgui, xbmcvfs
    window = xbmcgui.Window(10000)
    key = 'Krispijn.SessionPortrait'
    if window.getProperty(key):
        return window.getProperty(key)
    addon = xbmcaddon.Addon('plugin.video.krispijn')
    profile = Path(xbmcvfs.translatePath(addon.getAddonInfo('profile')))
    file = profile / 'welcome.json'
    try:
        index = (int(json.loads(file.read_text())['index']) + 1) % 7
    except (OSError, ValueError, KeyError, TypeError):
        index = 0
    portrait = str(Path(addon.getAddonInfo('path')) / 'extras/portraits' / f'portret-{index+1}.jpg')
    window.setProperty(key, portrait)
    try:
        profile.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({'index': index}), encoding='utf-8')
    except OSError:
        pass
    return portrait
