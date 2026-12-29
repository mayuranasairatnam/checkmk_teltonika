# Development, tests and releases

[← README](../README.md) · [Installation](installation.md) · [Authentication](authentication.md) · [Monitoring](monitoring.md)

## Source layout, tests and reproducible package build

| Path | Contents |
| --- | --- |
| `plugins/` | Notification script and shared notification handling |
| `cmk_addons_plugins/notification_teltonika/rulesets/` | Checkmk notification parameter form |
| `cmk_addons_plugins/checkmk_teltonika/rulesets/` | Special agent and monitoring rules |
| `cmk_addons_plugins/checkmk_teltonika/libexec/` | RutOS monitoring special agent |
| `cmk_addons_plugins/checkmk_teltonika/agent_based/` | API, system, memory, interface, modem and SMS checks |
| `cmk_addons_plugins/checkmk_teltonika/server_side_calls/` | Checkmk special-agent command with password store reference |
| `cmk_addons_plugins/checkmk_teltonika/graphing/` | Monitoring metric and graph definitions |
| `tests/` | Offline monitoring, notification and TLS tests |

Run these commands from the project root using Python 3.12 to match CI.
Create a virtual environment once and activate it in each new shell.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -B -m unittest discover -s tests
python3 -B build_mkp.py
```

The tests use simulated API and gateway responses without sending SMS messages.
The build creates `checkmk_teltonika-1.0.1.mkp` and `notification_teltonika-1.0.0.mkp`. Use
`--version MAJOR.MINOR.PATCH` to override both versions or add `--notification-version` to override SMS separately.

The package test compares both MKPs with `tests/expected_package.json`.
When adding, renaming or removing packaged files, review the file list and
update the expected paths and executables in the same change.

The package tests build both archives twice, compare their bytes and verify
that the installation paths are disjoint. Each package includes its own license.

## Check the installed package

For the monitoring package, follow the checks below. For SMS delivery, use the [notification test](installation.md#discover-and-check-services).

As the Checkmk site user, replace `HOST` with the configured host name.
Use `cmk -D HOST` to check the data source and `cmk -d HOST` to inspect the agent output.
After service discovery, run `cmk -nv HOST` and compare the results with the
[monitoring guide](monitoring.md). Keep the agent output private.

## CI and releases

`.github/workflows/ci.yml` runs on pull requests and pushes to `main`.
Changes limited to Markdown files (`**/*.md`) and documentation paths
(`**/docs/**`) skip the workflow. CI runs lint checks and offline tests,
builds both MKPs and uploads them together as an artifact.

Update only the changed package’s version in the README and build_mkp.py.
Update its download link to use the new package tag and filename.
CI verifies both versions and publishes each new MKP under its own
`<package>-v<version>` tag on main. CI skips existing assets. The published monitoring 1.0.0
predates the Perf-O-Meters in the current source tree.

## Lint checks

Run the workflow commands from the project root with the virtual environment
active. Ruff checks Python files and the extensionless script pattern shown
below. yamllint checks YAML files.

```sh
python3 -m pip install ruff==0.17.4 yamllint==1.38.0
python3 -m ruff check --isolated --target-version py311 --select E4,E7,E9,F --config 'extend-include = ["plugins/sms_teltonika", "**/libexec/agent_*"]' .
yamllint -d '{extends: default, ignore: [".git/", ".venv/", ".ansible/", "dist/"]}' .
```
