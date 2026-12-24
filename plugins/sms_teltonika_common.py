"""
Checkmk notification handling for the Teltonika SMS gateway.
"""
from http.client import HTTPException
import os
import re
import ssl
import sys
from urllib.error import HTTPError, URLError
from urllib.request import HTTPSHandler, HTTPRedirectHandler, Request, build_opener


class NotificationError(Exception):
    """
    Notification failure carrying the Checkmk exit status.

    Input:
        message: Safe diagnostic message.
        code: Checkmk exit code for the failure.

    Output:
        NotificationError instance.

    """
    def __init__(self, message, code=2):
        """
        Initialize the diagnostic message and Checkmk exit code.

        Input:
            message: Safe diagnostic message.
            code: Checkmk exit code for the failure.

        Output:
            None; initializes the exception.

        """
        super().__init__(message)
        self.code = code


class NoRedirect(HTTPRedirectHandler):
    """
    HTTP redirect handler that prevents forwarding credentials.

    Input:
        Constructor arguments supported by the base class.

    Output:
        NoRedirect handler.

    """
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        """
        Decline an HTTP redirect.

        Input:
            req: Original request.
            fp: Response stream.
            code: HTTP status code.
            msg: HTTP status text.
            headers: Response headers.
            newurl: Proposed redirect target.

        Output:
            None; no redirected request is created.

        """
        return None


def secret(name):
    """
    Resolve a Checkmk password form value from notification environment variables.

    Input:
        name: Parameter name declared in the notification ruleset.

    Output:
        Password value; raises NotificationError if resolution fails.

    """
    prefix = 'NOTIFY_PARAMETER_' + name.upper()
    if os.environ.get(prefix + '_1') != 'cmk_postprocessed':
        raise NotificationError(f'Missing secret configuration: {name}')
    kind = os.environ.get(prefix + '_2')
    if kind == 'explicit_password':
        value = os.environ.get(prefix + '_3_2')
    elif kind == 'stored_password':
        identifier = os.environ.get(prefix + '_3_1')
        if not identifier:
            raise NotificationError(f'Missing password store entry: {name}')
        try:
            from cmk.notification_plugins import utils
            value = utils.retrieve_from_passwordstore('store ' + identifier)
        except Exception:
            raise NotificationError(f'Cannot read password store entry: {name}') from None
    else:
        raise NotificationError(f'Invalid secret configuration: {name}')
    if not isinstance(value, str) or not value:
        raise NotificationError(f'Empty secret configuration: {name}')
    return value


def configuration(provider):
    """
    Read provider parameters from Checkmk notification environment variables.

    Input:
        provider: Notification method identifier.

    Output:
        RutOS API credentials, URL, modem ID and TLS verification setting.

    """
    fields = {
        'sms_teltonika': ('url', 'username', 'tls', 'modem'),
    }
    if provider not in fields:
        raise NotificationError('Unknown SMS provider')
    result = {field: os.environ.get('NOTIFY_PARAMETER_' + field.upper(), '')
              for field in fields[provider]}
    result['tls'] = result['tls'] or 'verify'
    result['password'] = secret('password')
    return result


def required(config, key):
    """
    Retrieve a required non-empty configuration value.

    Input:
        config: Provider configuration dictionary.
        key: Name of the required setting.

    Output:
        Trimmed string; raises NotificationError when the value is missing.

    """
    value = config.get(key)
    if not isinstance(value, str) or not value.strip():
        raise NotificationError(f'Missing configuration value: {key}')
    return value.strip()


def notification():
    """
    Build an SMS and retrieve the recipient from the Checkmk contact.

    Input:
        Checkmk NOTIFY_ environment variables.

    Output:
        Tuple containing the recipient number and message text.

    """
    recipient = os.environ.get('NOTIFY_CONTACTPAGER', '').strip()
    if not re.fullmatch(r'\+?[1-9][0-9]{1,14}', recipient):
        raise NotificationError('Contact pager must contain an international phone number')
    host = os.environ.get('NOTIFY_HOSTNAME', 'unknown host')
    event = os.environ.get('NOTIFY_NOTIFICATIONTYPE', 'UNKNOWN')
    if os.environ.get('NOTIFY_WHAT') == 'SERVICE':
        subject = os.environ.get('NOTIFY_SERVICEDESC', 'unknown service')
        state = os.environ.get('NOTIFY_SERVICESTATE', 'UNKNOWN')
        detail = os.environ.get('NOTIFY_SERVICEOUTPUT', '')
        msg = f'Checkmk {event}: {host} / {subject} {state}: {detail}'
    else:
        state = os.environ.get('NOTIFY_HOSTSTATE', 'UNKNOWN')
        detail = os.environ.get('NOTIFY_HOSTOUTPUT', '')
        msg = f'Checkmk {event}: {host} {state}: {detail}'
    return recipient, ' '.join(msg.split())[:600]


def request(url, data, headers=None, verify_tls=True):
    """
    Send a POST request without following redirects.

    Input:
        url: Provider endpoint.
        data: Request body as bytes.
        headers: Optional HTTP headers.
        verify_tls: Whether to verify the server certificate and hostname.

    Output:
        Tuple containing the HTTP status and response body; raises
        NotificationError on network errors, incomplete reads or HTTP failure.

    """
    req = Request(url, data=data, headers=headers or {}, method='POST')
    try:
        context = ssl.create_default_context()
        if not verify_tls:
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
        with build_opener(NoRedirect(), HTTPSHandler(context=context)).open(req, timeout=20) as response:
            body = response.read(65537)
            if len(body) > 65536:
                raise NotificationError('Gateway response is too large')
            return response.status, body
    except HTTPError as exc:
        code = 1 if exc.code in (408, 429) or exc.code >= 500 else 2
        raise NotificationError(f'Gateway returned HTTP {exc.code}', code) from None
    except (URLError, OSError, HTTPException):
        raise NotificationError('Gateway connection failed', 1) from None


def run(send, provider):
    """
    Run a provider function and translate errors into Checkmk exit codes.

    Input:
        send: Provider function accepting configuration, recipient and message.

    Output:
        Checkmk exit code; writes a safe status message to standard output.

    """
    try:
        config = configuration(provider)
        recipient, message = notification()
        send(config, recipient, message)
    except NotificationError as exc:
        print(str(exc))
        return exc.code
    print('SMS request accepted by gateway')
    return 0


def main(send, provider):
    """
    Execute a notification method and exit with its Checkmk status.

    Input:
        send: Provider function accepting configuration, recipient and message.

    Output:
        None; exits the process with the notification status.

    """
    sys.exit(run(send, provider))
