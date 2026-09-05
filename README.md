# ZTE F609 Manager

[![CI](https://github.com/YudaKusumaID/zte-f609-manager/actions/workflows/ci.yml/badge.svg)](https://github.com/YudaKusumaID/zte-f609-manager/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/YudaKusumaID/zte-f609-manager)](LICENSE)

ZTE F609 Manager automates the router's local web administration workflow from
an interactive Python command-line interface. It reads router status, lists
connected WLAN clients, submits reboot requests, and can repeat the reboot
cycle until the assigned public IPv4 matches a simple first-octet rule.

## Overview

The request and response flow was originally inspected with Burp Suite and
then reproduced with Python. The application talks to the same local HTTP
pages and form handlers used by the ZTE F609 web interface. It is not an
official ZTE API client.

This project exists to automate a repetitive personal workflow: inspect the
router, reboot it, wait for the WAN connection, and check the newly assigned
address without repeatedly navigating the browser interface.

## Features

- Device model, serial number, and firmware information
- PON state and optical-module readings
- WAN connection, address, gateway, and DNS information
- Connected WLAN clients with RSSI and reported Tx/Rx rates
- Router reboot request
- Public IPv4 changer using a first-octet whitelist or blacklist
- Local router address and credential settings

## How It Works

```text
Manual request inspection with Burp Suite
                  |
                  v
ZTE F609 web administration HTTP flow
                  |
                  v
          requests.Session
                  |
                  v
Token-based firmware login and session cookies
                  |
                  v
Router-specific HTML and JavaScript parsing
                  |
                  v
       Python dataclass models
                  |
                  v
             Rich CLI
```

Firmware endpoint names, form fields, DOM IDs, and JavaScript keys remain
visible in the client so they can be compared with captured router responses.

## Public IP Changer

```text
Current authenticated session
            |
            v
Submit reboot request and clear stale session cookies
            |
            v
Wait for the router web interface
            |
            v
Authenticate and wait for a public WAN IPv4
            |
            v
Evaluate the first octet
       /            \
  accepted         rejected
      |                 |
      v                 v
     done          reboot again
```

Whitelist mode accepts an address only when its first octet is listed. For
example, `36.1.2.3` matches `36`.

Blacklist mode accepts an address only when its first octet is not listed.
These rules are intentionally limited to the first decimal octet; they are not
CIDR or general network-prefix matching.

An acceptable public IPv4 is a globally routable, unicast IPv4 address as
classified by Python's `ipaddress` module. Private, loopback, link-local,
unspecified, multicast, reserved, and shared CGNAT addresses are rejected. The
address comes from the router's WAN status page; no external address service is
queried.

The reboot POST is fire-and-forget. The router may close the connection before
returning an HTTP response, so a timeout or disconnect after submission is not
treated as confirmation or as definite failure.

## Architecture

```text
main.py                 application entry point
cli/
  app.py                input and workflow orchestration
  views.py              Rich terminal rendering
client/
  zte_client.py         HTTP, authentication, reboot, and response parsing
  models.py             parsed router data
  exceptions.py         router-specific failures
core/
  config.py             local JSON configuration
  ip_changer.py         reboot, polling, and first-octet workflow
tests/                   offline parser, client, and workflow tests
```

The CLI depends on `client` and `core`. The client has no terminal rendering,
and the IP changer does not parse router pages.

## Installation

Python 3.10 or newer is required.

```sh
git clone https://github.com/YudaKusumaID/zte-f609-manager.git
cd zte-f609-manager
python -m venv .venv
```

Activate the virtual environment on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item zte_config.example.json zte_config.json
```

On Linux or macOS:

```sh
. .venv/bin/activate
python -m pip install -r requirements.txt
cp zte_config.example.json zte_config.json
```

Edit `zte_config.json` with the router's local address and credentials.

## Configuration

```json
{
    "ip": "192.168.1.1",
    "username": "your-router-username",
    "password": "your-router-password"
}
```

`zte_config.json` is ignored by Git. It stores the router username and password
as plaintext on the local filesystem; it does not encrypt them. Keep the file
private and do not commit or share it. The example values are placeholders.

If the file is absent, the CLI starts with the default router address and blank
credentials so they can be entered through Settings. Invalid JSON is reported
instead of being silently replaced with defaults.

## Usage

```sh
python main.py
```

Windows users can also run `run.bat`. Select an operation from the menu. Router
access is deferred until an operation needs it, so Settings remains available
before credentials are configured.

## Limitations

- The implementation is designed specifically for the ZTE F609.
- Endpoints and parsers depend on firmware-specific HTML and JavaScript.
  Different firmware can change tokens, fields, page structure, or behavior.
- This is HTTP automation for the local web interface, not an official ZTE API.
- Reboot submission cannot prove that the router accepted or completed a reboot.
- Public IP changes depend on the ISP assigning another address after a reboot.
- Address rules compare only the first IPv4 octet, not a CIDR network.
- Router credentials are stored as plaintext in the local JSON configuration.

## Development

Install the runtime and development requirements, then run the same checks as CI:

```sh
python -m pip install -r requirements.txt -r requirements-dev.txt
ruff format --check .
ruff check .
python -m unittest discover -s tests -v
```

Tests use sanitized HTML and JavaScript samples plus a fake router client. They
do not connect to `192.168.1.1`.

## License

Licensed under the [MIT License](LICENSE).
