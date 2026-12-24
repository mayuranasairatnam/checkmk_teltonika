"""
RutOS monitoring configuration form.
"""

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue, DictElement, Dictionary, Integer, Password, SingleChoice, SingleChoiceElement,
    String, migrate_to_password, validators,
)
from cmk.rulesets.v1.rule_specs import SpecialAgent, Topic


def parameter_form():
    """
    Configure the credentials and HTTPS connection for RutOS monitoring.

    Input:
        None.

    Output:
        Checkmk dictionary form for the Teltonika special agent.

    """
    return Dictionary(elements={
        'user': DictElement(required=True, parameter_form=String(
            title=Title('Username'), custom_validate=(validators.LengthInRange(min_value=1),))),
        'password': DictElement(required=True, parameter_form=Password(
            title=Title('Password'), migrate=migrate_to_password)),
        'port': DictElement(parameter_form=Integer(title=Title('HTTPS port'), prefill=DefaultValue(443),
                                                 custom_validate=(validators.NetworkPort(),))),
        'timeout': DictElement(parameter_form=Integer(title=Title('Request timeout'), unit_symbol='seconds',
            prefill=DefaultValue(30), custom_validate=(validators.NumberInRange(min_value=1, max_value=300),))),
        'tls': DictElement(parameter_form=SingleChoice(title=Title('TLS certificate verification'),
            help_text=Help('Use a trusted certificate for the device whenever possible.'),
            prefill=DefaultValue('verify'), elements=[
                SingleChoiceElement(name='verify', title=Title('Verify certificate')),
                SingleChoiceElement(name='skip', title=Title('Skip certificate verification')),
            ])),
    })


rule_spec_teltonika = SpecialAgent(name='teltonika', title=Title('Teltonika RutOS'),
                                 topic=Topic.NETWORKING, parameter_form=parameter_form)
