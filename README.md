# ZaraStudio USB Relay Board — Web Emulator

A standalone Python web server that emulates five digital inputs for
ZaraStudio / Zara Radio. Operate the virtual board from a browser instead of
using a physical USB relay board or a Tkinter desktop window.

The serial protocol was identified by observing the behavior of a ZaraStudio
installation. This is an independent implementation, not an official
manufacturer API.

## Features

- Five independent HIGH / LOW input controls and adjustable pulses.
- Live serial RX/TX monitor and per-input polling counters.
- Connect, disconnect, serial port selection and port scanning.
- All LOW reset and automatic pulse restoration.
- Shared board state across browser windows.
- Optional connection at server startup.
- Optional password protection for local access; password required for LAN access.
- Demo mode that simulates polling without a serial driver.
- Single Python source file with the web interface embedded; no Flask, Node.js,
  templates, CDN or external web server required.

## Architecture

```mermaid
flowchart LR
    Z["ZaraStudio"] <-->|ASCII polling| A["COM3"]
    A <-->|com0com virtual cable| B["COM4"]
    B <--> S["Python web server"]
    S <-->|HTTP / JSON| W["Browser"]
```

ZaraStudio opens one end of a virtual serial pair. The Python server opens the
other end and answers the polling requests. The browser changes digital
input states on the server; it does not need access to any serial port.

The default HTTP port is **2026**. This is separate from the COM port.
If another application already uses HTTP port 2026, use
`--port 2027` (or another available TCP port).

## Requirements

- Windows 10 or 11 with a compatible, correctly installed com0com driver.
- Python 3.8 or newer (a currently supported Python release is recommended).
- PySerial 3.5 or newer for serial communication.
- A compatible ZaraStudio installation with USB relay board support enabled.
- A modern browser.

The Python web server uses standard library HTTP and threading modules.
Demo mode works without PySerial. The browser does not require any plugins.

Downloads:

- Python: https://www.python.org/downloads/
- com0com: https://sourceforge.net/projects/com0com/
- PySerial: https://pypi.org/project/pyserial/

## Repository files

```text
ZaraUSBRelayWeb.py
Setup-ZaraCOM0COM.ps1
requirements.txt
README.md
```

## Installation

### 1. Install Python and dependencies

Open PowerShell in the repository directory.

```powershell
python --version
python -m pip install -r requirements.txt
```

Alternatively:

```powershell
python -m pip install pyserial
```

### 2. Configure com0com

Install a com0com build compatible with your Windows version and driver
signing requirements. Verify that Windows recognizes the driver.

Open PowerShell **as Administrator**, navigate to the repository, and run:

```powershell
Unblock-File .\Setup-ZaraCOM0COM.ps1
Set-ExecutionPolicy -Scope Process Bypass -Force
.\Setup-ZaraCOM0COM.ps1
```

The execution policy change applies to this PowerShell process only.
Review any downloaded script before running it. Do not bypass organizational
security policies.

The default ports are:

| Component | Port |
|---|---|
| ZaraStudio | COM3 |
| Python emulator | COM4 |

Choose different unused ports if necessary:

```powershell
.\Setup-ZaraCOM0COM.ps1 -ZaraPort COM5 -EmulatorPort COM6
```

If an existing pair already uses the requested port names, the script stops
without changing it. Confirm that the two names are **opposite ends of the
same pair** before proceeding.

To create the pair manually instead, run these commands from an elevated
PowerShell window. Adjust the executable path if com0com is installed elsewhere.

```powershell
cd "C:\Program Files\com0com"
.\setupc.exe list
.\setupc.exe install "PortName=COM3,PlugInMode=no,EmuBR=no" "PortName=COM4,PlugInMode=no,EmuBR=no"
.\setupc.exe list
```

Check the available port names:

```powershell
[System.IO.Ports.SerialPort]::GetPortNames()
python -m serial.tools.list_ports -v
```

### 3. Start the web server

From the repository directory:

```powershell
python ZaraUSBRelayWeb.py
```

