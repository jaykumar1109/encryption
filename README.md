# Secure Cython-Compiled Encryption Vault & Radio Receiver Daemon

This repository contains the source code, service configurations, and setup scripts for building a **hardware-triggered, cryptographically secured data vault**.

The architecture uses an **ESP32** (or similar micro-controller) as a transmitter and a **Raspberry Pi** as the receiver. The system enables over-the-air, secure unlocking of a LUKS (Linux Unified Key Setup) encrypted container, followed by execution of protected applications, and immediate lockdown of the workspace.

---

## 🏗️ System Architecture

The following diagram illustrates the secure handshake and vault activation flow:

```mermaid
sequenceDiagram
    participant Tx as ESP32 Transmitter
    participant Rx_HW as nRF24L01 Receiver (SPI)
    participant Daemon as Cython Daemon (Pi)
    participant LUKS as LUKS / cryptsetup
    participant App as Protected App (app.py)

    Note over Tx: AES Encrypt LUKS Key<br/>using Bootstrap Key
    Tx->>Rx_HW: Transmit Encrypted Payload (32 Bytes) via RF
    Rx_HW->>Daemon: Fetch Payload via SPI
    Note over Daemon: Decrypt Payload using Bootstrap Key
    Daemon->>LUKS: Pass decrypted key to stdin (luksOpen)
    activate LUKS
    LUKS-->>Daemon: Container Opened (/dev/mapper/secure_drive)
    Daemon->>Daemon: Mount volume to /home/pi123/secure
    Daemon->>Daemon: Securely zero-out Key in RAM
    Daemon->>App: Execute /home/pi123/secure/my_app/app.py
    activate App
    App-->>Daemon: Application terminates
    deactivate App
    Daemon->>Daemon: Unmount /home/pi123/secure
    Daemon->>LUKS: Close Container (luksClose)
    deactivate LUKS
    Note over Daemon: Vault Locked & Cleaned
```

---

## 🛠️ Tools & Hardware Used

