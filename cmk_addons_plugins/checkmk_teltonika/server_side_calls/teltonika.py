"""
Build Checkmk special-agent commands for RutOS monitoring.
"""

from cmk.server_side_calls.v1 import Secret, SpecialAgentCommand, SpecialAgentConfig, noop_parser


def commands(params, host_config):
    """
    Build the RutOS special-agent command with an opaque password reference.

    Input:
        params: Saved monitoring rule parameters.
        host_config: Checkmk host configuration.

    Output:
        Yields a special-agent command using the configured host and credentials.

    """
    password = params['password']
    if not isinstance(password, Secret):
        raise TypeError('Expected a Checkmk Secret for the RutOS password')
    address = host_config.primary_ip_config.address or host_config.name
    arguments = ['--address', address, '--user', params['user'], '--password-id', password,
                 '--port', str(params.get('port', 443)), '--timeout', str(params.get('timeout', 30))]
    if params.get('tls', 'verify') == 'skip':
        arguments.append('--no-cert-check')
    yield SpecialAgentCommand(command_arguments=arguments)


special_agent_teltonika = SpecialAgentConfig(name='teltonika', parameter_parser=noop_parser, commands_function=commands)
