import importlib.util
import json
from pathlib import Path
import types
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('television', ROOT / 'video-mod/television.py')
tv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tv)


def listing(*rows):
    return json.dumps({'result': {'files': list(rows)}})


class Television(unittest.TestCase):
    def test_home_and_regions_make_no_network_calls(self):
        rpc = Mock(side_effect=AssertionError('No network on landing'))
        home = tv.catalog('/addon', rpc=rpc)
        self.assertEqual([r['title'] for r in home['results'][:3]], ['NPO 1', 'NPO 2', 'NPO 3'])
        self.assertIn('NOS Journaal', [r['title'] for r in home['results']])
        self.assertEqual(len(tv.catalog('/addon', 'regional', rpc=rpc)['results']), 13)
        self.assertEqual(len(tv.catalog('/addon', 'extra', rpc=rpc)['results']), 3)
        rpc.assert_not_called()

    def test_live_lookup_does_not_confuse_main_and_extra_channel(self):
        url = tv.route(action='playvideo', pickle='provided-by-retrospect')
        rpc = Mock(side_effect=[listing({'label': '[B]Live TV[/B]', 'filetype': 'directory', 'file': tv.route(pickle='live-folder')}),
                                listing({'label': 'NPO1 Extra', 'filetype': 'file', 'file': tv.route(pickle='extra')},
                                        {'label': 'NPO1', 'filetype': 'file', 'file': url})])
        self.assertEqual(tv.live_url('NPO 1', rpc), url)
        self.assertEqual(rpc.call_count, 2)

    def test_journal_exact_program_lookup(self):
        rpc = Mock(return_value=listing({'label': 'NOS Journaal', 'filetype': 'directory', 'file': tv.route(pickle='journal')},
                                        {'label': 'NOS Jeugdjournaal', 'filetype': 'directory', 'file': tv.route(pickle='other')}))
        self.assertEqual(tv.journal_url(rpc), tv.route(pickle='journal'))
        args = json.loads(rpc.call_args.args[0])
        query = parse_qs(urlsplit(args['params']['directory']).query)
        self.assertEqual(query['needle'], ['NOS Journaal'])

    def test_errors_and_missing_channel_are_not_playable_results(self):
        for data in ('[]', 'bad-json', '{"error":{"code":-1}}', listing()):
            with self.assertRaises(tv.TelevisionError):
                tv.live_url('NPO1', Mock(return_value=data))

    def test_browse_keeps_routes_and_excludes_external_or_premium_items(self):
        rpc = Mock(return_value=listing({'label': 'Journaal', 'filetype': 'file', 'file': tv.route(pickle='episode')},
                                        {'label': 'Premium', 'filetype': 'file', 'file': tv.route(pickle='paid')},
                                        {'label': 'Extern', 'filetype': 'file', 'file': 'plugin://other/?play=1'}))
        result = tv.catalog('/addon', url=tv.route(), rpc=rpc)
        self.assertEqual(len(result['results']), 1)
        self.assertEqual(result['results'][0]['tv_action'], 'play')

    def test_play_uses_provider_without_real_debrid(self):
        player = Mock()
        with patch.dict('sys.modules', {'xbmc': types.SimpleNamespace(Player=lambda: player)}):
            tv.play(tv.route(action='playvideo', pickle='x'))
            with self.assertRaises(tv.TelevisionError):tv.play('https://example.org')
        player.play.assert_called_once()

    def test_missing_provider_installs_from_kodi_without_accounts(self):
        xbmc = types.SimpleNamespace(getCondVisibility=Mock(return_value=False), executebuiltin=Mock())
        with patch.dict('sys.modules', {'xbmc': xbmc, 'xbmcaddon': Mock(), 'xbmcgui': Mock()}):
            self.assertFalse(tv.ensure_ready())
        xbmc.executebuiltin.assert_called_once_with('InstallAddon(plugin.video.retrospect)')

    def test_provider_hides_paid_content(self):
        addon = Mock()
        with patch.dict('sys.modules', {'xbmc': types.SimpleNamespace(getCondVisibility=lambda _: True),
                                       'xbmcaddon': types.SimpleNamespace(Addon=lambda _: addon), 'xbmcgui': Mock()}):
            self.assertTrue(tv.ensure_ready())
        addon.setSetting.assert_called_once_with('hide_premium', 'true')


if __name__ == '__main__':unittest.main()
