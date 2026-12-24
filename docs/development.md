# Development, tests and releases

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
The build creates `checkmk_teltonika-1.0.0.mkp` and `notification_teltonika-1.0.0.mkp`. Use
`--version MAJOR.MINOR.PATCH` to select a shared version for both packages.

The package test compares both MKPs with `tests/expected_package.json`.
When adding, renaming or removing packaged files, review the file list and
update the expected paths and executables in the same change.

The package tests build both archives twice, compare their bytes and verify
that the installation paths are disjoint. Each package includes its own license.

## CI and releases

`.github/workflows/ci.yml` runs on pull requests and pushes to `main`.
Changes limited to Markdown files (`**/*.md`) and documentation paths
(`**/docs/**`) skip the workflow. CI runs lint checks and offline tests,
builds both MKPs and uploads them together as an artifact.

CI checks that the README and builder declare the same release version.
Both MKPs must exist and contain data. After a successful push build on
`main`, the release job downloads that exact artifact and publishes both
files under one version tag. A rerun can replace assets for the same commit.
If the tag already points to a different commit, publication stops.

## Lint checks

Run the workflow commands from the project root with the virtual environment
active. Ruff checks Python files and the extensionless script pattern shown
below. yamllint checks YAML files.

```sh
python3 -m pip install ruff==0.17.4 yamllint==1.38.0
python3 -m ruff check --isolated --target-version py311 --select E4,E7,E9,F --config 'extend-include = ["plugins/sms_teltonika", "**/libexec/agent_*"]' .
yamllint -d '{extends: default, ignore: [".git/", ".venv/", ".ansible/", "dist/"]}' .
```
