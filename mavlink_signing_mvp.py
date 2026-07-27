"""
MAVLink 2 signing MVP -- prove out "only our software can command this drone".

Two modes:
  provision  -- run ONCE, over a direct/secure link (USB), to push the
                 signing key to the vehicle. Never do this over radio.
  connect    -- run for every subsequent session, over whatever link
                 (USB or radio) you actually want to fly with. Requires
                 the vehicle to already have the key from `provision`.

Requires: pip install pymavlink
"""

import argparse
import hashlib
import hmac
import time

from pymavlink import mavutil

# In production this comes from an env var / secrets manager on your
# backend -- it must never be embedded in a client binary or shipped
# to the drone. Only the *derived* per-drone key ever leaves the backend.
SERVER_MASTER_SECRET = b"REPLACE_ME_WITH_A_REAL_SECRET_FROM_YOUR_SECRETS_STORE"


def derive_signing_key(drone_id: str) -> bytes:
    """32-byte MAVLink signing key, deterministic per drone_id but not
    recoverable without SERVER_MASTER_SECRET (unlike a bare hash of the ID)."""
    return hmac.new(SERVER_MASTER_SECRET, drone_id.encode(), hashlib.sha256).digest()


def signing_timestamp() -> int:
    """MAVLink signing timestamp: units of 10us since 2015-01-01 00:00:00 UTC."""
    epoch_offset = 1420070400
    now = max(time.time(), epoch_offset)
    return int((now - epoch_offset) * 1e5)


def provision(port: str, baud: int, drone_id: str) -> None:
    key = derive_signing_key(drone_id)

    master = mavutil.mavlink_connection(port, baud=baud)
    master.wait_heartbeat()
    print(f"Connected to system {master.target_system}/{master.target_component}")

    # Push the key to the vehicle. Only ever do this over USB/direct link.
    master.mav.setup_signing_send(
        master.target_system,
        master.target_component,
        key,
        signing_timestamp(),
    )
    print(f"SETUP_SIGNING sent for drone_id={drone_id!r}")

    # Enable signing on our own end so we can keep talking to it right away.
    master.setup_signing(key, sign_outgoing=True)
    print("Local signing enabled. Provisioning complete.")
    print("Now set SERIALx_PROTOCOL=2 on the port you'll fly over (e.g. the")
    print("telemetry radio port), so signing is actually enforced there.")


def connect(port: str, baud: int, drone_id: str) -> None:
    key = derive_signing_key(drone_id)

    master = mavutil.mavlink_connection(port, baud=baud)

    # Sign from the very first packet so our own traffic is accepted.
    master.setup_signing(key, sign_outgoing=True)

    print("Waiting for heartbeat (only succeeds if our key matches)...")
    master.wait_heartbeat(timeout=10)
    print(f"Connected + signed session with system {master.target_system}")

    # Sanity check: request one parameter, should succeed if signing matched.
    master.mav.param_request_read_send(
        master.target_system, master.target_component, b"SYSID_THISMAV", -1
    )
    msg = master.recv_match(type="PARAM_VALUE", blocking=True, timeout=5)
    print("PARAM_VALUE reply:" if msg else "No reply (check key/port):", msg)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["provision", "connect"])
    ap.add_argument("--port", required=True, help="e.g. /dev/ttyACM0 or COM5 or udp:127.0.0.1:14550")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--drone-id", required=True)
    args = ap.parse_args()

    if args.mode == "provision":
        provision(args.port, args.baud, args.drone_id)
    else:
        connect(args.port, args.baud, args.drone_id)