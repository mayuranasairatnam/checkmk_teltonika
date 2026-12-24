"""
Offline tests for Teltonika SMS notifications.

Input:
    The plug-in sources and simulated dependencies used by the test cases.

Output:
    Offline test cases available to unittest discovery and direct execution.
"""
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PLUGINS = ROOT / 'plugins'
sys.path.insert(0, str(PLUGINS))
import sms_teltonika_common as sms_common  # noqa: E402


def load(name, path):
    """
    Load a Python module or extensionless special agent from its source path.

    Input:
        A module name and path to a Python source file or agent executable.

    Output:
        The loaded module.
    """
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


teltonika = load('sms_teltonika', PLUGINS / 'sms_teltonika')


class TeltonikaTests(unittest.TestCase):
    """
    Test gateway requests, responses and Checkmk parameters.

    Input:
        Constructor arguments supplied by the test runner.

    Output:
        TeltonikaTests instance.
    """
    def test_missing_modem_prevents_login(self):
        """
        Require a modem ID before opening a session.

        Input:
            None.

        Output:
            None. Checks that incomplete settings cannot trigger any request.

        """
        config = {'url': 'https://router.example', 'username': 'user', 'password': 'secret'}
        with patch.object(teltonika, 'request') as http, patch('builtins.print'):
            with self.assertRaisesRegex(sms_common.NotificationError, 'modem'):
                teltonika.send(config, '+41790000000', 'test')
            http.assert_not_called()

    def test_login_timeout_allows_retry(self):
        """
        Preserve retry eligibility before SMS submission.

        Input:
            None.

        Output:
            None. Checks the login endpoint, request count and temporary exit code.

        """
        config = {'url': 'https://router.example', 'username': 'user', 'password': 'secret', 'modem': '3-1'}
        with patch.object(teltonika, 'request', side_effect=sms_common.NotificationError('timeout', 1)) as http, patch('builtins.print'):
            with self.assertRaises(sms_common.NotificationError) as error:
                teltonika.send(config, '+41790000000', 'test')
        self.assertEqual(error.exception.code, 1)
        http.assert_called_once()
        self.assertEqual(http.call_args.args[0], 'https://router.example/api/login')

    def test_api_submission(self):
        """
        Verify API submission directly from Checkmk settings and safe logout.

        Input:
            None.

        Output:
            None. Checks both TLS choices and accepted sends despite failed logout.

        """
        for tls in ('verify', 'skip'):
            env = {'NOTIFY_PARAMETER_MODEM': '3-1',
                   'NOTIFY_PARAMETER_USERNAME': 'user', 'NOTIFY_PARAMETER_URL': 'https://router.example',
                   'NOTIFY_PARAMETER_PASSWORD_1': 'cmk_postprocessed', 'NOTIFY_PARAMETER_TLS': tls,
                   'NOTIFY_PARAMETER_PASSWORD_2': 'explicit_password', 'NOTIFY_PARAMETER_PASSWORD_3_2': 'secret'}
            with patch.dict(os.environ, env, clear=True):
                config = sms_common.configuration('sms_teltonika')
            replies = [(200, b'{"success":true,"data":{"token":"private-token"}}'),
                       (200, b'{"success":true}'), sms_common.NotificationError('logout', 1)]
            with patch.object(teltonika, 'request', side_effect=replies) as http, patch('builtins.print') as log:
                teltonika.send(config, '+41790000000', 'ü' * 161)
            login, send, logout = http.call_args_list
            self.assertEqual([c.args[0] for c in http.call_args_list], [
                config['url'] + '/api/' + path for path in ('login', 'messages/actions/send', 'logout')])
            self.assertTrue(all(c.kwargs['verify_tls'] == (tls == 'verify') for c in http.call_args_list))
            self.assertEqual(json.loads(login.args[1]), {'username': 'user', 'password': 'secret'})
            self.assertNotIn('Authorization', login.args[2])
            self.assertEqual(json.loads(send.args[1]), {'data': {
                'number': '+41790000000', 'message': 'ü' * 160, 'modem': '3-1'}})
            for call in (send, logout):
                self.assertEqual(call.args[2]['Authorization'], 'Bearer private-token')
            for value in ('private-token', 'secret', '+41790000000', 'ü'):
                self.assertNotIn(value, str(log.call_args_list))

    def test_api_failures(self):
        """
        Reject empty modem IDs, login errors and uncertain API submissions.

        Input:
            None.

        Output:
            None. Checks safe diagnostics and absence of fallback or duplicate sends.

        """
        config = {'url': 'https://router.example', 'username': 'user', 'password': 'secret',
                  'modem': '3-1'}
        login = (200, b'{"success":true,"data":{"token":"private-token"}}')
        for override, replies, calls in (
                ({'modem': ''}, [], 0),
                ({}, [(200, b'{"success":true,"data":{}}')], 1),
                ({}, [(200, b'{"success":false}')], 1),
                ({}, [login, (200, b'{"success":false,"errors":[{"code":103,"value":"private"}]}'), (200, b'')], 3),
                ({}, [login, (200, b'invalid'), (200, b'')], 3),
                ({}, [login, sms_common.NotificationError('timeout', 1), (200, b'')], 3)):
            with self.subTest(override=override, replies=replies), patch.object(
                    teltonika, 'request', side_effect=replies) as http, patch('builtins.print') as log:
                with self.assertRaises(sms_common.NotificationError) as error:
                    teltonika.send({**config, **override}, '+41790000000', 'private')
                self.assertEqual(error.exception.code, 2)
                self.assertNotIn('private', str(error.exception) + str(log.call_args_list))
                self.assertEqual(http.call_count, calls)
                if calls == 3:
                    self.assertTrue(http.call_args.args[0].endswith('/api/logout'))
                self.assertTrue(all('/api/' in call.args[0] for call in http.call_args_list))

    def test_explicit_password_and_named_fields(self):
        """
        Verify that the plugin reads named Checkmk parameters and an explicit password.

        Input:
            Checkmk notification environment variables.

        Output:
            None. Checks the resolved password and gateway URL.
        """
        env = {'NOTIFY_PARAMETER_URL': 'https://router.example',
               'NOTIFY_PARAMETER_USERNAME': 'user', 'NOTIFY_PARAMETER_MODEM': '1-1',
               'NOTIFY_PARAMETER_PASSWORD_1': 'cmk_postprocessed',
               'NOTIFY_PARAMETER_PASSWORD_2': 'explicit_password',
               'NOTIFY_PARAMETER_PASSWORD_3_2': 'secret'}
        with patch.dict(os.environ, env, clear=True):
            data = sms_common.configuration('sms_teltonika')
        self.assertEqual(data['password'], 'secret')
        self.assertEqual(data['url'], 'https://router.example')