Open **http://127.0.0.1:2026/** on that computer.

Select COM4, click **Connect**, then configure ZaraStudio's USB relay board to
use COM3.

To open COM4 automatically when the server starts:

```powershell
python ZaraUSBRelayWeb.py --serial-port COM4 --serial-enable
```

If the selected serial port cannot be opened, the error appears in the
dashboard. Correct the port or close the competing application and reconnect.

### 4. Access from another computer

On a trusted station LAN or VPN:

```powershell
python ZaraUSBRelayWeb.py --host 0.0.0.0 --port 2026 --serial-port COM4 --serial-enable
```

The server prompts for a password. The login username is **admin**.
Open the Windows computer's LAN IP in your browser, for example
`http://192.168.1.100:2026/` (replace the example IP with your actual address).

If needed, allow inbound TCP 2026 through Windows Firewall for the trusted
network only. Do not configure public internet port forwarding.

**Security:** the server uses HTTP Basic authentication, not HTTPS. Credentials
and commands are not encrypted on the network. Restrict access to a trusted
LAN or VPN, or use an HTTPS reverse proxy. The default bind address is
127.0.0.1, with no login unless requested. Use a strong unique password for
LAN access. All authenticated clients can operate the same board.

To require authentication on localhost too:

```powershell
python ZaraUSBRelayWeb.py --auth
```

For unattended startup the server accepts the environment variable
`ZARA_WEB_PASSWORD`; configure it securely in the server process environment.

### Demo mode

No serial port or driver is needed:

```powershell
python ZaraUSBRelayWeb.py --demo --serial-enable
```

Open the dashboard. The server simulates ASDFG polling four times per second.
Demo mode is explicitly labeled and does not interact with ZaraStudio.

## Digital inputs

| Pin | Poll command | Default dashboard label |
|---|---|---|
| 1 | A | Satellite 1 |
| 2 | S | Satellite 2 |
| 3 | D | Input 3 |
| 4 | F | Input 4 |
| 5 | G | Reload events |

These labels are examples; change the `LABELS` list in the Python file to suit
your installation. Actual actions depend on the macros assigned in ZaraStudio.

- Click an input's state button to toggle it between HIGH and LOW.
- Click Pulse to temporarily invert that input, then restore its previous
  state after the configured duration. The default is 1000 ms, with a range
  of 50–60000 ms. Repeated pulses extend the active pulse.
- All LOW cancels all pending pulses and sets every input LOW.
- Poll counters show how often ZaraStudio requests each input.
- Disconnect closes the serial session and resets the inputs LOW. This cannot
  notify ZaraStudio of the LOW states after the connection has closed.
- Input states exist on the server, so they persist across browser reloads but
  not across server restarts. Browser closure does not stop the serial server.

## Serial protocol

| Parameter | Value |
|---|---|
| Baud rate | 9600 |
| Data bits | 8 |
| Parity | None |
| Stop bits | 1 |
| Flow control | None |
| Encoding | ASCII |

ZaraStudio requests one digital input at a time by sending its ASCII command.

| Pin | Request | Hex |
|---|---|---|
| 1 | A | 41 |
| 2 | S | 53 |
| 3 | D | 44 |
| 4 | F | 46 |
| 5 | G | 47 |

Each recognized request produces exactly one ASCII response:

| State | Response | Hex |
|---|---|---|
| LOW | 0 | 30 |
| HIGH | 1 | 31 |

These are ASCII digits, not binary bytes 00 and 01. No CR or LF is appended.
Unknown request bytes are ignored.

Examples:

| ZaraStudio sends | Input states | Emulator replies |
|---|---|---|
| ASDFG | All LOW | 00000 |
| ASDFG | Pin 1 HIGH | 10000 |
| ASDFG | Pins 1 and 3 HIGH | 10100 |
| D | Pin 3 HIGH | 1 |

The same protocol supports polling characters arriving separately or in a group.

