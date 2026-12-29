# Installation and configuration

[← README](../README.md) · [Authentication](authentication.md) · [Monitoring](monitoring.md) · [Development](development.md)

## Requirements

- Checkmk 2.4 or 2.5 and a Teltonika RutOS device reachable over HTTPS from the Checkmk site.
- For monitoring, use a firmware version that provides the RutOS Web API and a dedicated read-only account.
- For SMS notification, prepare an authorized test recipient and a RutOS account with SMS send permission.

## Install the package

Use **Setup → Maintenance → Extension packages** or run the relevant commands as the Checkmk site user. Neither package requires the other.

### RutOS monitoring

```sh
mkp add checkmk_teltonika-1.0.1.mkp
mkp enable checkmk_teltonika 1.0.1
```

### SMS notifications

```sh
mkp add notification_teltonika-1.0.0.mkp
mkp enable notification_teltonika 1.0.0
```

Reload the Checkmk web interface after installation.

## Configure the host and rule

For device monitoring:

1. Add the Teltonika router or gateway as a Checkmk host with its HTTPS management address.
2. Select **Configured API integrations, no Checkmk agent**.
3. Search for **Teltonika RutOS** in Setup, create a special-agent rule for the host and enter **Username** and **Password**. Use the Checkmk password store.
4. Configure the HTTPS port, timeout and TLS setting. Defaults are port 443, 30 seconds and certificate verification.
5. Save and activate changes. Run service discovery and update host labels.

For SMS notification:

Use an existing monitored host or service as the notification source.
Under **Setup → Events → Notifications → Parameters for notification methods**,
create parameters for **SMS via Teltonika RutOS**. Select this method, the
parameter set and the intended recipients in the notification rule. Restrict
the rule to the desired hosts, services and events. Enter each recipient's
international mobile number in the Checkmk user profile's **Pager** field.

## Connection settings

Set **Gateway URL** to the HTTPS origin, for example `https://gateway.example.org`. Enter the **Username** and **Password** of the RutOS API account. Set **Modem ID** to the identifier returned by `GET /api/modems/status`, for example `3-1`.

TLS certificate and hostname verification are enabled by
default. **Skip certificate verification** bypasses both checks.
Save the rule and activate changes.

## Discover and check services

For SMS gateways, select **SMS gateway** in the **Teltonika modem connection** rule. The connection service shows SIM status and the active SIM slot.

The special agent discovers API, system, memory, active interfaces, mobile and SMS services according to the data provided by the device. Configure thresholds under **Teltonika mobile signal** for the respective modem sensor item, for example `1-1 RSSI`.

Check for overlapping SMS rules to avoid duplicate messages. Test delivery with a host or service that matches the notification rule.

Send a test notification to an authorized recipient and inspect
`~/var/log/notify.log`. The REST API confirms submission with `success: true`.
Verify delivery on the recipient's phone. Check [submission diagnostics](authentication.md#error-handling-and-credential-protection) before retrying a failed request.

## Existing rules and services

After an upgrade, check the modem connection mode and the modem IDs used in signal rules. Review existing SMS notification rules for overlapping conditions before enabling a new rule.

## TLS certificate verification

The `tls` rule defaults to **Verify certificate** (`verify`). Select
**Skip certificate verification** (`skip`) only on a trusted test network.
