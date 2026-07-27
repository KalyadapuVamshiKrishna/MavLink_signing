# MAVLink 2 Authentication & Signing MVP

A minimal, field-ready implementation and testing suite for **MAVLink 2 Message Signing (Authentication)**.

This project demonstrates how to securely authenticate MAVLink 2 commands using message signing. The implementation provisions a shared secret to a vehicle and verifies command authenticity without encrypting MAVLink telemetry.

---

## Features

* Secure provisioning of MAVLink 2 signing keys
* Deterministic 32-byte key generation using HMAC-SHA256
* Authentication testing against real vehicles or ArduPilot SITL
* Interactive field-testing utility for operators
* Standalone Windows executable support via PyInstaller

---

## Repository Structure

| File                     | Description                                                                                                                                                                          |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `manager_tester.py`      | Primary interactive tool used by operators to authenticate against a drone using a passphrase. Connects to a MAVLink endpoint and verifies authentication by requesting a parameter. |
| `manager_tester.spec`    | PyInstaller specification used to build `manager_tester.py` into a standalone Windows executable.                                                                                    |
| `mavlink_signing_mvp.py` | Demonstration script containing **Provision** and **Connect** modes. Shows deterministic signing-key generation and secure key provisioning over a trusted wired connection.         |
| `mvp_connect_gate.py`    | Lightweight authentication checker that determines whether a connection possesses the correct signing key by issuing a parameter request.                                            |
| `.gitignore`             | Standard Python and build artifact exclusions.                                                                                                                                       |

---

# Prerequisites

* Python **3.7** or later
* `pymavlink`

Install the required dependency:

```bash
pip install pymavlink
```

---

# Authentication Workflow

The authentication process consists of two stages:

1. **Provisioning**

   * A passphrase is converted into a deterministic 32-byte signing key using HMAC-SHA256.
   * The signing key is securely provisioned to the drone over a trusted wired connection.
   * Once provisioned, the vehicle will only accept correctly signed MAVLink 2 commands.

2. **Authentication**

   * The operator enters the same passphrase.
   * The application derives the identical signing key.
   * All outgoing MAVLink commands are signed.
   * The drone validates each signature before processing the command.
   * Telemetry remains unencrypted.

---

# Testing with ArduPilot SITL (Linux / WSL)

Using ArduPilot Software-In-The-Loop (SITL) is the recommended way to validate the authentication flow before deploying to hardware.

---

## Step 1 — Start SITL

Launch a fresh ArduCopter instance:

```bash
../Tools/autotest/sim_vehicle.py -v ArduCopter -w --console --out=udp:127.0.0.1:14550
```

---

## Step 2 — Force MAVLink 2

Inside the MAVProxy console:

```text
param set SERIAL0_PROTOCOL 2
param set SERIAL1_PROTOCOL 2
```

---

## Step 3 — Load the Signing Module

```text
module load signing
```

---

## Step 4 — Provision the Signing Key

Provision the vehicle using your desired passphrase:

```text
signing setup kryo-secret-99
```

The simulated vehicle is now configured to accept only MAVLink messages signed with the key derived from:

```
your-secret-key
```

---

## Step 5 — Run the Authentication Tool

Open a new terminal inside this repository:

```bash
python manager_tester.py
```

When prompted, enter:

### Connection

```text
udpin:127.0.0.1:14550
```

If another Ground Control Station is already using port **14550**, try:

```text
udpin:127.0.0.1:14551
```

### Passphrase

```text
kryo-secret-99
```

---

## Expected Behavior

### Correct Passphrase

* Signing key is derived successfully.
* Parameter request is accepted.
* Authentication succeeds.
* Connection is marked as authenticated.

### Incorrect Passphrase

* A different signing key is generated.
* MAVLink signatures are invalid.
* The vehicle silently drops authenticated commands.
* Parameter request times out.
* Authentication fails.

---

# Building the Windows Executable

To distribute the authentication tool without requiring Python on the target machine:

## Install PyInstaller

```bash
pip install pyinstaller
```

## Build

```bash
pyinstaller manager_tester.spec
```

The executable will be generated inside:

```text
dist/
```

---

# WSL Networking Notes

If the executable is running on Windows while ArduPilot SITL is running inside WSL:

Use one of the following connection strings:

```text
udpin:0.0.0.0:14550
```

or

```text
udpin:127.0.0.1:14550
```

depending on your WSL networking configuration.

If communication fails:

* Allow inbound UDP traffic through Windows Defender Firewall.
* Ensure the selected UDP port is not already in use by another Ground Control Station (Mission Planner, QGroundControl, MAVProxy, etc.).

---

# Security Notes

This project implements **MAVLink 2 Message Signing**, **not encryption**.

* Commands are authenticated.
* Message integrity is verified.
* Unauthorized commands are rejected.
* Telemetry remains readable over the transport.
* The signing key is never transmitted after provisioning.

---

# Example Test Session

```
Start SITL

↓

Enable MAVLink 2

↓

Load Signing Module

↓

Provision Passphrase

↓

Run manager_tester.py

↓

Enter Connection Port

↓

Enter Passphrase

↓

Send Signed Parameter Request

↓

Authentication Success
```

---

# License

This project is intended as a minimal proof-of-concept and testing framework for MAVLink 2 Message Signing. Extend and integrate it into your own ground-control or vehicle workflows as needed.
