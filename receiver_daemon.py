#!/usr/bin/env python3
# receiver_daemon.py
# This script runs in the background on the Raspberry Pi.
# It listens directly on the nRF24L01 radio (via SPI), receives the AES-encrypted
# passphrase, decrypts it using the bootstrap key, unlocks the LUKS container,
# mounts it, runs the app, and locks it back down.

import os
import sys
import time
import subprocess
from Crypto.Cipher import AES

# Configuration
CE_PIN = 22                 # Raspberry Pi GPIO pin connected to CE
CSN_PIN = 0                 # SPI CSN Pin (0 = CE0/GPIO8, 1 = CE1/GPIO7)
RF_ADDRESS = b"SCRD1"       # Must match ESP32 address
RF_CHANNEL = 76             # Must match ESP32 channel
CONTAINER_PATH = "/home/pi123/secure_data.img"
MAPPER_NAME = "secure_drive"
MOUNT_POINT = "/home/pi123/secure"
EXECUTABLE_PATH = "/home/pi123/secure/my_app/app.py"

# Encryption Configuration
BOOTSTRAP_KEY = b"scoreboard_boot1" # 16-byte key matching the transmitter

# Import pyrf24 for direct nRF24L01 SPI communication on Pi
try:
    from pyrf24 import RF24, RF24_PA_LOW, RF24_250KBPS
except ImportError:
    print("Warning: 'pyrf24' not installed. Please run: pip3 install pyrf24 --break-system-packages", file=sys.stderr)
    RF24 = None

def zero_memory(buf):
    """
    Overwrites the memory buffer with zeros to clear keys from RAM.
    """
    if isinstance(buf, bytearray):
        for i in range(len(buf)):
            buf[i] = 0

def run_command_with_input(cmd, input_bytes):
    """
    Runs a shell command and passes the key to its stdin.
    """
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        stdout, stderr = proc.communicate(input=input_bytes)
        return proc.returncode, stdout, stderr
    except Exception as e:
        return -1, b"", str(e).encode('utf-8')

def unlock_and_execute(key_bytes):
    """
    Decryption, execution, and locking routine.
    """
    print("[*] LUKS Key received. Attempting to unlock container...")
    
    # 1. Open the LUKS container
    open_cmd = ["sudo", "cryptsetup", "luksOpen", CONTAINER_PATH, MAPPER_NAME, "--key-file", "-"]
    code, stdout, stderr = run_command_with_input(open_cmd, key_bytes)
    
    if code != 0:
        print(f"[-] Failed to open LUKS container. Error code: {code}")
        print(stderr.decode('utf-8', errors='ignore'))
        return False

    print("[+] LUKS container opened successfully.")
    
    try:
        # 2. Mount the filesystem
        os.makedirs(MOUNT_POINT, exist_ok=True)
        mount_cmd = ["sudo", "mount", f"/dev/mapper/{MAPPER_NAME}", MOUNT_POINT]
        res = subprocess.run(mount_cmd, capture_output=True)
        if res.returncode != 0:
            print("[-] Mount failed:", res.stderr.decode('utf-8'))
            return False
        
        print("[+] Filesystem mounted.")

        # 3. Execute the target program
        if os.path.exists(EXECUTABLE_PATH):
            print(f"[*] Running python script: {EXECUTABLE_PATH}")
            # Run the python script and wait for it to complete
            subprocess.run(["sudo", "python3", EXECUTABLE_PATH])
        else:
            print(f"[-] Executable not found at {EXECUTABLE_PATH}")

    finally:
        # 4. Clean up: Unmount filesystem and close LUKS container
        print("[*] Locking down environment...")
        
        # Unmount
        umount_res = subprocess.run(["sudo", "umount", MOUNT_POINT], capture_output=True)
        if umount_res.returncode == 0:
            print("[+] Filesystem unmounted.")
        else:
            print("[-] Failed to unmount:", umount_res.stderr.decode('utf-8'))
            # Force unmount if busy
            subprocess.run(["sudo", "umount", "-l", MOUNT_POINT])

        # Close LUKS
        close_res = subprocess.run(["sudo", "cryptsetup", "luksClose", MAPPER_NAME], capture_output=True)
        if close_res.returncode == 0:
            print("[+] LUKS container closed/locked.")
        else:
            print("[-] Failed to close LUKS mapper:", close_res.stderr.decode('utf-8'))

    return True

def decrypt_payload(encrypted_payload):
    """
    Decrypts the 32-byte payload using AES-128 ECB with the bootstrap key.
    """
    try:
        cipher = AES.new(BOOTSTRAP_KEY, AES.MODE_ECB)
        decrypted = cipher.decrypt(bytes(encrypted_payload))
        return decrypted
    except Exception as e:
        print(f"[-] Decryption error: {e}")
        return None

def main():
    if not os.path.exists(CONTAINER_PATH):
        print(f"[-] Error: LUKS container file not found at {CONTAINER_PATH}")
        print("Please run setup_luks.sh first to create it.")
        sys.exit(1)

    if RF24 is None:
        print("[-] RF24 library not available. Exiting.")
        sys.exit(1)

    # Initialize nRF24L01 radio
    radio = RF24(CE_PIN, CSN_PIN)
    if not radio.begin():
        print("[-] Radio hardware failure. Check connections.")
        sys.exit(1)

    radio.setPALevel(RF24_PA_LOW)
    radio.setDataRate(RF24_250KBPS)
    radio.setChannel(RF_CHANNEL)
    radio.setAutoAck(False)
    radio.setPayloadSize(32)
    radio.openReadingPipe(1, RF_ADDRESS)
    radio.startListening()
    
    # Print the register details for debugging SPI connectivity
    radio.print_details()

    print(f"[*] Radio Daemon started. Listening on Channel {RF_CHANNEL}...")

    try:
        while True:
            if radio.available():
                # Read the 32-byte encrypted payload
                encrypted_payload = radio.read(32)
                
                # Decrypt the payload
                decrypted = decrypt_payload(encrypted_payload)
                if decrypted is None:
                    continue

                cmd = decrypted[0]
                if cmd == 3:
                    # Extract the 16-byte LUKS passphrase
                    luks_key = bytearray(decrypted[1:17])
                    
                    # Unlock container and execute
                    unlock_and_execute(bytes(luks_key))
                    
                    # Clean the key from memory immediately after execution
                    zero_memory(luks_key)
                    
                    # Prevent instant trigger loops by sleeping briefly
                    time.sleep(2)
                
                # Zero out raw decrypted payload
                decrypted_mut = bytearray(decrypted)
                zero_memory(decrypted_mut)
                
            time.sleep(0.1)

    except KeyboardInterrupt:
        print("\n[*] Stopping daemon...")

if __name__ == "__main__":
    main()
