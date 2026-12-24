"""
Checkmk API, system, memory, interface, modem and SMS checks for Teltonika RutOS.
"""

import json
import math
import re
import time

from cmk.agent_based.v2 import AgentSection, CheckPlugin, HostLabel, Metric, Result, Service, State, check_levels, GetRateError, get_rate, get_value_store, render


def parse_teltonika(string_table):
    """
    Decode the Teltonika monitoring section.

    Input:
        string_table: JSON agent section rows.

    Output:
        Monitoring data or a section with an explicit collection error.

    """
    try:
        data = json.loads(''.join(row[0] for row in string_table if row))
        if isinstance(data, dict) and isinstance(data.get('errors'), list):
            return data
    except (TypeError, ValueError, IndexError):
        pass
    return {'errors': ['Invalid Teltonika monitoring data']}


def host_labels_teltonika(section):
    """
    Identify a RutOS host using the reported model and firmware version.

    Input:
        section: Parsed RutOS monitoring section.

    Output:
        Yields vendor, product, model, deployment and available firmware labels.

    """
    system = section.get('system')
    if not isinstance(system, dict) or not system:
        return
    yield HostLabel('cmk/vendor', 'teltonika')
    yield HostLabel('teltonika/product', 'rutos')
    yield HostLabel('teltonika/deployment', 'hardware')
    model = system.get('device_name') or system.get('model')
    if isinstance(model, str) and model.strip().lower() not in ('', 'unknown', 'n/a'):
        yield HostLabel('teltonika/model', model.strip().upper())
    firmware = system.get('fw_version')
    if isinstance(firmware, str):
        version = re.search(r'(?:^|_)(?:00\.)?(\d+)\.(\d+)(?:\.(\d+))?', firmware.strip())
        if version:
            yield HostLabel('teltonika/version', '.'.join(str(int(part)) for part in version.groups() if part is not None))


agent_section_teltonika_rutos = AgentSection(name='teltonika_rutos', parse_function=parse_teltonika,
                                            host_label_function=host_labels_teltonika)


def discover_api(section):
    """
    Discover the API health service even when data collection fails.

    Input:
        section: Parsed RutOS section, including errors.

    Output:
        Yields one API service.

    """
    yield Service()


def check_api(section):
    """
    Report whether all requested monitoring data could be collected.

    Input:
        section: Parsed RutOS section, including errors.

    Output:
        Yields a Checkmk result with the collection status.

    """
    errors = section.get('errors', [])
    if errors:
        yield Result(state=State.CRIT, summary='; '.join(str(error) for error in errors))
    else:
        yield Result(state=State.OK, summary='RutOS API collection successful')


check_plugin_teltonika_api = CheckPlugin(name='teltonika_api', sections=['teltonika_rutos'],
    service_name='Teltonika API', discovery_function=discover_api, check_function=check_api)


SYSTEM_FIELDS = {
    'Model': ('device_name', 'model'),
    'Hostname': ('hostname',),
    'Firmware': ('fw_version',),
    'Serial Number': ('serial',),
}


def system_value(item, section):
    """
    Read the system identity value for one service.

    Input:
        item: System identity field selected by discovery.
        section: Parsed RutOS section.

    Output:
        Reported identity value or None when unavailable.

    """
    system = section.get('system')
    if not isinstance(system, dict):
        return None
    for key in SYSTEM_FIELDS.get(item, ()):
        value = system.get(key)
        if value and str(value).strip().lower() not in ('', 'unknown', 'n/a'):
            return value
    return None


def discover_system(section):
    """
    Discover individual system identity services with available data.

    Input:
        section: Parsed RutOS section.

    Output:
        Yields one service per available model, hostname, firmware or serial number.

    """
    for item in SYSTEM_FIELDS:
        if system_value(item, section) is not None:
            yield Service(item=item)


def check_system(item, section):
    """
    Display the system identity value for one service.

    Input:
        item: System identity field selected by discovery.
        section: Parsed RutOS section.

    Output:
        Yields the reported identity or UNKNOWN when the field is unavailable.

    """
    value = system_value(item, section)
    if value is None:
        yield Result(state=State.UNKNOWN, summary=f'{item} unavailable')
    else:
        yield Result(state=State.OK, summary=f'{item}: {value}')