```mermaid
sequenceDiagram
    participant Z as ZaraStudio
    participant E as Web emulator
    participant B as Browser
    Z->>E: A
    E-->>Z: 0
    B->>E: Set pin 1 HIGH
    Z->>E: A
    E-->>Z: 1
    B->>E: Set pin 1 LOW
    Z->>E: A
    E-->>Z: 0
```

### Typical use cases

- **Satellite 1:** HIGH triggers the configured satellite connect macro; LOW
  triggers the disconnect macro.
- **Satellite 2:** same approach with pin 2.
- **Reload events:** a pulse on pin 5 can trigger a ZaraStudio reload macro
  after an operator updates the events file. The emulator itself does not edit
  or monitor an events file.

Configure and verify the relevant rising/falling edge macros in ZaraStudio.

## Testing without ZaraStudio

Start the web server in normal mode and connect it to COM4.
Close ZaraStudio so COM3 is free. In a second PowerShell window run:

```powershell
python -c "import serial; s=serial.Serial('COM3',9600,timeout=2); s.write(b'ASDFG'); print(s.read(5)); s.close()"
```

Expected result with all five inputs LOW:

```text
b'00000'
```

Set pins 1 and 5 HIGH in the browser and repeat the command:

```text
b'10001'
```

The dashboard counters and RX/TX monitor should also update. The serial monitor
groups traffic into short intervals to avoid flooding the browser. The actual
serial replies are sent by the background thread without waiting for a browser
refresh.

## HTTP interface

The UI updates state approximately twice per second and sends JSON commands to
the server. This is a local control interface, not a public API.

| Method | Route | Purpose |
|---|---|---|
| GET | / | Dashboard HTML and request token |
| GET | /api/state | Input states, counters, connection state and recent log |
| GET | /api/ports | Available serial ports |
| POST | /api/control | Modify board state |

POST requests require JSON content type and the `X-Board-Token` value embedded
in the served page. If authentication is enabled, all requests also require
valid HTTP Basic credentials.

Example JSON bodies (pin numbers are one-based):

```json
{"action":"set","pin":1,"value":1}
```

```json
{"action":"pulse","pin":5,"ms":1000}
```

```json
{"action":"connect","port":"COM4"}
```

Other supported actions: `disconnect`, `reset`, `clear`.

## Troubleshooting

- **Port access denied:** Windows serial ports are normally exclusive. Close
  PuTTY, Tkinter, PowerShell emulators or other schedulers using the same port.
- **COM4 is missing:** inspect Device Manager and `setupc.exe list`. Verify the
  driver is working and the ports belong to the same com0com pair.
- **No polls:** check that ZaraStudio uses COM3, the emulator uses COM4, and
  ZaraStudio's USB board support is enabled. Try the independent test above.
- **Pulse not detected:** increase pulse duration to 1000–2000 ms and verify
  the configured macros. Short pulses may fall between polling requests.
- **Port 2026 already in use:** start with `--port 2027`, then use that number
  in the browser URL.
- **LAN browser cannot connect:** confirm the server was started with
  `--host 0.0.0.0`, the computer's IP is correct and the trusted-network
  firewall rule permits the selected TCP port.
- **No serial module:** run `python -m pip install pyserial`.

## Limitations and production deployment

This implementation covers only the ASDFG input polling commands and does not
emulate physical relay outputs or other undocumented board commands. It requires
a functioning virtual serial driver for actual ZaraStudio operation. It does
not automatically reconnect after a serial failure. The web server is intended
for limited local or trusted-network use rather than public hosting.

The ASCII protocol matches the earlier emulator. The new web application was
tested using simulated serial traffic and HTTP requests; compatibility with
a live Windows com0com/ZaraStudio setup must be verified separately.

Test off-air before deployment. In particular, check startup LOW states,
disconnect/reconnect behavior, macro assignments and the required pulse widths.
Unexpected state changes can trigger real station automation actions.

## Author

Cesar Guevara — Broadcast Engineering and Radio Automation. Made with ChatGPT.

## Disclaimer

Independent project, not affiliated with ZaraStudio or Zara Radio. The
implementation is based on observed serial communication, not official
manufacturer documentation. No license has been selected yet.
