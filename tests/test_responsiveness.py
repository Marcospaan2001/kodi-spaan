"""Regressies rond annuleren, snelle navigatie en alternatieve sportkanalen."""
import importlib.util
import io
import json
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'video-mod' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

catalogue = load('catalogue')
sport = load('sport_sources')
sports = load('sports')


class Responsiveness(unittest.TestCase):
    def test_new_category_does_not_wait_for_cancelled_download(self):
        entered, release, cancel = threading.Event(), threading.Event(), threading.Event()
        def download(path):
            if path.startswith('trending/'):
                entered.set()
                release.wait(2)
                return {'results': [{'id': 1, 'title': 'Old', 'media_type': 'movie'}]}
            return {'results': [{'id': 2, 'title': 'New'}]}
        with tempfile.TemporaryDirectory() as tmp:
            client = catalogue.Catalogue('token', tmp)
            client.cancelled = cancel.is_set
            errors = []
            def fetch_old():
                try: client.fetch('trending')
                except catalogue.CatalogueCancelled: errors.append('cancelled')
            with patch.object(client, '_download', side_effect=download):
                worker = threading.Thread(target=fetch_old)
                worker.start()
                try:
                    self.assertTrue(entered.wait(1))
                    cancel.set()
                    worker.join(1)
                    self.assertFalse(worker.is_alive())
                    self.assertEqual(errors, ['cancelled'])
                    client.cancelled = lambda: False
                    self.assertEqual(client.fetch('movie')['results'][0]['id'], 2)
                    self.assertEqual(len(list(Path(tmp).glob('*.json'))), 1)
                finally:
                    release.set()
                    worker.join(2)
                    client.close()

    def test_future_timestamp_and_bad_cache_do_not_hide_current_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = catalogue.Catalogue('', tmp, transport=lambda _: {'results': [{'id': 7}]}, clock=lambda: 1000)
            client.fetch('movie')
            file, = Path(tmp).glob('*.json')
            file.write_text(json.dumps({'time': 2000, 'data': {'results': [{'id': 9}]}}))
            self.assertEqual(client.fetch('movie')['results'][0]['id'], 7)
            file.write_text('[]')
            self.assertEqual(client.fetch('movie')['results'][0]['id'], 7)
            client.close()

    def test_cache_write_failure_still_returns_online_catalogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = catalogue.Catalogue('', tmp, transport=lambda _: {'results': [{'id': 7}]})
            with patch.object(client, '_save', side_effect=OSError('full')):
                self.assertEqual(client.fetch('movie')['results'][0]['id'], 7)
            client.close()

    def test_failed_first_sport_channel_tries_next_channel(self):
        entries = json.dumps([{'embedUrl': 'https://a.example/embed'}, {'embedUrl': 'https://b.example/embed'}])
        response = io.BytesIO(b'#EXTM3U\n#EXTINF:5,\nsegment.ts\n')
        response.geturl = lambda: 'https://b.example/live.m3u8'
        with patch.object(sport, 'request', side_effect=[entries, '"https://a.example/live.m3u8"', '"https://b.example/live.m3u8"']) as pages, patch.object(sport, 'urlopen', side_effect=[HTTPError('https://a.example/live.m3u8', 404, 'offline', {}, None), response]):
            result = sport.find_stream({'url': 'https://streamcenter.st/watch/match', 'provider': 'StreamsCenter'})
        self.assertEqual(result['url'], 'https://b.example/live.m3u8')
        self.assertEqual(pages.call_count, 3)

    def test_cancelled_stream_does_not_try_more_addresses(self):
        with patch.object(sport, 'request') as request:
            with self.assertRaises(sport.SportCancelled):
                sport.find_stream({'url': 'https://example.org', 'provider': 'FawaNews'}, lambda: True)
        request.assert_not_called()

    def test_failed_provider_retains_recent_results_without_extending_age(self):
        row = {'title': 'Match', 'url': 'https://example.org', 'sport': 'Voetbal', 'provider': 'FawaNews', 'detail': ''}
        with tempfile.TemporaryDirectory() as tmp, patch.object(sport, 'request', side_effect=sport.SportError('offline')):
            cache = Path(tmp) / 'sports-events.json'
            cache.write_text(json.dumps({'time': 1000, 'rows': [row], 'errors': []}))
            with patch.object(sport.time, 'time', return_value=1130):
                result, errors = sport.events('Voetbal', Path(tmp))
            self.assertTrue(result[0]['stale'])
            self.assertEqual(json.loads(cache.read_text())['provider_times']['FawaNews'], 1000)
            with patch.object(sport.time, 'time', return_value=1950):
                result, errors = sport.events('Voetbal', Path(tmp))
            self.assertEqual(result, [])

    def test_all_sports_share_cache_and_refresh_bypasses_it(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(sport, 'request', return_value='') as request:
            sport.events('Voetbal', Path(tmp))
            sport.events('Darts', Path(tmp))
            sport.events('Formule 1', Path(tmp))
            self.assertEqual(request.call_count, 2)
            sport.events('Voetbal', Path(tmp), refresh=True)
            self.assertEqual(request.call_count, 4)

    def test_cancel_at_completion_cannot_return_playable_result(self):
        progress = Mock()
        progress.iscanceled.return_value = True
        monitor = Mock()
        monitor.abortRequested.return_value = False
        modules = {'xbmcgui': types.SimpleNamespace(DialogProgress=lambda: progress), 'xbmc': types.SimpleNamespace(Monitor=lambda: monitor)}
        with patch.dict('sys.modules', modules):
            self.assertIsNone(sports.wait_job('Test', lambda: {'url': 'https://example.org/live.m3u8'}))
        progress.close.assert_called_once()

    def test_provider_label_does_not_change_resolver_identifier(self):
        row = {'title': 'Match --- CH 2', 'url': 'https://example.org', 'sport': 'Voetbal', 'provider': 'StreamsCenter', 'detail': ''}
        with patch.object(sport, 'events', return_value=([row], [])):
            data = sport.hub_events('Voetbal', Path('/tmp'), '/addon')
        self.assertEqual(data['results'][0]['provider'], 'StreamsCenter')
        self.assertEqual(data['results'][0]['source_caption'], 'StreamsCenter | Kanaal 2')
