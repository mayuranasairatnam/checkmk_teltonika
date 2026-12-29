#!/usr/bin/env python3
"""
Build two deterministic native MKPs for Checkmk 2.4 and 2.5 using the Python standard library.
"""
import argparse
import gzip
import io
import json
from pathlib import Path
import pprint
import re
import tarfile

ROOT = Path(__file__).resolve().parent
MONITORING_VERSION = '1.0.1'
NOTIFICATION_VERSION = '1.0.0'
DOWNLOAD_URL = 'https://github.com/mayuranasairatnam/checkmk_teltonika/releases'
MONITORING = 'checkmk_teltonika'
NOTIFICATION = 'notification_teltonika'
EXECUTABLE = 'sms_teltonika'
MONITORING_AGENT = f'{MONITORING}/libexec/agent_teltonika'


def package_version(value):
    """
    Validate a semantic version for package metadata and filenames.

    Input:
        value: Candidate version in MAJOR.MINOR.PATCH format.

    Output:
        Validated version string. Raises an argument error for invalid input.

    """
    if not re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', value):
        raise argparse.ArgumentTypeError('Expected a version such as 1.0.0')
    return value


def entry(archive, name, data, executable=False):
    """
    Add a deterministic file member to the MKP archive.

    Input:
        archive: Open tar archive receiving the new member.
        name: Name assigned to the object being created.
        data: File contents as bytes.
        executable: Whether to store executable permissions on the archive member.

    Output:
        None; writes the data to the archive with fixed metadata.

    """
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = 0o755 if executable else 0o644
    info.mtime = 0
    archive.addfile(info, io.BytesIO(data))


def build(version=None, notification_version=None):
    """
    Build independent RutOS monitoring and SMS notification packages.

    Input:
        version: Optional monitoring version override, also used for notifications by default.
        notification_version: Optional independent notification version override.

    Output:
        Tuple of monitoring and notification MKP paths in build order.

    """
    if notification_version is None:
        notification_version = NOTIFICATION_VERSION if version is None else version
    version = package_version(MONITORING_VERSION if version is None else version)
    notification_version = package_version(notification_version)
    monitoring = build_package(
        version, MONITORING, 'Teltonika RutOS Monitoring',
        'Monitor RutOS devices, interfaces, modems and SMS statistics via the Web API.',
        ('agent_based/teltonika.py', 'graphing/teltonika.py', 'libexec/agent_teltonika',
         'rulesets/check_parameters.py', 'rulesets/special_agent.py', 'server_side_calls/teltonika.py'))
    notification = build_package(
        notification_version, NOTIFICATION, 'Teltonika SMS Notifications',
        'Send Checkmk host and service notifications through a RutOS SMS gateway.',
        ('rulesets/notifications.py',), ('sms_teltonika_common.py', EXECUTABLE))
    return monitoring, notification


def build_package(version, package, title, description, plugins, scripts=()):
    """
    Write one deterministic MKP with its own plugin directory and license.

    Input:
        version: Validated release version.
        package: MKP name and plugin directory.
        title: Display name in Checkmk.
        description: Package summary.
        plugins: Source paths relative to the plugin directory.
        scripts: Notification files installed in the notifications directory.

    Output:
        Path to the generated MKP. Prints the path after writing the archive.

    """
    folder = ROOT / 'cmk_addons_plugins' / package
    groups = {'cmk_addons_plugins': {
        f'{package}/LICENSE': ROOT / 'LICENSE',
        **{f'{package}/{path}': folder / path for path in plugins},
    }}
    if scripts:
        groups['notifications'] = {name: ROOT / 'plugins' / name for name in scripts}
    metadata = {
        'name': package, 'title': title, 'version': version,
        'author': 'Mayuran Asairatnam',
        'description': description,
        'download_url': DOWNLOAD_URL, 'version.min_required': '2.4.0', 'version.packaged': '2.4.0',
        'version.usable_until': '2.5.99',
        'num_files': sum(len(files) for files in groups.values()),
        'files': {group: list(files) for group, files in groups.items()},
    }
    output = ROOT / f'{package}-{version}.mkp'
    with output.open('wb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode='w', format=tarfile.USTAR_FORMAT) as archive:
            entry(archive, 'info', (pprint.pformat(metadata, sort_dicts=True) + '\n').encode())
            entry(archive, 'info.json', (json.dumps(metadata, indent=2, sort_keys=True) + '\n').encode())
            for group, files in groups.items():
                inner = io.BytesIO()
                with tarfile.open(fileobj=inner, mode='w', format=tarfile.USTAR_FORMAT) as content:
                    for name, path in files.items():
                        entry(content, name, path.read_bytes(), name in (EXECUTABLE, MONITORING_AGENT))
                entry(archive, f'{group}.tar', inner.getvalue())
    print(output)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', type=package_version)
    parser.add_argument('--notification-version', type=package_version)
    args = parser.parse_args()
    build(args.version, args.notification_version)