class TeltonikaTlsTests(unittest.TestCase):
    """
    Test TLS certificate verification for gateway requests.

    Input:
        Constructor arguments supplied by the test runner.

    Output:
        TeltonikaTlsTests instance.
    """

    def test_verification_is_enabled_by_default(self):
        """
        Verify that the gateway request enables certificate verification by default.

        Input:
            None.

        Output:
            None. Checks that all API requests use verify_tls=True.

        """
        config = {'url': 'https://router.example', 'username': 'user', 'password': 'secret', 'modem': '1-1'}
        responses = [(200, b'{"success":true,"data":{"token":"test"}}'),
                     (200, b'{"success":true}'), (204, b'')]
        with patch.object(teltonika, 'request', side_effect=responses) as http:
            teltonika.send(config, '+41790000000', 'test')
        self.assertTrue(all(call.kwargs['verify_tls'] is True for call in http.call_args_list))

    def test_verification_can_be_disabled(self):
        """
        Verify that the gateway request honors the TLS verification opt-out.

        Input:
            None.

        Output:
            None. Checks that all API requests use verify_tls=False.

        """
        config = {'url': 'https://router.example', 'username': 'user', 'password': 'secret',
                  'modem': '1-1', 'tls': 'skip'}
        responses = [(200, b'{"success":true,"data":{"token":"test"}}'),
                     (200, b'{"success":true}'), (204, b'')]
        with patch.object(teltonika, 'request', side_effect=responses) as http:
            teltonika.send(config, '+41790000000', 'test')
        self.assertTrue(all(call.kwargs['verify_tls'] is False for call in http.call_args_list))


