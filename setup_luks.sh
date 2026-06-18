#!/bin/bash
# setup_luks.sh
# Automates the creation and formatting of the LUKS encrypted container.
# Run this script on the Raspberry Pi with sudo privileges.

set -e

# Configuration (matching receiver_daemon.py)
CONTAINER_PATH="/home/pi123/secure_data.img"
MAPPER_NAME="secure_drive"
MOUNT_POINT="/home/pi123/secure"
APP_DIR="$MOUNT_POINT/my_app"
EXECUTABLE_PATH="$APP_DIR/app.py"
SIZE_MB=50

# Ensure the script is run as root
if [ "$EUID" -ne 0 ]; then
  echo "[-] Please run as root (sudo)."
  exit 1
fi

echo "[*] Initializing LUKS encrypted container setup..."

# 1. Create a blank file for the container
if [ -f "$CONTAINER_PATH" ]; then
  echo "[!] Container already exists at $CONTAINER_PATH."
  read -p "Do you want to overwrite it? This will destroy all data! (y/N): " confirm
  if [[ ! "$confirm" =~ ^[Yy]$ ]]; then
    echo "[*] Aborted."
    exit 0
  fi
  rm -f "$CONTAINER_PATH"
fi

echo "[*] Creating blank $SIZE_MB MB container file at $CONTAINER_PATH..."
dd if=/dev/zero of="$CONTAINER_PATH" bs=1M count=$SIZE_MB status=progress

# 2. Format the container as LUKS
echo "[*] Formatting container with LUKS..."
echo "[!] YOU WILL BE PROMPTED TO DEFINE A LUKS PASSPHRASE."
echo "[!] Write it down! It must match the passphrase sent from the transmitter."
cryptsetup luksFormat "$CONTAINER_PATH"

# 3. Open the LUKS container
echo "[*] Opening LUKS container mapper at /dev/mapper/$MAPPER_NAME..."
cryptsetup luksOpen "$CONTAINER_PATH" "$MAPPER_NAME"

# 4. Create filesystem (ext4)
echo "[*] Formatting filesystem inside the encrypted vault..."
mkfs.ext4 "/dev/mapper/$MAPPER_NAME"

# 5. Create mount point and mount it
echo "[*] Mounting filesystem..."
mkdir -p "$MOUNT_POINT"
mount "/dev/mapper/$MAPPER_NAME" "$MOUNT_POINT"

# 6. Create template application structure
echo "[*] Setting up template python app at $EXECUTABLE_PATH..."
mkdir -p "$APP_DIR"
cat << 'EOF' > "$EXECUTABLE_PATH"
#!/usr/bin/env python3
print("==============================================")
print("   Hello from the Secure LUKS Container!     ")
print("   Your sensitive code is executing now.     ")
print("==============================================")
EOF
chmod +x "$EXECUTABLE_PATH"

# 7. Unmount and Close LUKS container
echo "[*] Cleaning up and locking container..."
umount "$MOUNT_POINT"
cryptsetup luksClose "$MAPPER_NAME"

echo "[+] Done! LUKS container setup successfully completed."
echo "[+] You can now run the daemon using receiver_daemon.py or register receiver.service."
