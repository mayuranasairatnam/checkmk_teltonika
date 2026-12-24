"""
Checkmk notification parameter forms for Teltonika SMS.
"""
from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import SingleChoice, SingleChoiceElement, DefaultValue, DictElement, Dictionary, Password, String
from cmk.rulesets.v1.rule_specs import NotificationParameters, Topic


def normalize_sms_parameters(value):
    """
    Translate stored TLS flags before Checkmk renders the SMS parameters.

    Input:
        value: Stored notification settings supplied by Checkmk.

    Output:
        Settings with the current TLS choice. An explicit choice takes precedence.
        Only a boolean true flag disables verification. Other values pass through
        unchanged when no previous flag is present.

    """
    if not isinstance(value, dict) or 'skip_tls_verify' not in value:
        return value
    settings = value.copy()
    skip = settings.pop('skip_tls_verify')
    settings.setdefault('tls', 'skip' if skip is True else 'verify')
    return settings


def teltonika_form():
    """
    Configure RutOS API access, modem ID and TLS settings.

    Input:
        None.

    Output:
        Notification form that normalizes stored TLS flags and requires API credentials and a modem ID.

    """
    return Dictionary(title=Title('Teltonika SMS parameters'), migrate=normalize_sms_parameters, elements={
        'modem': DictElement(required=True, parameter_form=String(title=Title('Modem ID'),
            help_text=Help('Use the modem ID from /api/modems/status, for example 3-1.'))),
        'url': DictElement(parameter_form=String(title=Title('Gateway URL'),
            help_text=Help('HTTPS origin of the Teltonika gateway.')), required=True),
        'username': DictElement(parameter_form=String(title=Title('Username')), required=True),
        'password': DictElement(parameter_form=Password(title=Title('Password')), required=True),
        "tls": DictElement(parameter_form=SingleChoice(
            title=Title("TLS certificate verification"),
            elements=[
                SingleChoiceElement(name="verify", title=Title("Verify certificate")),
                SingleChoiceElement(name="skip", title=Title("Skip certificate verification")),
            ],
            prefill=DefaultValue("verify"),
        )),
    })


rule_spec_sms_teltonika = NotificationParameters(name='sms_teltonika', title=Title('SMS via Teltonika RutOS'),
                                                   topic=Topic.NOTIFICATIONS, parameter_form=teltonika_form)