check_plugin_teltonika_identity = CheckPlugin(name='teltonika_identity', sections=['teltonika_rutos'],
    service_name='Teltonika %s', discovery_function=discover_system, check_function=check_system)


def number(value):
    """
    Convert a measurement to a finite numeric value.

    Input:
        value: API number or numeric string.

    Output:
        A finite float or None for missing and invalid measurements.

    """
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return result if math.isfinite(result) else None


MEMORY_FIELDS = {
    'RAM Used': ('ram_percentage', 'ram_used', 'ram_total', 'teltonika_ram_used'),
    'RAM Buffered': (None, 'ram_buffered', 'ram_total', 'teltonika_ram_buffered'),
    'Flash Used': ('flash_percentage', 'flash_used', 'flash_total', 'teltonika_flash_used'),
}


def memory_percentage(item, section):
    """
    Read a reported memory percentage or calculate it from capacity values.

    Input:
        item: RAM or flash measurement selected by discovery.
        section: Parsed RutOS monitoring section.

    Output:
        Memory utilization percentage from zero to 100 or None if unavailable.

    """
    memory = section.get('memory')
    if not isinstance(memory, dict) or item not in MEMORY_FIELDS:
        return None
    percentage_key, used_key, total_key, _ = MEMORY_FIELDS[item]
    percentage = number(memory.get(percentage_key))
    if percentage is not None and 0 <= percentage <= 100:
        return percentage
    used = number(memory.get(used_key))
    total = number(memory.get(total_key))
    if used is not None and total is not None and total > 0 and 0 <= used <= total:
        return used / total * 100
    return None


def discover_memory(section):
    """
    Discover each available RAM and flash measurement.

    Input:
        section: Parsed RutOS monitoring section.

    Output:
        Yields a service for each available memory percentage.

    """
    for item in MEMORY_FIELDS:
        if memory_percentage(item, section) is not None:
            yield Service(item=item)


def check_memory(item, section):
    """
    Display RAM or flash utilization for the selected memory service.

    Input:
        item: RAM or flash measurement selected by discovery.
        section: Parsed RutOS monitoring section.

    Output:
        Yields a percentage result and metric, or UNKNOWN if data is unavailable.

    """
    percentage = memory_percentage(item, section)
    if percentage is None:
        yield Result(state=State.UNKNOWN, summary=f'{item} unavailable')
        return
    yield Result(state=State.OK, summary=f'{item}: {percentage:.2f}%')
    yield Metric(MEMORY_FIELDS[item][3], percentage, boundaries=(0, 100))


check_plugin_teltonika_memory = CheckPlugin(name='teltonika_memory', sections=['teltonika_rutos'],
    service_name='Teltonika %s', discovery_function=discover_memory, check_function=check_memory)


def interface_items(section):
    """
    Index logical interfaces and physical Ethernet ports reported by the device.

    Input:
        section: Parsed RutOS monitoring section.

    Output:
        Interface records keyed by their configured name or stable port identifier.

    """
    interfaces = section.get('interfaces')
    if not isinstance(interfaces, list):
        interfaces = []
    items = {str(interface.get('interface') or interface.get('name')): interface
             for interface in interfaces if isinstance(interface, dict) and (interface.get('interface') or interface.get('name'))}
    ports = section.get('ports')
    if isinstance(ports, list):
        items.update({f"Port {port['id']}": port for port in ports if isinstance(port, dict) and port.get('id')})
    return items


def interface_state(interface):
    """
    Interpret the reported interface link or connection state.

    Input:
        interface: One API interface record.

    Output:
        True for up, False for down, or None for an unrecognized state.

    """
    value = interface.get('up', interface.get('status', interface.get('state')))
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in ('up', 'connected', 'true', '1'):
            return True
        if normalized in ('down', 'disconnected', 'false', '0'):
            return False
    return None


def discover_interfaces(section):
    """
    Discover active non-loopback interfaces.

    Input:
        section: Parsed RutOS monitoring section.

    Output:
        Yields one service per currently active interface.

    """
    for item, interface in interface_items(section).items():
        if item not in ('lo', 'loopback') and interface_state(interface) is True:
            yield Service(item=item)


