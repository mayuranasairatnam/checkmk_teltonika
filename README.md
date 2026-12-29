# API-based Checkmk Plugins for Teltonika RutOS Monitoring and SMS Notifications

[<img src="docs/assets/octicons/download-16.svg" width="16" height="16" alt=""> Download MKPs](https://github.com/mayuranasairatnam/checkmk_teltonika/releases) · [<img src="docs/assets/octicons/book-16.svg" width="16" height="16" alt=""> Installation](#installation)

[<img src="docs/assets/octicons/bug-16.svg" width="16" height="16" alt=""> Report a Bug](https://github.com/mayuranasairatnam/checkmk_teltonika/issues/new?title=Bug%3A%20) · [<img src="docs/assets/octicons/light-bulb-16.svg" width="16" height="16" alt=""> Request a Feature](https://github.com/mayuranasairatnam/checkmk_teltonika/issues/new?title=Feature%3A%20) · [<img src="docs/assets/octicons/git-pull-request-16.svg" width="16" height="16" alt=""> Contribute](CONTRIBUTING.md)

---

Author: **Mayuran Asairatnam** · [Monitoring: **1.0.1**](https://github.com/mayuranasairatnam/checkmk_teltonika/releases/download/checkmk_teltonika-v1.0.1/checkmk_teltonika-1.0.1.mkp) · [Notification: **1.0.0**](https://github.com/mayuranasairatnam/checkmk_teltonika/releases/download/notification_teltonika-v1.0.0/notification_teltonika-1.0.0.mkp)

Monitor Teltonika RutOS devices with a native Checkmk special agent.
The agent runs on the Checkmk server and queries the RutOS Web API over HTTPS.

## Monitoring scope

Install either package independently or use both on the same Checkmk site.

| Package | Purpose |
| --- | --- |
| `checkmk_teltonika` | Monitor devices, interfaces, modems and SMS statistics through the RutOS Web API. |
| `notification_teltonika` | Send Checkmk host and service alerts through a RutOS SMS gateway. |

For SMS-only devices, set **Teltonika modem connection** to **SMS gateway** in Setup. The default **Mobile data** mode also checks the data session. See [modem connection modes](docs/monitoring.md#modem-connection-mode).

| Service | Monitoring data |
| --- | --- |
| Teltonika API | Login and collection health |
| Teltonika Model | Device model |
| Teltonika Hostname | Device hostname |
| Teltonika Firmware | Firmware version |
| Teltonika Serial Number | Device serial number |
| Teltonika RAM Used | RAM utilization (%) |
| Teltonika RAM Buffered | Buffered RAM (%) |
| Teltonika Flash Used | Flash utilization (%) |
| Teltonika Interface &lt;NAME&gt; | Operational status, readable connection uptime, RX/TX rates, link speed, duplex and MTU when available |
| Teltonika Modem &lt;ID&gt; connection | SIM status, network registration and optional mobile data connectivity |
| Teltonika Modem &lt;ID&gt; Network registration | Network registration status |
| Teltonika Modem &lt;ID&gt; Operator / Network / Band | Individual subscriber and network information services |
| Teltonika Modem &lt;ID&gt; RSSI / RSRP / RSRQ / SINR / Temperature | Individual signal and temperature services with metrics |
| Teltonika SMS Messages | Stored received SMS count |
| Teltonika SMS Storage | Occupied and free SMS slots, storage utilization |
| Teltonika SMS Statistics | Successful and failed sends in the returned system or event log, last successful send |

Mobile signal services support configurable thresholds and graphs. Host labels identify the vendor, product, deployment, model and firmware version.

### SMS notifications

| Notification | Behavior |
| --- | --- |
| Host and service alerts | Sent to the international mobile number in the Checkmk contact's **Pager** field |
| Teltonika SMS submission | RutOS REST API with modem selection |
| Teltonika message length | Up to 160 characters |

| Gateway | Checkmk notification method | Package |
| --- | --- | --- |
| Teltonika Networks RutOS SMS gateway | **SMS via Teltonika RutOS** | `notification_teltonika` |

## Authentication methods

In **SMS via Teltonika RutOS**, enter the **Modem ID** and use a RutOS account with SMS send permission. Store the password in the Checkmk password store.

For monitoring, configure a RutOS account with read permissions in the **Teltonika RutOS** special-agent rule. The agent establishes a session via the Web API and closes it after collecting data.

## Installation

1. Download and enable the desired MKPs under **Setup → Maintenance → Extension packages**.
2. For **checkmk_teltonika**, create a Checkmk host with **Configured API integrations, no Checkmk agent**, configure a **Teltonika RutOS** rule and run service discovery.
3. For **notification_teltonika**, configure the RutOS REST API.
   - Under **Setup → Events → Notifications**, create parameters for **SMS via Teltonika RutOS**.
   - Enter the **Gateway URL**, **Username**, **Password** and **Modem ID** (for example `3-1`).
   - Select the method and its parameters in a notification rule, then set the recipients' **Pager** numbers and activate changes.

See [installation](docs/installation.md) for CLI commands, TLS settings and test notifications.

## Compatibility and validation

- **Checkmk:** 2.4 and 2.5
- **Requirements:** Python 3. The SMS package also uses the `NotificationParameters` ruleset API.
- **Compatibility:** Monitoring requires the RutOS Web API. Endpoint availability depends on firmware and device model. SMS notifications require `POST /api/messages/actions/send`.
- **Validation:** Monitoring was verified on the TRB500 firmware listed below. In a live Checkmk test, the RutOS REST API accepted an SMS notification. Gateway acceptance confirms submission only.

## Tested environments

| Component | Reference versions |
| --- | --- |
| Teltonika Networks TRB500 | `TRB500_R_00.07.24.7` |
| Checkmk | 2.4, 2.5 |

## Documentation

| Guide | Contents |
| --- | --- |
| [Installation](docs/installation.md) | MKP installation, gateway settings, credentials and test notifications |
| [Authentication](docs/authentication.md) | Gateway credentials, HTTPS and SMS delivery errors |
| [Monitoring](docs/monitoring.md) | API checks, metrics, thresholds, SMS submission and delivery checks |
| [Development](docs/development.md) | Repository layout, offline tests and MKP builds |

## Contributing and license

This project is independently developed and maintained. It is not affiliated with, sponsored by, or endorsed by the vendors of the products it integrates with.

See the [Contributing Guidelines](CONTRIBUTING.md) and [Code of Conduct](CODE_OF_CONDUCT.md).

Licensed under [GPL-2.0-or-later](LICENSE). Copyright (C) 2026 Mayuran Asairatnam.
Each MKP includes the license text. Device and service subscriptions are separate.
This software is provided without warranty.

[GitHub Octicons](https://github.com/primer/octicons) are licensed under [MIT](docs/assets/octicons/LICENSE).
