# Authentication and API access

[← README](../README.md) · [Installation](installation.md) · [Monitoring](monitoring.md) · [Development](development.md)

## Required account and permissions

For monitoring, create a dedicated RutOS account with read access to device information, memory usage, interface status, mobile status, SMS messages, SMS storage, system logs and event logs. Allow HTTPS from the Checkmk site to the device management interface.

For REST API notifications, use an account permitted to send SMS. The Checkmk site needs HTTPS
access to the gateway and each recipient needs an international mobile
number in the **Pager** field.

## Authentication methods

Select **SMS via Teltonika RutOS** in the notification rule. Configure
**Modem ID**, **Username** and **Password** in its parameter set.

## Connection and authentication

Enter an HTTPS origin such as `https://gateway.example.org:8443` as
**Gateway URL**. Omit credentials, paths, query strings and fragments.
Certificate and hostname verification are enabled by default. The request
timeout is 20 seconds. Redirects are blocked.

## API endpoints

The special agent uses the following RutOS Web API requests. The session token is used only during collection.

| Method | API endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/login` | Authenticate with the monitoring account |
| GET | `/api/system/device/status` | Device identity and capabilities |
| GET | `/api/system/device/usage/status` | RAM used, RAM buffered and flash used |
| GET | `/api/interfaces/basic/status` | Logical interface status and uptime |
| GET | `/api/interfaces/status` | Interface traffic counters and link details |
| GET | `/api/ports_settings/status` | Physical Ethernet link state, speed and duplex |
| GET | `/api/modems/status` | Mobile connection and signal readings |
| GET | `/api/messages/status` | Count stored received SMS |
| GET | `/api/messages/storage/status` | SMS storage utilization |
| GET | `/api/troubleshoot/system/status` | SMS send outcomes from system logs |
| GET | `/api/events_log/config` | Fallback SMS send events and timestamps |
| POST | `/api/logout` | Close the authenticated session when supported |

The agent also tries versioned status paths when an endpoint is unsupported and the older `/api/modem/status` path for modem data. See the [RutOS Web API documentation](https://developers.teltonika-networks.com/). Firmware-specific API availability must be confirmed on the target device.

### SMS submission

The notification plugin logs in with `POST /api/login` and uses the returned bearer token for `POST /api/messages/actions/send`. The JSON object under `data` contains `number`, `message` and `modem`. Use the modem's `id` from `GET /api/modems/status`. The plugin attempts `POST /api/logout` after submission, even on rejection.

The plugin limits each message to 160 characters.

## Error handling and credential protection

Use the Checkmk password store for monitoring and notification credentials. The plugin omits the recipient, SMS text, credentials and response body from diagnostics. A numeric API error code may appear in the log.

Temporary login errors return exit code 1. Invalid settings, rejections and uncertain REST API submissions return exit code 2. If the SMS request times out, check the gateway log before resending. A failed logout does not invalidate an accepted message.

## Troubleshooting

Check the URL, TLS trust, account permissions and recipient's **Pager** field. For API requests, verify the modem ID. Send a test to an authorized recipient and inspect `~/var/log/notify.log`. A successful API response confirms submission. Verify delivery separately on the phone.