class NotificationTests(unittest.TestCase):
    """
    Validate the notification form without a running Checkmk site.

    Input:
        The test method selected by the unittest runner.

    Output:
        A NotificationTests instance for the selected test.
    """

    def test_rule_matches_provider(self):
        """
        Verify the notification form, stored TLS choices and provider settings.

        Input:
            None.

        Output:
            None. Checks the required modem field, TLS normalization and environment defaults.

        """
        api = {
            'cmk.rulesets.v1': SimpleNamespace(Title=str, Help=str),
            'cmk.rulesets.v1.form_specs': SimpleNamespace(
                SingleChoice=SimpleNamespace, SingleChoiceElement=SimpleNamespace, DefaultValue=lambda value: value,
                DictElement=SimpleNamespace, Dictionary=SimpleNamespace,
                Password=SimpleNamespace, String=SimpleNamespace),
            'cmk.rulesets.v1.rule_specs': SimpleNamespace(
                NotificationParameters=SimpleNamespace, Topic=SimpleNamespace(NOTIFICATIONS='notifications')),
        }
        with patch.dict(sys.modules, api):
            rules = runpy.run_path(str(ROOT / 'cmk_addons_plugins/notification_teltonika/rulesets/notifications.py'))
        rule = rules['rule_spec_sms_teltonika']
        self.assertTrue((ROOT / 'plugins' / rule.name).is_file())
        fields = rule.parameter_form().elements
        self.assertEqual(set(fields), {'url', 'username', 'password', 'modem', 'tls'})
        self.assertTrue(fields['modem'].required)
        self.assertEqual(fields['tls'].parameter_form.prefill, 'verify')
        self.assertEqual([e.name for e in fields['tls'].parameter_form.elements], ['verify', 'skip'])
        normalize = rule.parameter_form().migrate
        credentials = {'url': 'https://router.example', 'username': 'user', 'password': ('store', 'sms')}
        for flag, expected in ((True, 'skip'), (False, 'verify'), ('false', 'verify'), (None, 'verify')):
            with self.subTest(flag=flag):
                stored = {**credentials, 'skip_tls_verify': flag}
                normalized = normalize(stored)
                self.assertEqual(normalized, {**credentials, 'tls': expected})
                self.assertEqual(normalize(normalized), normalized)
                self.assertIn('skip_tls_verify', stored)
        current = {**credentials, 'modem': '3-1', 'tls': 'verify'}
        self.assertEqual(normalize({**current, 'skip_tls_verify': True}), current)
        self.assertEqual(normalize(credentials), credentials)
        provider = runpy.run_path(str(ROOT / 'plugins/sms_teltonika_common.py'))
        with patch.dict(os.environ, {'NOTIFY_PARAMETER_PASSWORD_2': 'explicit_password',
                                     'NOTIFY_PARAMETER_PASSWORD_1': 'cmk_postprocessed',
                                     'NOTIFY_PARAMETER_PASSWORD_3_2': 'example'}, clear=True):
            config = provider['configuration'](rule.name)
            self.assertEqual(set(fields), set(config))
            self.assertEqual(config['tls'], 'verify')
            os.environ['NOTIFY_PARAMETER_TLS'] = 'skip'
            self.assertEqual(provider['configuration'](rule.name)['tls'], 'skip')
            os.environ['NOTIFY_PARAMETER_TLS'] = 'verify'
            self.assertEqual(provider['configuration'](rule.name)['tls'], 'verify')


if __name__ == '__main__':
    unittest.main()
