"""Voert een echte Kodi 21.2-test uit in een schoon tijdelijk Linux-profiel."""
import gzip
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path('/work')
OUT = ROOT / 'kodi-live-results'
OUT.mkdir(exist_ok=True)
PROFILE = Path('/usr/share/kodi/portable_data')
ADDONS = PROFILE / 'addons'
ADDONS.mkdir(parents=True, exist_ok=True)
userdata = PROFILE / 'userdata'
userdata.mkdir(exist_ok=True)
(userdata / 'guisettings.xml').write_text('<settings version="2"><setting id="services.webserver">true</setting><setting id="services.webserverport">8088</setting><setting id="services.webserverauthentication">false</setting><setting id="services.esenabled">true</setting><setting id="lookandfeel.skin">skin.estuary</setting></settings>')
(userdata / 'advancedsettings.xml').write_text('<advancedsettings><loglevel hide="false">1</loglevel></advancedsettings>')
shutil.copytree(ROOT / 'build/plugin.video.krispijn', ADDONS / 'plugin.video.krispijn', dirs_exist_ok=True)
mirror = 'https://mirrors.kodi.tv/addons/omega/'
with urllib.request.urlopen(mirror + 'addons.xml.gz', timeout=60) as response:
    catalogue = {a.attrib['id']: a for a in ET.fromstring(gzip.decompress(response.read()))}
installed = set(p.name for p in Path('/usr/share/kodi/addons').iterdir())
installed.add('plugin.video.krispijn')
def install(addon_id):
    if addon_id in installed or addon_id.startswith(('xbmc.', 'kodi.')):
        return
    entry = catalogue[addon_id]
    version = entry.attrib['version']
    with urllib.request.urlopen(mirror + addon_id + '/' + addon_id + '-' + version + '.zip', timeout=60) as response:
        with zipfile.ZipFile(io.BytesIO(response.read())) as archive:
            archive.extractall(ADDONS)
    installed.add(addon_id)
    for dep in entry.findall('requires/import'):
        if dep.get('optional') != 'true':
            install(dep.attrib['addon'])
for name in ('script.module.requests', 'plugin.video.youtube'):
    install(name)
