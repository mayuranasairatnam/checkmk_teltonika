"""
Mobile connection monitoring and signal thresholds for RutOS.
"""

from cmk.rulesets.v1 import Title
from cmk.rulesets.v1.form_specs import DefaultValue, DictElement, Dictionary, Float, LevelDirection, SimpleLevels, SingleChoice, SingleChoiceElement
from cmk.rulesets.v1.rule_specs import CheckParameters, HostAndItemCondition, Topic


def modem_form():
    """
    Configure lower thresholds for mobile signal measurements.

    Input:
        None.

    Output:
        Checkmk dictionary form for RSSI, RSRP, RSRQ and SINR.

    """
    return Dictionary(elements={
        key: DictElement(required=True, parameter_form=SimpleLevels[float](
            title=Title(key.upper()), form_spec_template=Float(unit_symbol=unit),
            level_direction=LevelDirection.LOWER, prefill_fixed_levels=DefaultValue(levels),
        )) for key, unit, levels in (('rssi', 'dBm', (-85.0, -100.0)), ('rsrp', 'dBm', (-90.0, -110.0)),
                                       ('rsrq', 'dB', (-15.0, -20.0)), ('sinr', 'dB', (5.0, 0.0)))
    })


rule_spec_teltonika_modem = CheckParameters(name='teltonika_modem', title=Title('Teltonika mobile signal'),
    topic=Topic.NETWORKING, parameter_form=modem_form, condition=HostAndItemCondition(item_title=Title('Modem sensor item (for example, 1-1 RSSI)')))


def connection_form():
    """
    Select which modem functions must be available.

    Input:
        None.

    Output:
        Checkmk form for SMS gateway or mobile data monitoring.

    """
    return Dictionary(elements={
        'mode': DictElement(required=True, parameter_form=SingleChoice(
            title=Title('Modem connection mode'), prefill=DefaultValue('data'),
            elements=[
                SingleChoiceElement(name='data', title=Title('Mobile data')),
                SingleChoiceElement(name='sms', title=Title('SMS gateway')),
            ])),
    })


rule_spec_teltonika_modem_connection = CheckParameters(
    name='teltonika_modem_connection', title=Title('Teltonika modem connection'),
    topic=Topic.NETWORKING, parameter_form=connection_form,
    condition=HostAndItemCondition(item_title=Title('Modem ID (for example, 3-1)')))