### 1. Hardware
*   **Raspberry Pi (3/4/5/Zero 2 W)**: The receiver host that stores the encrypted container and compiles/runs the secure decryption daemon.
*   **nRF24L01+ 2.4GHz Wireless Transceiver**: Low-cost, low-power RF transceiver modules. One is connected to the Raspberry Pi and one to the ESP32 transmitter.
*   **SPI (Serial Peripheral Interface)**: The hardware communication bus used by the Raspberry Pi to interact with the nRF24L01 transceiver.
*   **8051 Microcontroller (Optional Input Console)**: Uses [encryption.c](file:///c:/Desktop/github/encryption/encryption.c) with a 4x3 matrix keypad and 16x2 LCD display as an interface for entering passcodes or managing the system.

### 2. Software & Linux Utilities
*   **LUKS (Linux Unified Key Setup)**: The standard for Linux hard disk encryption. It is used to create a file-backed virtual encrypted block device.
*   **cryptsetup**: The command-line utility used to manage LUKS partitions and containers.
*   **systemd**: The Linux system and service manager used to run the receiver daemon automatically on startup.

---

## 📚 Libraries Used

### 1. Python Libraries
*   **`pyrf24`**: A highly optimized Python wrapper for the standard C++ RF24 library. It handles the SPI operations, timing, registers, and radio packets for the nRF24L01 on Raspberry Pi.
*   **`pycryptodome`** (imported as `Crypto`): A self-contained cryptographic library for Python. It provides the **AES-128** encryption/decryption algorithm implementation used to decrypt the over-the-air packet.
*   **`Cython`**: A optimizing static compiler for both Python and the extended Cython programming language. It is used to compile the Python source code (`receiver_daemon.py`) into native C code (`.c`), which is then compiled into a shared object library (`.so`) file.

> [!TIP]
> **Why use Cython?**
> Standard Python source code (`.py`) is easy to read, and even compiled Python bytecode (`.pyc`) can be trivially decompiled back to plain Python. Since our daemon contains the hardcoded **`BOOTSTRAP_KEY`** and coordinates critical security steps, Cython is used to compile the code into native machine code (binary `.so`). This prevents easy decompilation and provides an extra layer of code obfuscation.

---

## 📂 File Directory Structure

*   [receiver_daemon.py](file:///c:/Desktop/github/encryption/receiver_daemon.py): The core Python daemon script. It configures the nRF24L01 radio, listens for the over-the-air payload, decrypts the payload, opens the LUKS container, executes the secure app, closes the mapper, and zeroes the keys in RAM.
*   [setup.py](file:///c:/Desktop/github/encryption/setup.py): The Cython build script used to compile `receiver_daemon.py` into a binary shared object library (`.so`).
*   [setup_luks.sh](file:///c:/Desktop/github/encryption/setup_luks.sh): A shell script that automates creating the virtual encrypted container file, formatting it with LUKS, setting up the filesystem inside, and writing a template program.
*   [receiver.service](file:///c:/Desktop/github/encryption/receiver.service): A systemd unit file configuration to run the Cythonized receiver daemon as a persistent root background service.
*   [encryption.c](file:///c:/Desktop/github/encryption/encryption.c): 8051 C source code for keypad passcode entry and LCD display interface (hardware controller console side).

---

## 🔄 Complete Step-by-Step Process

Follow these steps to set up the encrypted vault and compiled daemon on the Raspberry Pi:

### Step 1: Wire the nRF24L01 to the Raspberry Pi
Connect the nRF24L01 module to the Raspberry Pi GPIO headers according to the standard SPI interface:

| nRF24L01 Pin | Raspberry Pi Pin | Description |
| :--- | :--- | :--- |
| **GND** | Pin 6 (GND) | Ground |
| **VCC** | Pin 1 (3.3V) | Power (Requires stable 3.3V!) |
| **CE** | Pin 22 (GPIO25) | Chip Enable (Adjustable in `receiver_daemon.py` via `CE_PIN = 22`) |
| **CSN** | Pin 24 (GPIO8 / CE0) | SPI Chip Select (`CSN_PIN = 0` in script) |
| **SCK** | Pin 23 (GPIO11) | SPI Clock |
| **MOSI** | Pin 19 (GPIO10) | SPI Master Out Slave In |
| **MISO** | Pin 21 (GPIO9) | SPI Master In Slave Out |

> [!WARNING]
> The nRF24L01 transceiver **MUST** be connected to a stable **3.3V** power source. Connecting it to 5V will permanently damage the module. Using a decoupling capacitor (e.g., 10µF) across the VCC and GND pins of the module is highly recommended to prevent noise-related transmission failures.

---

### Step 2: Install System Dependencies & Libraries
Update your system packages and install the required tools and Python packages:

```bash
# Update repositories
sudo apt update

# Install cryptographic and development dependencies
sudo apt install -y cryptsetup build-essential python3-dev python3-pip python3-setuptools

# Install required python packages
pip3 install pycryptodome cython --break-system-packages

# Install pyrf24 for nRF24L01 radio interaction
pip3 install pyrf24 --break-system-packages
```

---

### Step 3: Create the LUKS Container
We will create a virtual file container (`/home/pi123/secure_data.img`) and format it with LUKS. You can use the provided automation script:

```bash
# Set execute permissions
chmod +x setup_luks.sh

# Run the LUKS setup script as root
sudo ./setup_luks.sh
```

During execution, the script will:
1. Allocate a blank 50MB file at `/home/pi123/secure_data.img`.
2. Ask you to input a **passphrase** to format the LUKS block.
3. Open the block mapper, format it with the `ext4` filesystem, mount it, and generate a template script at `/home/pi123/secure/my_app/app.py`.
4. Safely unmount and lock down the container.

---

### Step 4: Compile the Python Daemon using Cython
Compile the python script into an obfuscated, compiled binary shared library using the [setup.py](file:///c:/Desktop/github/encryption/setup.py) compiler script:

```bash
python3 setup.py build_ext --inplace
```

This generates:
*   A `receiver_daemon.c` intermediate file.
*   A compiled binary object file named `receiver_daemon.cpython-<architecture>.so`.

Verify the build succeeded:
```bash
ls -la receiver_daemon*.so
```

Once the `.so` file is created, you can safely delete or move the original Python script `receiver_daemon.py` and `receiver_daemon.c` out of the directory to prevent exposing your keys and logic in plaintext:
```bash
rm receiver_daemon.py receiver_daemon.c
```

---

### Step 5: Install & Start the background Service
To make the receiver listen continuously in the background from boot, register it as a systemd service:

```bash
# Copy the service descriptor to systemd
sudo cp receiver.service /etc/systemd/system/

# Reload the systemd daemon config
sudo systemctl daemon-reload

# Enable the service to run on boot
sudo systemctl enable receiver.service

# Start the service immediately
sudo systemctl start receiver.service

# Check service logs/status to ensure it initialized correctly
sudo systemctl status receiver.service
```

---

## 🔒 Security Design Details

### 1. Cryptographic Envelope
*   **Algorithm**: AES-128 in Electronic Codebook (ECB) mode.
*   **Bootstrap Key**: A 16-byte pre-shared key (`BOOTSTRAP_KEY = b"scoreboard_boot1"`) hardcoded inside the compiled binary daemon on the Raspberry Pi and the ESP32 transmitter.
*   **Payload Schema**:
    *   `Byte 0`: Command indicator. Command code `3` instructs the daemon to extract the LUKS passphrase.
    *   `Bytes 1 to 16`: The 16-byte raw LUKS passphrase used to open the disk container.
    *   `Bytes 17 to 31`: Padding bytes to satisfy the 32-byte nRF24L01 packet constraint.

### 2. RAM Protection & Zero-Memory Strategy
To protect the passphrase against memory-scraping attacks (e.g. if the system is physically compromised or dumped while running), the daemon contains the following precautions:
*   The raw LUKS key is retrieved as a mutable `bytearray` instead of an immutable Python `str`.
*   After calling the `unlock_and_execute` function, the `zero_memory()` function overwrites every element of the key array with `0` in RAM:
    ```python
    def zero_memory(buf):
        if isinstance(buf, bytearray):
            for i in range(len(buf)):
                buf[i] = 0
    ```
*   The raw decrypted payload buffer is also immediately cleared using the same zeroing strategy.

### 3. Safe Command Execution
Keys are passed directly to `cryptsetup`'s standard input (`stdin`) using `subprocess.Popen` rather than as command-line arguments:
```python
open_cmd = ["sudo", "cryptsetup", "luksOpen", CONTAINER_PATH, MAPPER_NAME, "--key-file", "-"]
```
This guarantees that the raw key never appears in the output of process explorers (like `ps aux`) and is never written to log files or shell command history (`.bash_history`).
