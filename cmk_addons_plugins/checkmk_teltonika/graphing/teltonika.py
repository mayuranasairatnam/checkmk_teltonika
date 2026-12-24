"""
Graphing definitions for RutOS memory, interfaces, cellular signal and SMS.
"""

from cmk.graphing.v1 import Title
from cmk.graphing.v1.graphs import Graph
from cmk.graphing.v1.metrics import Color, DecimalNotation, Metric, TimeNotation, Unit


DBM = Unit(DecimalNotation('dBm'))
DB = Unit(DecimalNotation('dB'))

metric_teltonika_interface_uptime = Metric(name='teltonika_interface_uptime', title=Title('Interface uptime'),
    unit=Unit(TimeNotation()), color=Color.GREEN)
metric_teltonika_interface_speed = Metric(name='teltonika_interface_speed', title=Title('Interface speed'),
    unit=Unit(DecimalNotation('bit/s')), color=Color.BLUE)
metric_teltonika_rssi = Metric(name='teltonika_rssi', title=Title('RSSI'), unit=DBM, color=Color.BLUE)
metric_teltonika_rsrp = Metric(name='teltonika_rsrp', title=Title('RSRP'), unit=DBM, color=Color.GREEN)
metric_teltonika_rsrq = Metric(name='teltonika_rsrq', title=Title('RSRQ'), unit=DB, color=Color.PURPLE)
metric_teltonika_sinr = Metric(name='teltonika_sinr', title=Title('SINR'), unit=DB, color=Color.ORANGE)
metric_teltonika_modem_temperature = Metric(name='teltonika_modem_temperature', title=Title('Modem temperature'),
    unit=Unit(DecimalNotation('°C')), color=Color.RED)

graph_teltonika_signal_power = Graph(name='teltonika_signal_power', title=Title('Mobile signal power'),
                                   simple_lines=['teltonika_rssi', 'teltonika_rsrp'])
graph_teltonika_signal_quality = Graph(name='teltonika_signal_quality', title=Title('Mobile signal quality'),
                                     simple_lines=['teltonika_rsrq', 'teltonika_sinr'])


metric_teltonika_sms_stored = Metric(name='teltonika_sms_stored', title=Title('Stored received SMS'),
    unit=Unit(DecimalNotation('')), color=Color.BLUE)
metric_teltonika_sms_storage_used = Metric(name='teltonika_sms_storage_used', title=Title('Occupied SMS slots'),
    unit=Unit(DecimalNotation('')), color=Color.ORANGE)
metric_teltonika_sms_storage_free = Metric(name='teltonika_sms_storage_free', title=Title('Free SMS slots'),
    unit=Unit(DecimalNotation('')), color=Color.GREEN)
metric_teltonika_sms_storage_usage = Metric(name='teltonika_sms_storage_usage', title=Title('SMS storage utilization'),
    unit=Unit(DecimalNotation('%')), color=Color.BLUE)
metric_teltonika_sms_sent = Metric(name='teltonika_sms_sent', title=Title('Successful sends in returned log'),
    unit=Unit(DecimalNotation('')), color=Color.GREEN)
metric_teltonika_sms_failed = Metric(name='teltonika_sms_failed', title=Title('Failed sends in returned log'),
    unit=Unit(DecimalNotation('')), color=Color.RED)

graph_teltonika_sms_storage = Graph(name='teltonika_sms_storage', title=Title('SMS storage'),
    simple_lines=['teltonika_sms_storage_used', 'teltonika_sms_storage_free'])
graph_teltonika_sms_statistics = Graph(name='teltonika_sms_statistics', title=Title('Logged SMS sends'),
    simple_lines=['teltonika_sms_sent', 'teltonika_sms_failed'])


metric_teltonika_ram_used = Metric(name='teltonika_ram_used', title=Title('RAM used'),
    unit=Unit(DecimalNotation('%')), color=Color.BLUE)
metric_teltonika_ram_buffered = Metric(name='teltonika_ram_buffered', title=Title('RAM buffered'),
    unit=Unit(DecimalNotation('%')), color=Color.PURPLE)
metric_teltonika_flash_used = Metric(name='teltonika_flash_used', title=Title('Flash used'),
    unit=Unit(DecimalNotation('%')), color=Color.ORANGE)