probe = ADDONS / 'script.krispijn.lab'
probe.mkdir(exist_ok=True)
(probe / 'addon.xml').write_text('<addon id="script.krispijn.lab" name="Krispijn runtime probe" version="1.0.0" provider-name="Spaan"><requires><import addon="xbmc.python" version="3.0.0"/><import addon="script.module.requests" version="0.0.0"/></requires><extension point="xbmc.python.script" library="probe.py"/><extension point="xbmc.addon.metadata"><summary lang="en">Temporary runtime probe</summary><description lang="en">Temporary runtime probe</description><platform>all</platform><license>GPL-3.0</license></extension></addon>')
(probe / 'probe.py').write_text(r'''
import sys, json, time, threading, traceback
from pathlib import Path
import xbmc, xbmcgui, xbmcaddon
out = Path('/work/kodi-live-results')
result = {'version': xbmc.getInfoLabel('System.BuildVersion'), 'checks': {}}
sys.path.insert(0, str(Path(xbmcaddon.Addon('plugin.video.krispijn').getAddonInfo('path')) / 'resources/lib'))
def wait(check, timeout=30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            value = check()
            if value: return value
        except (RuntimeError, AttributeError): pass
        xbmc.sleep(250)
    return False
def shot(name):
    xbmc.executebuiltin('TakeScreenshot(' + str(out / (name + '.png')) + ')')
    xbmc.sleep(700)
def back():
    xbmc.executebuiltin('Action(PreviousMenu)')
    xbmc.sleep(700)
def examine():
    try:
        assert wait(lambda: xbmcgui.Window(10000).getProperty('Krispijn.WindowOpen') == 'true')
        xbmc.sleep(2000)
        window_id = xbmcgui.getCurrentWindowId()
        window = xbmcgui.Window(window_id)
        nav = window.getControl(50)
        labels = [nav.getListItem(i).getLabel() for i in range(nav.size())]
        result['menu'] = labels
        assert labels == ['Filmavond', 'Trending', 'Bioscoop', 'Series', 'Sport', 'Genres en filters', 'Verder kijken', 'Afspelen stoppen', 'Instellen'], labels
        result['checks']['old_menu'] = True
        wait(lambda: window.getProperty('loading') != 'true')
        result['home_items'] = window.getControl(62).size()
        shot('home')
        nav.selectItem(1)
        xbmc.executebuiltin('SendClick(%d,50)' % window_id)
        assert wait(lambda: window.getProperty('section') == 'Trending')
        wait(lambda: window.getProperty('loading') != 'true')
        result['trending_items'] = window.getControl(60).size()
        result['trending_status'] = window.getProperty('status')
        shot('trending')
        result['checks']['navigation'] = True
        xbmc.executebuiltin('SendClick(%d,81)' % window_id)
        assert wait(lambda: xbmcgui.getCurrentWindowDialogId() == 10100)
        shot('real-debrid-methods')
        result['checks']['account_methods_dialog'] = True
        back()
        if window.getControl(60).size() > 0:
            window.setFocusId(60)
            xbmc.sleep(300)
            xbmc.executebuiltin('SendClick(%d,74)' % window_id)
            xbmc.sleep(4000)
            shot('trailer-start')
            result['trailer_started'] = bool(wait(lambda: xbmc.Player().isPlayingVideo(), 45))
            result['trailer_window'] = xbmcgui.getCurrentWindowId()
            result['trailer_dialog'] = xbmcgui.getCurrentWindowDialogId()
            result['trailer_file'] = xbmc.Player().getPlayingFile() if result['trailer_started'] else ''
            shot('trailer-result')
            back()
            result['checks']['trailer_return'] = bool(wait(lambda: xbmcgui.getCurrentWindowId() == window_id, 10))
        result['passed'] = all(result['checks'].values())
    except Exception:
        result['error'] = traceback.format_exc()
        shot('failure')
        result['passed'] = False
    finally:
        (out / 'report.json').write_text(json.dumps(result, indent=2))
threading.Thread(target=examine, daemon=True).start()
from modules.krispijn_experience import launch
launch()
''')

def rpc(method, params=None):
    req = urllib.request.Request('http://127.0.0.1:8088/jsonrpc', data=json.dumps(dict(jsonrpc='2.0', id=1, method=method, params=params or {})).encode(), headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=8))

env = os.environ.copy()
env['LIBGL_ALWAYS_SOFTWARE'] = '1'
console = (OUT / 'console.log').open('w')
process = subprocess.Popen(['dbus-run-session', '--', 'xvfb-run', '-a', '-s', '-screen 0 1920x1080x24', 'kodi', '--standalone', '--portable', '--audio-backend=alsa'], env=env, stdout=console, stderr=subprocess.STDOUT)
try:
    for attempt in range(60):
        try:
            answer = rpc('JSONRPC.Ping')
            if answer.get('result') == 'pong': break
        except Exception: pass
        time.sleep(1)
    else: raise RuntimeError('Kodi JSON-RPC did not start')
    installed.add('script.krispijn.lab')
    for _ in range(3):
        for name in sorted(installed):
            if (ADDONS / name).is_dir():
                rpc('Addons.SetAddonEnabled', dict(addonid=name, enabled=True))
    print('RUN PROBE', rpc('Addons.ExecuteAddon', dict(addonid='script.krispijn.lab')), flush=True)
    for _ in range(160):
        if (OUT / 'report.json').exists(): break
        time.sleep(1)
    else: raise RuntimeError('Runtime probe did not finish')
    result = json.loads((OUT / 'report.json').read_text())
    print(json.dumps(result, indent=2), flush=True)
    if not result.get('passed'): raise RuntimeError('Runtime probe failed')
finally:
    try: rpc('Application.Quit')
    except Exception: pass
    try: process.wait(timeout=15)
    except subprocess.TimeoutExpired: process.terminate()
    for log in PROFILE.rglob('kodi.log'):
        shutil.copyfile(log, OUT / 'kodi.log')