def check_interface(item, section):
    """
    Monitor interface state, uptime, link characteristics and traffic rates.

    Input:
        item: Configured interface name.
        section: Parsed RutOS monitoring section.

    Output:
        Yields interface status and available uptime, speed, duplex, MTU, rates and utilization metrics.

    """
    interface = interface_items(section).get(item)
    if not interface:
        yield Result(state=State.UNKNOWN, summary='Interface information unavailable')
        return
    state = interface_state(interface)
    if state is None:
        yield Result(state=State.UNKNOWN, summary='Interface state unavailable')
    else:
        yield Result(state=State.OK if state else State.CRIT, summary='Interface up' if state else 'Interface down')
    uptime = number(interface.get('uptime'))
    if state is True and uptime is not None and uptime >= 0:
        yield Result(state=State.OK, summary=f'Connection uptime: {render.timespan(uptime)}')
        yield Metric('teltonika_interface_uptime', uptime, boundaries=(0, None))
    if state is not True:
        return
    speed = number(interface.get('speed'))
    if speed is not None and speed > 0:
        yield Result(state=State.OK, summary=f'Speed: {render.networkbandwidth(speed * 1_000_000 / 8)}')
        yield Metric('teltonika_interface_speed', speed * 1_000_000, boundaries=(0, None))
    duplex = str(interface.get('duplex', '')).strip().lower()
    if duplex in ('true', 'full', 'full-duplex', '1'):
        yield Result(state=State.OK, summary='Duplex: full')
    elif duplex in ('false', 'half', 'half-duplex', '0'):
        yield Result(state=State.OK, summary='Duplex: half')
    mtu = number(interface.get('mtu'))
    if mtu is not None and mtu > 0:
        yield Result(state=State.OK, summary=f'MTU: {int(mtu)} bytes')
    store, timestamp = get_value_store(), time.time()
    for direction, metric_name in (('rx', 'if_in_bps'), ('tx', 'if_out_bps')):
        counter = number(interface.get(f'{direction}_bytes'))
        if counter is None or counter < 0:
            continue
        yield Result(state=State.OK, notice=f'{direction.upper()} total: {render.bytes(counter)}')
        try:
            rate = get_rate(store, f'{item}.{direction}', timestamp, counter, raise_overflow=True)
        except GetRateError:
            continue
        if rate < 0:
            continue
        yield Metric(metric_name, rate * 8, boundaries=(0, None))
        yield Result(state=State.OK, summary=f'{direction.upper()}: {render.networkbandwidth(rate)}')
        if speed is not None and speed > 0:
            utilization = rate * 8 / (speed * 1_000_000) * 100
            yield Result(state=State.OK, summary=f'{direction.upper()} utilization: {utilization:.1f}%')
    for field in ('rx_packets', 'tx_packets', 'rx_errors', 'tx_errors', 'rx_dropped', 'tx_dropped'):
        counter = number(interface.get(field))
        if counter is None or counter < 0:
            continue
        try:
            rate = get_rate(store, f'{item}.{field}', timestamp, counter, raise_overflow=True)
        except GetRateError:
            continue
        if rate >= 0:
            yield Metric(field, rate, boundaries=(0, None))



check_plugin_teltonika_interface = CheckPlugin(name='teltonika_interface', sections=['teltonika_rutos'],
    service_name='Teltonika Interface %s', discovery_function=discover_interfaces, check_function=check_interface)


def modem_items(section):
    """
    Index modems by their stable API identifier.

    Input:
        section: Parsed RutOS monitoring section.

    Output:
        Modem records keyed by identifier or name.

    """
    modems = section.get('modems')
    if not isinstance(modems, list):
        return {}
    return {str(modem.get('id') or modem.get('name') or 'Internal modem'): modem
            for modem in modems if isinstance(modem, dict) and (modem.get('id') or modem.get('name') or len(modems) == 1)}


def discover_modems(section):
    """
    Discover one connection service for each reported modem.

    Input:
        section: Parsed RutOS monitoring section.

    Output:
        Yields connection services keyed by modem identifier.

    """
    for item in modem_items(section):
        yield Service(item=item)


SIGNAL_LEVELS = {'rssi': ('fixed', (-85.0, -100.0)), 'rsrp': ('fixed', (-90.0, -110.0)),
                 'rsrq': ('fixed', (-15.0, -20.0)), 'sinr': ('fixed', (5.0, 0.0))}


