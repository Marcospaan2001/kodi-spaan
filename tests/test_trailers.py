"""Controleer het afspeelvenster en late callbacks zonder Kodi of YouTube-account."""
import ast
import threading
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import urlencode
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


class Window:
    def __init__(self, *args, **kwargs):
        self.properties = {}
        self.closed = False
    def setProperty(self, key, value):
        self.properties[key] = value
    def setFocusId(self, control):
        self.focus = control
    def close(self):
        self.closed = True


class Player:
    def __init__(self):
        self.stop = Mock()
    def isPlayingVideo(self):
        return False


class Trailers(unittest.TestCase):
    def setUp(self):
        source = ast.parse((ROOT / 'video-mod/experience.py').read_text())
        launch = next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == 'launch')
        definitions = [node for node in launch.body if isinstance(node, ast.ClassDef) and node.name in ('Trailer', 'TrailerPlayer')]
        self.xbmc = types.SimpleNamespace(Player=Player, executebuiltin=Mock(), Monitor=Mock())
        self.namespace = dict(xbmc=self.xbmc, xbmcgui=types.SimpleNamespace(WindowXML=Window),
                              threading=threading, time=types.SimpleNamespace(monotonic=Mock()), urlencode=urlencode)
        exec(compile(ast.Module(body=definitions, type_ignores=[]), 'trailer-classes', 'exec'), self.namespace)
        self.preview = self.namespace['Trailer'](video={'key': 'trailer-id', 'name': 'Trailer'})
        with patch.object(threading, 'Thread'):
            self.preview.onInit()

    def test_player_is_scheduled_after_window_initialisation(self):
        self.assertIsInstance(self.preview, Window)
        command, = self.xbmc.executebuiltin.call_args.args
        self.assertTrue(command.startswith('PlayMedia(plugin://plugin.video.youtube/play/?'))
        self.assertTrue(command.endswith(',1)'))
        self.preview.onInit()
        self.xbmc.executebuiltin.assert_called_once()

    def test_failure_and_end_are_visible(self):
        self.preview.player.onPlayBackError()
        self.assertIn('niet afspelen', self.preview.properties['status'])
        self.preview.player.onPlayBackEnded()
        self.assertIn('afgelopen', self.preview.properties['status'])

    def test_close_stops_late_playback(self):
        self.preview.close()
        self.assertTrue(self.preview.closed)
        self.assertTrue(self.preview.stopped.is_set())
        self.preview.player.onAVStarted()
        self.assertEqual(self.preview.player.stop.call_count, 2)

    def test_success_clears_loading(self):
        self.preview.player.onAVStarted()
        self.assertEqual(self.preview.properties['status'], '')

    def test_timeout_provides_actionable_feedback(self):
        self.xbmc.Monitor.return_value.abortRequested.return_value = False
        self.namespace['time'].monotonic.side_effect = [0, 46]
        self.preview.watch_start()
        self.assertIn('controleer YouTube', self.preview.properties['status'])

    def test_restored_sidebar_has_reachable_controls_and_family(self):
        for name in ('Krispijn.xml', 'Krispijn-Fuse.xml'):
            root = ET.parse(ROOT / 'video-mod/resources/skins/Default/1080i' / name)
            controls = {node.get('id'): node for node in root.findall('./controls/control') if node.get('id')}
            self.assertNotEqual(controls['50'].findtext('orientation'), 'horizontal')
            self.assertEqual(int(controls['50'].findtext('left')), 22)
            self.assertTrue(all(str(i) in controls for i in range(300, 307)))
            for node in root.iter():
                if node.tag in ('onleft', 'onright', 'onup', 'ondown') and (node.text or '').isdigit():
                    self.assertIn(node.text, controls)
