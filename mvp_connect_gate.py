"""
MVP: gate control of a drone based on its MAVLink 2 signing key.

The drone is assumed to already have a key provisioned (see
mavlink_signing_mvp.py's `provision` mode from earlier -- that part is
solved separately). This script answers one question only:

    "Does this connection hold the right key for this drone?"

IMPORTANT: a MAVLink heartbeat will arrive from the drone whether or not
the key is right -- telemetry isn't gated by signing, only commands are.
So "connected" in this script means "a signed command was accepted",
not "a socket opened" or "a heartbeat arrived". Checking only for a
heartbeat would make this test always pass, even for an attacker.

Usage:
  python mvp_connect_gate.py --port /dev/ttyACM0 --drone-id KRYOAS-001
  python mvp_connect_gate.py --port udp:127.0.0.1:14550 --drone-id KRYOAS-001

To simulate an unauthorized caller, just pass a --drone-id that does not
match what was provisioned on the drone -- it'll derive a different key
and get rejected. No need for a separate "attacker" script.
"""

import argparse
import hashlib
import hmac
import sys

from pymavlink import mavutil

# Same derivation used by the provisioning script. In production this
# secret lives in your backend's secrets manager, not in a checked-in file.
SERVER_MASTER_SECRET = b"REPLACE_ME_WITH_A_REAL_SECRET_FROM_YOUR_SECRETS_STORE"


def derive_signing_key(drone_id: str) -> bytes:
    return hmac.new(SERVER_MASTER_SECRET, drone_id.encode(), hashlib.sha256).digest()


def is_authorized(port: str, baud: int, drone_id: str, timeout: float = 5.0) -> bool:
    key = derive_signing_key(drone_id)

    master = mavutil.mavlink_connection(port, baud=baud)
    master.setup_signing(key, sign_outgoing=True)

    print(f"[{drone_id}] waiting for heartbeat...")
    hb = master.wait_heartbeat(timeout=timeout)
    if hb is None:
        print(f"[{drone_id}] no heartbeat at all -- check the port/wiring, "
              "this isn't a signing problem.")
        return False
    print(f"[{drone_id}] heartbeat received from system {master.target_system} "
          "(expected either way -- telemetry isn't gated by the key).")

    # The actual gate: request a parameter. This is a command, so it only
    # gets a reply if our signature matched the key the drone is holding.
    master.mav.param_request_read_send(
        master.target_system, master.target_component, b"SYSID_THISMAV", -1
    )
    msg = master.recv_match(type="PARAM_VALUE", blocking=True, timeout=timeout)
    return msg is not None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", required=True, help="e.g. /dev/ttyACM0, COM5, or udp:127.0.0.1:14550")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--drone-id", required=True)
    args = ap.parse_args()

    ok = is_authorized(args.port, args.baud, args.drone_id)

    print()
    if ok:
        print(f"PASS -- {args.drone_id!r} authenticated. Command accepted.")
        sys.exit(0)
    else:
        print(f"FAIL -- {args.drone_id!r} rejected. Wrong or missing key.")
        sys.exit(1)