def check_modem_connection(item, params, section):
    """
    Check SIM readiness and network registration, optionally requiring mobile data.

    Input:
        item: Modem identifier selected by discovery.
        params: Monitoring mode, either sms or data (default).
        section: Parsed RutOS monitoring section.

    Output:
        Yields one result with modem details or UNKNOWN for unavailable status.

    """
    modem = modem_items(section).get(item)
    if not modem:
        yield Result(state=State.UNKNOWN, summary='Modem information unavailable')
        return

    sms = params.get('mode', 'data') == 'sms'
    sim = str(modem.get('simstate') or 'Unknown').strip()
    registration = str(modem.get('netstate') or 'Unknown').strip()
    operator = modem.get('operator') or modem.get('oper') or 'Unknown'
    connection = str(modem.get('data_conn_state') or modem.get('state') or 'Unknown').strip()
    network = modem.get('conntype') or modem.get('ntype') or 'Unknown'
    address = modem.get('ipaddr') or modem.get('ip_address') or 'N/A'
    summary = f'SIM: {sim}, Operator: {operator}, Registration: {registration}'
    if not sms:
        summary += f', Data connection: {connection}'
    details = '\n'.join((
        f"Monitoring mode: {'SMS gateway' if sms else 'Mobile data'}",
        f"SIM slot: {modem.get('active_sim', 'N/A')}",
        f'Network type: {network}', f'Data connection: {connection}', f'Mobile IP address: {address}',
    ))

    card = sim.lower()
    reg = registration.lower()
    if card in ('absent', 'not inserted', 'not present', 'missing', 'no sim', 'sim not inserted', 'removed', 'blocked', 'locked',
                'sim locked', 'pin locked', 'puk locked', 'pin required', 'puk required', 'sim pin', 'sim puk', 'sim pin required', 'sim puk required'):
        state = State.CRIT
    elif 'searching' in reg and 'not searching' not in reg:
        state = State.WARN
    elif reg.startswith(('not registered', 'unregistered', 'registration denied', 'denied', 'no service')):
        state = State.CRIT
    elif card not in ('inserted', 'ready', 'sim ready') or reg.split(',')[0].strip() != 'registered':
        state = State.UNKNOWN
    elif sms or connection.lower() == 'connected':
        state = State.OK
    elif connection.lower() == 'disconnected':
        state = State.WARN
    else:
        state = State.UNKNOWN
    yield Result(state=state, summary=summary, details=details)


def modem_sensors(modem):
    """
    Extract registration, operator, network, band and numeric modem measurements.

    Input:
        modem: Modem status and measurement record from RutOS.

    Output:
        Yields sensor titles, reported values and optional metric keys.

    """
    context = (
        ('Network registration', modem.get('netstate')),
        ('Operator', modem.get('operator') or modem.get('oper')),
        ('Network', modem.get('conntype') or modem.get('ntype')),
        ('Band', modem.get('band')),
    )
    for title, value in context:
        if value is not None and str(value).strip() and (title != 'Network registration' or isinstance(value, str)):
            yield title, value, None
    for key in SIGNAL_LEVELS:
        value = number(modem.get(key))
        if key == 'rssi' and value is None:
            value = number(modem.get('signal'))
        if value is not None:
            yield key.upper(), value, key
    temperature = number(modem.get('temperature'))
    if temperature is not None:
        yield 'Temperature', temperature, 'modem_temperature'


def discover_modem_sensors(section):
    """
    Discover each available measurement or subscriber field for every modem.

    Input:
        section: Parsed RutOS monitoring section.

    Output:
        Yields one service per modem and available sensor.

    """
    for modem_id, modem in modem_items(section).items():
        for title, _, _ in modem_sensors(modem):
            yield Service(item=f'{modem_id} {title}')


def check_modem_sensor(item, params, section):
    """
    Report one modem sensor with its individual state and metric.

    Input:
        item: Modem identifier and sensor title selected by discovery.
        params: Configured lower signal thresholds.
        section: Parsed RutOS monitoring section.

    Output:
        Yields the selected subscriber information or numeric measurement,
        including its metric, or UNKNOWN when unavailable.

    """
    for modem_id, modem in modem_items(section).items():
        for title, value, key in modem_sensors(modem):
            if item != f'{modem_id} {title}':
                continue
            if key in SIGNAL_LEVELS:
                unit = 'dBm' if key in ('rssi', 'rsrp') else 'dB'
                yield from check_levels(value, levels_lower=params.get(key, SIGNAL_LEVELS[key]),
                    metric_name=f'teltonika_{key}', label=title, render_func=lambda measurement: f'{measurement:.1f} {unit}')
            elif key == 'modem_temperature':
                yield Result(state=State.OK, summary=f'Modem temperature: {value:.1f} °C')
                yield Metric('teltonika_modem_temperature', value)
            else:
                state = State.WARN if title == 'Network registration' and not value.strip().lower().startswith('registered') else State.OK
                yield Result(state=state, summary=f'{title}: {value}')
            return
    yield Result(state=State.UNKNOWN, summary='Modem sensor unavailable')


