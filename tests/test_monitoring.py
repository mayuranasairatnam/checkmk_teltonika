"""
Offline transport and check tests for the Teltonika RutOS special agent.
"""

import io
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
FAMILY = ROOT / 'cmk_addons_plugins' / 'checkmk_teltonika'
AGENT = runpy.run_path(str(FAMILY / 'libexec/agent_teltonika'))


class MonitoringTests(unittest.TestCase):
    """
    Exercise RutOS collection and Checkmk checks without a live device.
    """

    def test_collection_and_request_flow(self):
        """
        Verify login, monitoring requests, logout and allowlisting with simulated TRB500 data.

        Input:
            None.

        Output:
            None. Checks request sequence, memory, interface, modem IP and SMS collection, credentials and allowlisting.

        """
        client = AGENT['Client']('router.example', 443, 30, True)
        responses = [
            {'success': True, 'data': {'token': 'session-key'}},
            {'success': True, 'data': {'static': {'device_name': 'TRB500', 'fw_version': 'TRB500_R_00.07.24.7',
                'hostname': 'router'}, 'mnfinfo': {'serial': '123456'}, 'board': {'hwinfo': {'mobile': True}}}},
            {'success': True, 'data': {'memory': {'ram_percentage': 72.42, 'ram_buffered': 343,
                'ram_total': 10000, 'flash_percentage': 0.75, 'private': 'secret'}}},
            {'success': True, 'data': [{'interface': 'lan', 'device': 'br-lan', 'up': True, 'uptime': 200}]},
            {'success': True, 'data': [{'ifname': 'br-lan', 'statistics': {'rx_bytes': 1000, 'tx_bytes': 2000,
                                                                            'private': 'secret'}}]},
            {'success': True, 'data': [{'id': '_lan1', 'state': 'up', 'speed': 1000, 'duplex': 'true'}]},
            {'success': True, 'data': [{'id': '1-1', 'state': 'Connected', 'rsrp': -85, 'simstate': 'Inserted',
                                       'ipaddr': '192.0.2.1', 'imei': 'private', 'imsi': 'private', 'iccid': 'private'}]},
            {'success': True, 'data': [{'id': 1, 'number': '+41790000000', 'message': 'private SMS text'}]},
            {'success': True, 'data': [{'used': '2', 'total': '10', 'modem': '1-1'}]},
            {'success': False, 'errors': [{'code': 100}]},
            {'success': True, 'data': [
                {'type': 'SMS', 'event': 'SMS sent to +41790000000', 'date': '2026-12-22 12:30:00'},
                {'type': 'SMS', 'event': 'Failed to send SMS message private SMS text', 'date': '2026-12-22 12:31:00'},
                {'type': 'SMS', 'event': 'Received SMS: SMS sent to +41790000000', 'date': '2026-12-22 12:32:00'},
                {'type': 'SMS', 'event': 'Successfully sent SMS to +41790000000', 'date': '2026-12-22 12:29:00'},
            ]},
            {'success': True, 'data': {'response': 'Logout successful'}},
        ]
        client.opener = Mock()
        client.opener.open.side_effect = [io.BytesIO(json.dumps(response).encode()) for response in responses]
        data = AGENT['collect'](client, 'monitor', 'password-value')
        requests = [call.args[0] for call in client.opener.open.call_args_list]
        self.assertEqual([(request.get_method(), request.full_url.split('/api/')[1]) for request in requests], [
            ('POST', 'login'), ('GET', 'system/device/status'), ('GET', 'system/device/usage/status'),
            ('GET', 'interfaces/basic/status'), ('GET', 'interfaces/status'), ('GET', 'ports_settings/status'),
            ('GET', 'modems/status'), ('GET', 'messages/status'), ('GET', 'messages/storage/status'),
            ('GET', 'troubleshoot/system/status'), ('GET', 'events_log/config'), ('POST', 'logout'),
        ])
        self.assertEqual(json.loads(requests[0].data), {'username': 'monitor', 'password': 'password-value'})
        self.assertIsNone(requests[0].get_header('Authorization'))
        for request in requests[1:]:
            self.assertEqual(request.get_header('Authorization'), 'Bearer session-key')
        self.assertIsNone(client.token)
        self.assertEqual(data['errors'], [])
        self.assertEqual(data['system']['device_name'], 'TRB500')
        self.assertNotIn('resources', data)
        self.assertEqual(data['memory'], {'ram_percentage': 72.42, 'ram_buffered': 343,
                                          'ram_total': 10000, 'flash_percentage': 0.75})
        self.assertEqual(data['interfaces'], [{'interface': 'lan', 'device': 'br-lan', 'up': True, 'uptime': 200,
                                               'rx_bytes': 1000, 'tx_bytes': 2000}])
        self.assertEqual(data['ports'], [{'id': '_lan1', 'state': 'up', 'speed': 1000, 'duplex': 'true'}])
        self.assertEqual(data['modems'][0]['rsrp'], -85)
        self.assertEqual(data['modems'][0]['ipaddr'], '192.0.2.1')
        self.assertEqual(data['sms'], {'stored': 1, 'storage': {'used': 2, 'free': 8},
                                       'delivery': {'sent': 2, 'failed': 1, 'last_success': '2026-12-22T12:30:00',
                                                    'source': 'event log'}})
        for secret in ('session-key', 'password-value', 'imei', 'imsi', 'iccid', 'private', '+41790000000'):
            self.assertNotIn(secret, json.dumps(data))

    def test_partial_failure_and_unsupported_modem_api(self):
        """
        Verify fallback paths and preserve successful data when one endpoint fails.

        Input:
            None.

        Output:
            None. Checks optional memory, port, modem and SMS endpoints, retained data and session cleanup.

        """
        client = Mock()
        client.request.side_effect = [
            {'static': {'device_name': 'TRB500'}},
            AGENT['APIError']('Unsupported memory', unsupported=True), AGENT['APIError']('Unsupported versioned memory', unsupported=True),
            AGENT['APIError']('Interface unavailable'),
            AGENT['APIError']('Unsupported ports', unsupported=True),
            AGENT['APIError']('Unsupported', unsupported=True),
            AGENT['APIError']('Unsupported', unsupported=True),
            {'name': 'Internal modem', 'state': 'Connected'},
            [],
            AGENT['APIError']('Unsupported storage', unsupported=True),
            AGENT['APIError']('Unsupported system log', unsupported=True),
            AGENT['APIError']('Unsupported event log', unsupported=True),
        ]
        data = AGENT['collect'](client, 'monitor', 'secret')
        self.assertEqual(data['errors'], ['Interface unavailable'])
        self.assertEqual(data['system']['device_name'], 'TRB500')
        self.assertEqual(data['modems'][0]['name'], 'Internal modem')
        client.logout.assert_called_once_with()
        self.assertNotIn('interfaces', data)
        self.assertNotIn('memory', data)
        self.assertEqual(data['sms'], {'stored': 0})

    def test_sms_storage_and_event_validation(self):
        """
        Verify capacity calculation and rejection of unsupported SMS responses.

        Input:
            None.

        Output:
            None. Checks multiple modems, inconsistent or missing measurements,
            empty logs and normalization of timestamps.

        """
        self.assertEqual(AGENT['sms_storage']([{'used': 1, 'total': 10}, {'used': 2, 'available': 8}]),
                         {'used': 3, 'free': 17})
        self.assertIsNone(AGENT['sms_storage']({'used': 5, 'total': 2}))
        self.assertIsNone(AGENT['sms_storage']({'used': 1}))
        self.assertIsNone(AGENT['sms_storage']({'used': True, 'total': 2}))
        self.assertIsNone(AGENT['sms_delivery']({'unexpected': 'private'}))
        self.assertIsNone(AGENT['sms_delivery']([{'unexpected': 'private'}]))
        self.assertEqual(AGENT['sms_delivery']([]), {'sent': 0, 'failed': 0, 'last_success': None})
        self.assertEqual(AGENT['sms_delivery']({'system': [{'type': 'SMS', 'event': 'Sent to +41790000000',
                                                            'timestamp': '1766400000'}]}),
                         {'sent': 1, 'failed': 0, 'last_success': '2025-12-22T10:40:00+00:00'})
        self.assertIsNone(AGENT['sms_event_time']('private message'))
        log = '\n'.join([
            '1 Tue Dec 22 12:30:00 2026 daemon.info /usr/sbin/sms_utils: [1-1] SMS sent to +41790000000',
            '2 Tue Dec 22 12:31:00 2026 daemon.err /usr/sbin/sms_utils: [1-1] Failed to send SMS message secret',
            '3 Tue Dec 22 12:32:00 2026 daemon.info other: SMS sent to +41790000000',
        ])
        self.assertEqual(AGENT['sms_system_log']({'log': log}),
                         {'sent': 1, 'failed': 1, 'last_success': '2026-12-22T12:30:00'})
        self.assertIsNone(AGENT['sms_system_log']({'unexpected': 'private'}))

    def test_failed_login_does_not_query_monitoring_endpoints(self):
        """
        Verify an authentication failure produces an API service error only.

        Input:
            None.

        Output:
            None. Checks failure diagnostics and absence of subsequent requests.

        """
        client = Mock()
        client.login.side_effect = AGENT['APIError']('Login rejected')
        self.assertEqual(AGENT['collect'](client, 'monitor', 'secret'), {'errors': ['Login rejected']})
        client.request.assert_not_called()
        client.logout.assert_not_called()

    def test_monitoring_checks_and_labels(self):
        """
        Verify discovery, firmware label normalization, identity checks, metrics and missing-data handling.

        Input:
            None.

        Output:
            None. Checks identity, memory, interface, both modem modes, sensor and SMS services and metrics without Checkmk installed.

        """
        state = SimpleNamespace(OK='OK', WARN='WARN', CRIT='CRIT', UNKNOWN='UNKNOWN')

        def metric(name, value, **kwargs):
            """
            Capture a simulated Checkmk metric.

            Input:
                name: Metric name.
                value: Numeric measurement.
                kwargs: Additional metric attributes.

            Output:
                Recorded metric.

            """
            return SimpleNamespace(name=name, value=value, **kwargs)

        def levels(value, **kwargs):
            """
            Simulate Checkmk threshold evaluation for the fixture.

            Input:
                value: Numeric measurement.
                kwargs: Threshold and rendering arguments.

            Output:
                Yields a result and the measurement metric.

            """
            mode, thresholds = kwargs['levels_lower']
            result_state = state.OK
            if mode == 'fixed':
                warn, crit = thresholds
                result_state = state.CRIT if value <= crit else state.WARN if value < warn else state.OK
            yield SimpleNamespace(state=result_state, summary=kwargs['render_func'](value))
            yield metric(kwargs['metric_name'], value)

        rates = Mock(side_effect=[ValueError, ValueError, 125000, 250000, -1, 0])
        api = SimpleNamespace(AgentSection=SimpleNamespace, CheckPlugin=SimpleNamespace,
            GetRateError=ValueError, get_rate=rates, get_value_store=Mock(return_value={}),
            render=SimpleNamespace(bytes=lambda value: f'{value:g} B', timespan=lambda value: f'{value / 3600:.1f} h',
                                   networkbandwidth=lambda value: f'{value * 8 / 1_000_000:g} Mbit/s'),
            HostLabel=lambda key, value: (key, value), Metric=metric, Result=SimpleNamespace,
            Service=SimpleNamespace, State=state, check_levels=levels)
        with patch.dict('sys.modules', {'cmk.agent_based.v2': api}):
            checks = runpy.run_path(str(FAMILY / 'agent_based/teltonika.py'))
        data = {'errors': [], 'system': {'device_name': 'TRB500', 'hostname': 'TRB500', 'fw_version': 'TRB500_R_00.07.24.7', 'serial': 'TEST-SERIAL-001'},
                'resources': {'uptime': 3600, 'cpu_usage': 25, 'memory': {'total': 100, 'available': 40}},
                'memory': {'ram_percentage': '72.42', 'ram_buffered': 343, 'ram_total': 10000,
                           'flash_percentage': 0.75},
                'sms': {'stored': 0, 'storage': {'used': 2, 'free': 8},
                        'delivery': {'sent': 2, 'failed': 1, 'last_success': '2026-12-22T12:30:00'}},
                'interfaces': [{'interface': 'lan', 'up': True, 'uptime': 3471894, 'rx_bytes': 1000, 'tx_bytes': 2000, 'speed': 1000, 'mtu': 1500}, {'interface': 'wan', 'up': False},
                               {'interface': 'loopback', 'up': True}],
                'ports': [{'id': '_lan1', 'state': 'up', 'speed': 100, 'duplex': 'false'}],
                'modems': [{'id': '1-1', 'data_conn_state': 'Disconnected', 'netstate': 'Registered, home',
                            'simstate': 'Inserted', 'operator': 'Swisscom', 'conntype': '5G (NSA): VoLTE',
                            'band': 'LTE B3', 'active_sim': 1, 'rssi': -80, 'rsrp': -109,
                            'rsrq': -8, 'sinr': 7, 'temperature': 26}]}
        parsed = checks['parse_teltonika']([[json.dumps(data)]])
        self.assertEqual(dict(checks['host_labels_teltonika'](parsed)), {
            'cmk/vendor': 'teltonika', 'teltonika/product': 'rutos', 'teltonika/deployment': 'hardware',
            'teltonika/model': 'TRB500', 'teltonika/version': '7.24.7',
        })
        self.assertEqual(len(list(checks['discover_api'](parsed))), 1)
        self.assertEqual([service.item for service in checks['discover_system'](parsed)],
                         ['Model', 'Hostname', 'Firmware', 'Serial Number'])
        self.assertNotIn('check_plugin_teltonika_system', checks)
        for item, expected in (('Model', 'TRB500'), ('Hostname', 'TRB500'),
                               ('Firmware', 'TRB500_R_00.07.24.7'), ('Serial Number', 'TEST-SERIAL-001')):
            result = next(checks['check_system'](item, parsed))
            self.assertEqual(result.state, state.OK)
            self.assertEqual(result.summary, f'{item}: {expected}')
        partial = {'system': {'device_name': 'unknown', 'model': 'TRB500', 'hostname': ' '}}
        self.assertEqual([service.item for service in checks['discover_system'](partial)], ['Model'])
        self.assertEqual(next(checks['check_system']('Model', partial)).summary, 'Model: TRB500')
        self.assertEqual(next(checks['check_system']('Firmware', partial)).state, state.UNKNOWN)
        self.assertEqual(list(checks['discover_system']({})), [])
        self.assertNotIn('check_plugin_teltonika_resources', checks)
        self.assertEqual([service.item for service in checks['discover_memory'](parsed)],
                         ['RAM Used', 'RAM Buffered', 'Flash Used'])
        for item, metric_name, expected in (('RAM Used', 'teltonika_ram_used', 72.42),
                                            ('RAM Buffered', 'teltonika_ram_buffered', 3.43),
                                            ('Flash Used', 'teltonika_flash_used', 0.75)):
            result, measurement = list(checks['check_memory'](item, parsed))
            self.assertEqual(result.state, state.OK)
            self.assertEqual(result.summary, f'{item}: {expected:.2f}%')
            self.assertEqual(measurement.name, metric_name)
            self.assertAlmostEqual(measurement.value, expected)
        partial_memory = {'memory': {'ram_total': 100, 'ram_used': 50, 'ram_buffered': 0,
                                     'flash_percentage': -1, 'flash_total': 0, 'flash_used': 0}}
        self.assertEqual([service.item for service in checks['discover_memory'](partial_memory)],
                         ['RAM Used', 'RAM Buffered'])
        self.assertEqual(list(checks['check_memory']('RAM Used', partial_memory))[1].value, 50)
        self.assertEqual(list(checks['check_memory']('RAM Buffered', partial_memory))[1].value, 0)
        self.assertEqual(next(checks['check_memory']('Flash Used', partial_memory)).state, state.UNKNOWN)
        self.assertEqual(list(checks['discover_memory']({'memory': {'ram_percentage': True}})), [])
        self.assertEqual(list(checks['discover_memory']({})), [])
        self.assertEqual([service.item for service in checks['discover_interfaces'](parsed)], ['lan', 'Port _lan1'])
        first = list(checks['check_interface']('lan', parsed))
        self.assertIn('Connection uptime: 964.4 h', [r.summary for r in first if hasattr(r, 'summary')])
        self.assertNotIn('if_in_bps', [r.name for r in first if hasattr(r, 'name')])
        self.assertIn('RX total: 1000 B', [r.notice for r in first if hasattr(r, 'notice')])
        second = list(checks['check_interface']('lan', parsed))
        self.assertEqual({r.name: r.value for r in second if hasattr(r, 'name')},
                         {'teltonika_interface_uptime': 3471894, 'teltonika_interface_speed': 1000000000,
                          'if_in_bps': 1000000, 'if_out_bps': 2000000})
        self.assertIn('RX: 1 Mbit/s', [r.summary for r in second if hasattr(r, 'summary')])
        self.assertIn('TX utilization: 0.2%', [r.summary for r in second if hasattr(r, 'summary')])
        third = list(checks['check_interface']('lan', parsed))
        self.assertNotIn('if_in_bps', [r.name for r in third if hasattr(r, 'name')])
        port = list(checks['check_interface']('Port _lan1', parsed))
        self.assertIn('Duplex: half', [r.summary for r in port if hasattr(r, 'summary')])
        self.assertIn('Speed: 100 Mbit/s', [r.summary for r in port if hasattr(r, 'summary')])
        self.assertEqual(next(checks['check_interface']('wan', parsed)).state, state.CRIT)
        self.assertEqual(next(checks['check_interface']('missing', parsed)).state, state.UNKNOWN)
        self.assertEqual([service.item for service in checks['discover_modems'](parsed)], ['1-1'])
        self.assertEqual(next(checks['check_api'](parsed)).state, state.OK)
        connection, = list(checks['check_modem_connection']('1-1', {}, parsed))
        self.assertEqual(connection.state, state.WARN)
        self.assertIn('Data connection: Disconnected', connection.summary)
        check = checks['check_modem_connection']
        sms = next(check('1-1', {'mode': 'sms'}, parsed))
        self.assertEqual(sms.state, state.OK)
        self.assertEqual(sms.summary, 'SIM: Inserted, Operator: Swisscom, Registration: Registered, home')
        for line in ('SIM slot: 1', 'Data connection: Disconnected', 'Mobile IP address: N/A', 'Monitoring mode: SMS gateway'):
            self.assertIn(line, sms.details)
        for mode, fields, expected in (
                ('sms', {'netstate': 'Registered, roaming'}, state.OK),
                ('sms', {'netstate': 'Not registered, searching'}, state.WARN),
                ('sms', {'netstate': 'Not registered'}, state.CRIT),
                ('sms', {'netstate': 'Not registered, not searching'}, state.CRIT),
                ('sms', {'simstate': 'Not inserted'}, state.CRIT),
                ('sms', {'simstate': 'PIN required'}, state.CRIT),
                ('sms', {'simstate': None}, state.UNKNOWN),
                ('sms', {'netstate': None}, state.UNKNOWN),
                ('data', {'state': 'Connected'}, state.OK),
                ('data', {'state': 'Connected', 'netstate': 'Registration denied'}, state.CRIT),
                ('data', {}, state.UNKNOWN)):
            modem = {'id': '3-1', 'simstate': 'Inserted', 'netstate': 'Registered, home', **fields}
            with self.subTest(mode=mode, fields=fields):
                self.assertEqual(next(check('3-1', {'mode': mode}, {'modems': [modem]})).state, expected)
        self.assertNotIn('check_plugin_teltonika_modem', checks)
        self.assertEqual([service.item for service in checks['discover_modem_sensors'](parsed)],
                         ['1-1 Network registration', '1-1 Operator', '1-1 Network', '1-1 Band',
                          '1-1 RSSI', '1-1 RSRP', '1-1 RSRQ', '1-1 SINR', '1-1 Temperature'])
        for title, expected in (('Network registration', 'Registered, home'),
                                ('Operator', 'Swisscom'), ('Network', '5G (NSA): VoLTE'), ('Band', 'LTE B3')):
            result, = list(checks['check_modem_sensor'](f'1-1 {title}', {}, parsed))
            self.assertEqual(result.state, state.OK)
            self.assertEqual(result.summary, f'{title}: {expected}')
        for title, metric_name, value, expected_state in (
                ('RSSI', 'teltonika_rssi', -80, state.OK),
                ('RSRP', 'teltonika_rsrp', -109, state.WARN),
                ('RSRQ', 'teltonika_rsrq', -8, state.OK),
                ('SINR', 'teltonika_sinr', 7, state.OK),
                ('Temperature', 'teltonika_modem_temperature', 26, state.OK)):
            result, measurement = list(checks['check_modem_sensor'](f'1-1 {title}', {}, parsed))
            self.assertEqual(result.state, expected_state)
            self.assertEqual((measurement.name, measurement.value), (metric_name, value))
        overridden = next(checks['check_modem_sensor']('1-1 RSRP', {'rsrp': ('fixed', (-80.0, -100.0))}, parsed))
        self.assertEqual(overridden.state, state.CRIT)
        self.assertEqual(next(checks['check_modem_connection']('missing', {}, parsed)).state, state.UNKNOWN)
        self.assertEqual(next(checks['check_modem_sensor']('missing RSSI', {}, parsed)).state, state.UNKNOWN)
        partial_modems = {'modems': [{'name': 'Internal modem', 'netstate': 'Not registered', 'signal': '-80',
                                      'rsrp': 'N/A'}, {'id': '2-1', 'rssi': -65}]}
        self.assertEqual([service.item for service in checks['discover_modem_sensors'](partial_modems)],
                         ['Internal modem Network registration', 'Internal modem RSSI', '2-1 RSSI'])
        self.assertEqual(next(checks['check_modem_sensor']('Internal modem Network registration', {}, partial_modems)).state,
                         state.WARN)
        self.assertEqual(list(checks['check_modem_sensor']('Internal modem RSSI', {}, partial_modems))[1].value, -80)
        self.assertEqual(list(checks['check_modem_sensor']('2-1 RSSI', {}, partial_modems))[1].value, -65)
        self.assertEqual(next(checks['check_modem_sensor']('Internal modem RSRP', {}, partial_modems)).state, state.UNKNOWN)
        self.assertEqual([service.item for service in checks['discover_sms'](parsed)],
                         ['Messages', 'Storage', 'Statistics'])
        self.assertEqual(list(checks['discover_sms']({})), [])
        stored = list(checks['check_sms']('Messages', parsed))
        self.assertEqual(stored[1].value, 0)
        storage = list(checks['check_sms']('Storage', parsed))
        self.assertEqual({r.name: r.value for r in storage if hasattr(r, 'name')},
                         {'teltonika_sms_storage_used': 2, 'teltonika_sms_storage_free': 8,
                          'teltonika_sms_storage_usage': 20})
        self.assertEqual(next(checks['check_sms']('Storage', {'sms': {'storage': {'used': 10, 'free': 0}}})).state, state.CRIT)
        statistics = list(checks['check_sms']('Statistics', parsed))
        self.assertIn('Last successful send: 2026-12-22T12:30:00',
                      [r.summary for r in statistics if hasattr(r, 'summary')])
        self.assertEqual({r.name: r.value for r in statistics if hasattr(r, 'name')},
                         {'teltonika_sms_sent': 2, 'teltonika_sms_failed': 1})
        for item in ('Messages', 'Storage', 'Statistics'):
            self.assertEqual(next(checks['check_sms'](item, {})).state, state.UNKNOWN)
        invalid = checks['parse_teltonika']([['invalid']])
        self.assertEqual(next(checks['check_api'](invalid)).state, state.CRIT)
        self.assertEqual(list(checks['host_labels_teltonika'](invalid)), [])

    def test_command_preserves_secret_reference(self):
        """
        Verify the special-agent rule forwards a password store reference and host address.

        Input:
            None.

        Output:
            None. Checks the opaque password reference and TLS option in the command.

        """
        secret_type = type('Secret', (), {})
        api = SimpleNamespace(Secret=secret_type, SpecialAgentConfig=SimpleNamespace,
                              SpecialAgentCommand=SimpleNamespace, noop_parser=lambda value: value)
        with patch.dict('sys.modules', {'cmk.server_side_calls.v1': api}):
            calls = runpy.run_path(str(FAMILY / 'server_side_calls/teltonika.py'))
        host = SimpleNamespace(primary_ip_config=SimpleNamespace(address='192.0.2.1'), name='router.example')
        secret = secret_type()
        command, = calls['commands']({'user': 'monitor', 'password': secret, 'tls': 'skip'}, host)
        self.assertIs(command.command_arguments[command.command_arguments.index('--password-id') + 1], secret)
        self.assertIn('192.0.2.1', command.command_arguments)
        self.assertIn('--no-cert-check', command.command_arguments)
        with self.assertRaises(TypeError):
            list(calls['commands']({'user': 'monitor', 'password': 'unsafe'}, host))


if __name__ == '__main__':
    unittest.main()
