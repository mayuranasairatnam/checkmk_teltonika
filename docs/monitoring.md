# Services, metrics and thresholds

[← README](../README.md) · [Installation](installation.md) · [Authentication](authentication.md) · [Development](development.md)

## Deployment and feature support

The `notification_teltonika` package provides **SMS via Teltonika RutOS**. It forwards Checkmk notifications to a Teltonika
SMS gateway over HTTPS. It runs when a notification rule matches an event.

## Host labels

Host labels are `cmk/vendor:teltonika`, `teltonika/product:rutos`, `teltonika/deployment:hardware`, and the available `teltonika/model` and `teltonika/version` values.

## Monitoring scope and services

The `checkmk_teltonika` package provides the **Teltonika RutOS** special agent. It collects device data directly over HTTPS.

| Service | Data and metrics |
| --- | --- |
| Teltonika API | Authentication, collection and session errors |
| Teltonika Model | Device model |
| Teltonika Hostname | Device hostname |
| Teltonika Firmware | Firmware version |
| Teltonika Serial Number | Device serial number |
| Teltonika RAM Used | RAM utilization (%) |
| Teltonika RAM Buffered | Buffered RAM (%) |
| Teltonika Flash Used | Flash utilization (%) |
| Teltonika Interface &lt;NAME&gt; | Operational state, readable uptime (`teltonika_interface_uptime`), RX/TX bandwidth (`if_in_bps`, `if_out_bps`), link speed, duplex, MTU and available packet/error rates |
| Teltonika Modem &lt;ID&gt; connection | SIM status, network registration and optional mobile data connectivity |
| Teltonika Modem &lt;ID&gt; Network registration | Network registration status |
| Teltonika Modem &lt;ID&gt; Operator / Network / Band | Individual subscriber and network information services |
| Teltonika Modem &lt;ID&gt; RSSI / RSRP / RSRQ / SINR / Temperature | Individual signal and temperature services with metrics |
| Teltonika SMS Messages | Stored received SMS count |
| Teltonika SMS Storage | Occupied and free SMS slots, storage utilization |
| Teltonika SMS Statistics | Successful and failed sends in the returned system or event log, last successful send |

Memory services use the reported RAM and flash percentages, with a fallback to the corresponding used and total capacity. Buffered RAM is calculated as buffered RAM divided by total RAM. Available percentages are graphed individually, and missing or invalid values are excluded from discovery.

System identity services are discovered individually when their values are available. A previously discovered identity field that becomes unavailable reports UNKNOWN.

The agent emits the available numeric values. Missing data is never converted to zero. An unavailable interface or modem request is reported by the API service. Devices that explicitly report no mobile capability skip the modem query. Each modem connection has its own service. Registration, operator, network type, band, signal readings and temperature have individual services when reported. Signal thresholds apply to the respective sensor service.

### Modem connection mode

In Setup, search for **Teltonika modem connection** and select the host and modem ID (for example, `3-1`).

- **Mobile data** (default) also checks the data session. A disconnected session reports WARN.
- **SMS gateway** requires a ready or inserted SIM and home or roaming registration. A disconnected or absent data session does not trigger an alarm. This check does not test SMS delivery.

Both modes report WARN during network search and CRIT for a missing or locked SIM, denied registration or no registration. Missing required status information results in UNKNOWN. The connection details show the active SIM slot, network type, data state and mobile IP address when available.

Interface discovery includes logical interfaces that are up, excluding loopback, and active physical Ethernet ports as `Teltonika Interface Port <ID>`. Physical port speed and duplex are reported separately because a logical interface can span several ports. RX/TX rates and utilization are calculated from successive byte counters. The first sample establishes a baseline; missing or reset counters do not produce a rate. Link speed and utilization are displayed only when available. A discovered interface that subsequently goes down reports CRIT; missing status reports UNKNOWN.

SMS services are discovered when the corresponding endpoint supplies usable data. SMS counts describe stored messages and available log entries. The agent reads the system log first and uses the event log when no send outcomes are available. The check displays the selected source. Log rotation and firmware logging behavior affect the statistics; successful sends are gateway events. Storage utilization is derived from occupied and free slots, and full storage reports CRIT. Raw SMS contents, telephone numbers and log entries are discarded by the special agent.

The SMS method uses existing host and service events. Check the rule conditions and recipient selection to determine
which events generate an SMS. Each recipient needs a **Pager** number.

### Gateway diagnostics and delivery

The notification logs elapsed seconds and the request outcome. Diagnostics
omit the recipient, credentials, message and response body. The REST API confirms submission with `success: true`. Verify delivery on the recipient's phone.

## Rules and defaults

| Monitoring rule | WARN | CRIT |
| --- | --- | --- |
| RSSI | -85 dBm | -100 dBm |
| RSRP | -90 dBm | -110 dBm |
| RSRQ | -15 dB | -20 dB |
| SINR | 5 dB | 0 dB |

Signal levels apply below the thresholds. Adjust these defaults for the device and radio environment. Modem temperature and uptime are informational measurements.

Configure the method and its parameter set in [Notifications](installation.md#configure-the-host-and-rule).
Alert thresholds belong to the source checks. The SMS method has no WARN or
CRIT levels of its own. TLS verification is enabled by default. The script
uses a 20-second request timeout and submits up to 160 characters per message.

## Metric units

The monitoring checks emit uptime in seconds, utilization in percent, RSSI and RSRP in dBm, RSRQ and SINR in dB, and modem temperature in °C. The notification method's process exit codes describe
submission to the gateway.

| Exit code | Meaning |
| --- | --- |
| 0 | RutOS confirmed submission through the REST API |
| 1 | Temporary API login failure |
| 2 | Invalid configuration, rejection or uncertain REST API submission. Check the device before resending |

## Graphs

The monitoring package includes graphs for memory utilization, available interface uptime, mobile signal, SMS storage and logged SMS statistics. SMS delivery remains an event-based notification. Use the
source service's graphs to investigate the event and the notification log
to check whether Checkmk submitted an SMS.

## Perf-O-Meters

Service views include Perf-O-Meters for RAM and flash usage, SMS storage and counters, modem temperature and signal quality, interface traffic, uptime and speed.
Checkmk selects a matching display from the metrics reported by each service.
The focus range controls the scale and does not change alert thresholds.
Traffic displays show received bits per second on the left and transmitted bits per second on the right.

## Troubleshooting

Send a test notification to an authorized recipient. Inspect
`~/var/log/notify.log` and verify the [gateway settings](authentication.md#connection-and-authentication).
If the gateway accepted the message, confirm delivery on the phone.
If messages arrive twice, check for overlapping notification rules.