check_plugin_teltonika_modem_connection = CheckPlugin(
    name='teltonika_modem_connection', sections=['teltonika_rutos'],
    service_name='Teltonika Modem %s connection', discovery_function=discover_modems,
    check_function=check_modem_connection, check_ruleset_name='teltonika_modem_connection',
    check_default_parameters={'mode': 'data'})

check_plugin_teltonika_modem_sensor = CheckPlugin(name='teltonika_modem_sensor', sections=['teltonika_rutos'],
    service_name='Teltonika Modem %s', discovery_function=discover_modem_sensors, check_function=check_modem_sensor,
    check_ruleset_name='teltonika_modem', check_default_parameters=SIGNAL_LEVELS)


SMS_FIELDS = {'Messages': 'stored', 'Storage': 'storage', 'Statistics': 'delivery'}


def discover_sms(section):
    """
    Discover the available SMS monitoring services.

    Input:
        section: Parsed RutOS monitoring section.

    Output:
        Yields individual services for available message, storage and statistics data.

    """
    sms = section.get('sms', {})
    if isinstance(sms, dict):
        for item, key in SMS_FIELDS.items():
            if sms.get(key) is not None:
                yield Service(item=item)


def check_sms(item, section):
    """
    Report saved SMS counts, storage utilization or logged send outcomes.

    Input:
        item: SMS service selected by discovery.
        section: Parsed RutOS monitoring section.

    Output:
        Yields SMS status and metrics for the selected service or UNKNOWN
        when the corresponding data is unavailable.

    """
    sms = section.get('sms', {})
    value = sms.get(SMS_FIELDS.get(item)) if isinstance(sms, dict) else None
    if item == 'Messages':
        stored = number(value)
        if stored is not None and stored >= 0:
            yield Result(state=State.OK, summary=f'Stored received SMS: {int(stored)}')
            yield Metric('teltonika_sms_stored', stored, boundaries=(0, None))
            return
    elif item == 'Storage' and isinstance(value, dict):
        used, free = number(value.get('used')), number(value.get('free'))
        if used is not None and free is not None and used >= 0 and free >= 0 and used + free > 0:
            total = used + free
            percent = used / total * 100
            yield Result(state=State.CRIT if free == 0 else State.OK,
                         summary=f'Used: {int(used)}/{int(total)} ({percent:.1f}%), Free: {int(free)}')
            yield Metric('teltonika_sms_storage_used', used, boundaries=(0, None))
            yield Metric('teltonika_sms_storage_free', free, boundaries=(0, None))
            yield Metric('teltonika_sms_storage_usage', percent, boundaries=(0, 100))
            return
    elif item == 'Statistics' and isinstance(value, dict):
        sent, failed = number(value.get('sent')), number(value.get('failed'))
        if sent is not None and failed is not None and sent >= 0 and failed >= 0:
            source = value.get('source', 'log')
            yield Result(state=State.OK, summary=f'Logged sends ({source}): {int(sent)} successful, {int(failed)} failed')
            last_success = value.get('last_success')
            if last_success:
                yield Result(state=State.OK, summary=f'Last successful send: {last_success}')
            else:
                yield Result(state=State.OK, summary='Last successful send unavailable in returned log')
            yield Metric('teltonika_sms_sent', sent, boundaries=(0, None))
            yield Metric('teltonika_sms_failed', failed, boundaries=(0, None))
            return
    yield Result(state=State.UNKNOWN, summary='SMS monitoring data unavailable')


check_plugin_teltonika_sms = CheckPlugin(name='teltonika_sms', sections=['teltonika_rutos'],
    service_name='Teltonika SMS %s', discovery_function=discover_sms, check_function=check_sms)
