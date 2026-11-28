import ast
import importlib.util
import io
import json
from pathlib import Path
import threading
import time
import types
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('accounts', ROOT / 'video-mod/accounts.py')
accounts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(accounts)


class Addon:
    def __init__(self, values=None):
        self.values = dict(values or {})
    def getSetting(self, key):
        return self.values.get(key, '')
    def setSetting(self, key, value):
        self.values[key] = value


class Accounts(unittest.TestCase):
    def setUp(self):
        self.addon = Addon()
        self.progress = Mock()
        self.progress.iscanceled.return_value = False
        self.dialog = Mock()
        self.dialog.select.return_value = 0
        self.monitor = Mock()
        self.monitor.abortRequested.return_value = False
        self.monitor.waitForAbort.side_effect = lambda seconds: (time.sleep(.001) or False)
        self.modules = {'xbmc': types.SimpleNamespace(Monitor=lambda: self.monitor, log=Mock(), LOGERROR=4),
                        'xbmcgui': types.SimpleNamespace(DialogProgress=lambda: self.progress, Dialog=lambda: self.dialog, INPUT_ALPHANUM=0, ALPHANUM_HIDE_INPUT=2),
                        'xbmcaddon': types.SimpleNamespace(Addon=lambda _: self.addon)}
        self.patch = patch.dict('sys.modules', self.modules)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.responses = [dict(device_code='device', user_code='ABCD', expires_in=90, interval=3),
                          dict(client_id='client', client_secret='secret'),
                          dict(access_token='token', refresh_token='refresh'),
                          dict(username='test', type='premium', premium=86400)]

    def test_side_menu_opens_real_debrid_dialog_before_network_request(self):
        source = ast.parse((ROOT / 'video-mod/experience.py').read_text())
        cinema = next(node for node in ast.walk(source)
                      if isinstance(node, ast.ClassDef) and node.name == 'Cinema')
        methods = [node for node in cinema.body if node.name in ('onClick', 'settings')]
        namespace = dict(xbmcgui=self.modules['xbmcgui'], addon=self.addon,
                         NAV=[('settings', 'Instellen')], offline_status=accounts.offline_status,
                         manage_accounts=accounts.manage)
        exec(compile(ast.Module(body=methods, type_ignores=[]), 'Cinema', 'exec'), namespace)
        window = Mock()
        window.getControl.return_value.getSelectedPosition.return_value = 0
        window.settings = lambda: namespace['settings'](window)
        self.dialog.select.side_effect = [0, -1]
        with patch.object(accounts, 'request') as request:
            namespace['onClick'](window, 50)
        self.assertEqual([args.args[0] for args in self.dialog.select.call_args_list],
                         ['Instellen', 'Real-Debrid koppelen'])
        request.assert_not_called()

    def clock(self):
        value = [0]
        def tick():
            value[0] += .5
            return value[0]
        return patch.object(accounts.time, 'monotonic', side_effect=tick)

    def test_fresh_profile_opens_window_before_first_request_and_confirms(self):
        def response(*args, **kwargs):
            self.progress.create.assert_called_once()
            return self.responses.pop(0)
        with patch.object(accounts, 'request', side_effect=response), self.clock():
            self.assertTrue(accounts.connect(self.addon))
        self.assertEqual(self.addon.getSetting('rd.token'), 'token')
        self.assertEqual(self.addon.getSetting('rd.refresh'), 'refresh')
        self.assertEqual(self.addon.getSetting('rd.enabled'), 'true')
        self.assertTrue(any('ABCD' in str(call) for call in self.progress.update.call_args_list))
        self.dialog.ok.assert_called_once_with('Real-Debrid gekoppeld', 'test[CR]actief abonnement')
        self.progress.close.assert_called_once()

    def test_network_error_has_visible_feedback_on_fresh_profile(self):
        with patch.object(accounts, 'request', side_effect=accounts.AccountError('Netwerk niet bereikbaar')):
            accounts.manage()
        self.assertEqual(self.addon.values, {})
        self.progress.create.assert_called_once()
        self.progress.close.assert_called_once()
        self.dialog.ok.assert_called_once_with('Real-Debrid', 'Netwerk niet bereikbaar')

    def test_failed_verification_preserves_existing_credentials_and_status(self):
        original = {'rd.token': 'old', 'rd.refresh': 'old-refresh', 'krispijn.rd.state': 'old-state'}
        self.addon.values = dict(original)
        with patch.object(accounts, 'request', side_effect=self.responses[:3] + [accounts.AccountError('No account')]), self.clock():
            with self.assertRaises(accounts.AccountError):
                accounts.connect(self.addon)
        self.assertEqual(self.addon.values, original)
        self.dialog.ok.assert_not_called()

    def test_cancel_during_network_cannot_store_late_result(self):
        entered, release = threading.Event(), threading.Event()
        def delayed(*args, **kwargs):
            entered.set()
            release.wait(2)
            return self.responses[0]
        self.progress.iscanceled.side_effect = lambda: entered.is_set()
        try:
            with patch.object(accounts, 'request', side_effect=delayed):
                self.assertFalse(accounts.connect(self.addon))
        finally:
            release.set()
        self.assertEqual(self.addon.values, {})
        self.dialog.ok.assert_not_called()

    def test_invalid_json_shape_is_visible_error(self):
        with patch.object(accounts, 'urlopen', return_value=io.BytesIO(b'[]')):
            with self.assertRaises(accounts.AccountError):
                accounts.request('oauth/v2/device/code')

    def test_auth_and_verification_use_same_host_as_playback(self):
        with patch.object(accounts, 'urlopen', return_value=io.BytesIO(b'{"username":"test"}')) as http:
            accounts.request('rest/1.0/user', token='secret-token')
        req = http.call_args.args[0]
        self.assertEqual(req.full_url, 'https://app.real-debrid.com/rest/1.0/user')
        self.assertEqual(req.get_header('Authorization'), 'Bearer secret-token')

    def test_parameter_error_is_not_hidden_as_pending(self):
        error = HTTPError('https://example.invalid', 403, 'error', {}, io.BytesIO(b'{"error":"wrong_parameter","error_code":2}'))
        with patch.object(accounts, 'urlopen', side_effect=error):
            with self.assertRaisesRegex(accounts.AccountError, '403'):
                accounts.request('oauth/v2/device/credentials', pending=True)

    def test_unapproved_device_can_keep_waiting(self):
        error = HTTPError('https://example.invalid', 403, 'error', {}, io.BytesIO(b'{"error":"bad_token","error_code":9}'))
        with patch.object(accounts, 'urlopen', side_effect=error):
            self.assertIsNone(accounts.request('oauth/v2/device/credentials', pending=True))

    def test_bad_kodi_call_is_reported_without_secret(self):
        with patch.object(accounts, 'connect', side_effect=RuntimeError('secret-token')):
            accounts.manage()
        self.assertIn('RuntimeError', self.dialog.ok.call_args.args[1])
        self.assertNotIn('secret-token', self.dialog.ok.call_args.args[1])
        self.assertNotIn('secret-token', str(self.modules['xbmc'].log.call_args))

    def test_header_is_actionable_in_both_skins(self):
        for name in ('Krispijn.xml', 'Krispijn-Fuse.xml'):
            xml = ET.parse(ROOT / 'video-mod/resources/skins/Default/1080i' / name)
            button = xml.find("./controls/control[@id='81']")
            self.assertEqual(button.get('type'), 'button')
            self.assertEqual(button.findtext('label'), '$INFO[Window.Property(account)]')

    def test_personal_key_checked_before_storage(self):
        self.dialog.input.return_value = ' personal-key '
        with patch.object(accounts, 'request', return_value=dict(username='test', type='premium', premium=86400)) as request:
            self.assertTrue(accounts.connect_key(self.addon))
        request.assert_called_once_with('rest/1.0/user', token='personal-key')
        self.assertEqual(self.addon.getSetting('rd.token'), 'personal-key')
        self.assertEqual(self.addon.getSetting('rd.refresh'), '')
        self.assertEqual(self.dialog.input.call_args.kwargs['option'], 2)
        self.dialog.notification.assert_called_once()

    def test_invalid_personal_key_keeps_previous_login(self):
        self.addon.values = {'rd.token': 'old', 'rd.refresh': 'old-refresh'}
        self.dialog.input.return_value = 'invalid'
        with patch.object(accounts, 'request', side_effect=accounts.AccountError('Geweigerd')):
            with self.assertRaises(accounts.AccountError):
                accounts.connect_key(self.addon)
        self.assertEqual(self.addon.values, {'rd.token': 'old', 'rd.refresh': 'old-refresh'})
        self.progress.close.assert_called_once()
        self.dialog.notification.assert_not_called()

    def test_cancel_key_input_does_not_request_or_save(self):
        self.dialog.input.return_value = ''
        with patch.object(accounts, 'request') as request:
            self.assertFalse(accounts.connect_key(self.addon))
        request.assert_not_called()
        self.assertEqual(self.addon.values, {})

    def test_cancel_method_choice_does_not_connect(self):
        self.dialog.select.return_value = -1
        with patch.object(accounts, 'connect') as connect, patch.object(accounts, 'connect_key') as key:
            accounts.manage()
        connect.assert_not_called()
        key.assert_not_called()

    def test_setting_write_failure_rolls_back(self):
        self.addon.values = {'rd.token': 'old', 'rd.refresh': 'old-refresh'}
        original_set = self.addon.setSetting
        def write(key, value):
            if key == 'rd.refresh' and value == 'new-refresh':
                raise RuntimeError('write failure')
            original_set(key, value)
        self.addon.setSetting = write
        with self.assertRaises(accounts.AccountError):
            accounts._store(self.addon, {'rd.token': 'new', 'rd.refresh': 'new-refresh'})
        self.assertEqual(self.addon.values, {'rd.token': 'old', 'rd.refresh': 'old-refresh'})


if __name__ == '__main__':
    unittest.main()
