import hashlib
import time
from pymavlink import mavutil

def derive_key_from_password(password: str) -> bytes:
    # Mimics QGC's behavior: takes a human-readable password and hashes it to 32 bytes
    return hashlib.sha256(password.encode('utf-8')).digest()

def main():
    print("=== MAVLink 2 Auth Tester ===")
    port = input("Enter connection port (e.g., COM5 or udp:127.0.0.1:14550): ").strip()
    
    # Prompt for a password or a specific drone key, NOT a drone ID to run against a master secret
    password = input("Enter the Drone's Authentication Passphrase: ").strip()
    
    if not port or not password:
        print("Port and Passphrase are required.")
        input("\nPress Enter to exit...")
        return
        
    print(f"\n[+] Connecting to {port}...")
    try:
        # 57600 is safer for unknown serial radios. USB/UDP will ignore this and run at max speed anyway.
        master = mavutil.mavlink_connection(port, baud=57600)
        key = derive_key_from_password(password)
        master.setup_signing(key, sign_outgoing=True)
        
        print(f"[+] Waiting for heartbeat...")
        hb = master.wait_heartbeat(timeout=10.0)
        
        if hb is None:
            print(f"[-] No heartbeat received. Check the port, wiring, or baud rate.")
            input("\nPress Enter to exit...")
            return
            
        print(f"[+] Heartbeat received (telemetry is active).")
        print("[+] Probing command authorization...")
        
        # Robust Retry Loop for the Command Gate
        authorized = False
        for attempt in range(3):
            master.mav.param_request_read_send(
                master.target_system, master.target_component, b"SYSID_THISMAV", -1
            )
            msg = master.recv_match(type="PARAM_VALUE", blocking=True, timeout=3.0)
            
            if msg is not None:
                authorized = True
                break
            print(f"    - Attempt {attempt + 1} timed out, retrying...")
            time.sleep(1) # Breathe before hammering the radio again
            
        print("\n" + "="*50)
        if authorized:
            print(f"✅ PASS -- Authenticated successfully. Command accepted.")
        else:
            print(f"❌ FAIL -- Rejected. Wrong passphrase or severe link packet loss.")
        print("="*50)
        
    except Exception as e:
        print(f"\nError: {e}")
        
    input("\nPress Enter to exit...")

if __name__ == "__main__":
    main()