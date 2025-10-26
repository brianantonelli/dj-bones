# DJ Bones - Raspberry Pi Deployment Guide 🎃💀

Complete guide to deploy DJ Bones on your Raspberry Pi with servo control.

---

## Hardware Requirements

- **Raspberry Pi** (3/4/5 or Zero 2 W recommended)
- **PCA9685 16-Channel PWM Servo Driver** (I2C)
- **MG996R Servo** (or similar) for jaw control
- **5V Power Supply** for servos (2-3A, separate from Pi)
- **MicroSD Card** (16GB+ recommended)
- **Network Connection** (WiFi or Ethernet)

---

## 1. Prepare the Raspberry Pi

### Install Raspberry Pi OS
```bash
# On your computer, flash Raspberry Pi OS Lite (64-bit) to SD card
# Using Raspberry Pi Imager: https://www.raspberrypi.com/software/

# Enable SSH and WiFi in the imager settings before flashing
```

### First Boot Setup
```bash
# SSH into your Pi (find IP with: arp -a or check router)
ssh pi@<PI_IP_ADDRESS>
# Default password: raspberry (change this immediately!)

# Update system
sudo apt update && sudo apt upgrade -y

# Install dependencies
sudo apt install -y python3-dev python3-pip python3-venv git i2c-tools python3-smbus libgpiod2
sudo apt install -y pulseaudio pulseaudio-module-bluetooth bluez

# Enable I2C
sudo raspi-config
# Navigate to: Interface Options -> I2C -> Enable
# Reboot: sudo reboot
```

---

## 2. Hardware Setup

### PCA9685 Wiring
```
PCA9685 -> Raspberry Pi
VCC     -> 3.3V (Pin 1)
GND     -> GND (Pin 6)
SDA     -> GPIO 2 (Pin 3)
SCL     -> GPIO 3 (Pin 5)

PCA9685 -> Servo Power
V+      -> 5V (External power supply positive)
GND     -> GND (External power supply ground + Pi GND)

PCA9685 -> Servo (Channel 0)
PWM 0   -> Servo signal (yellow/white wire)
GND     -> Servo ground (brown/black wire)
V+      -> Servo power (red wire)
```

**IMPORTANT**:
- Always connect servo power supply GND to both PCA9685 GND AND Pi GND
- Never power servos from Pi's 5V pin (insufficient current)
- Use a dedicated 5V 2-3A power supply for servos

### Verify I2C Connection
```bash
# Check I2C is enabled
ls /dev/i2c*
# Should show: /dev/i2c-1

# Detect PCA9685 (should show address 0x40)
sudo i2cdetect -y 1
```

Expected output:
```
     0  1  2  3  4  5  6  7  8  9  a  b  c  d  e  f
00:          -- -- -- -- -- -- -- -- -- -- -- -- --
10: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
20: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
30: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
40: 40 -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
50: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
60: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
70: -- -- -- -- -- -- -- --
```

---

## 3. Install DJ Bones

### Clone Repository
```bash
cd ~
git clone <YOUR_REPO_URL> dj-bones
cd dj-bones
```

Or sync from your dev machine:
```bash
# On your dev machine
rsync -avz --exclude='.venv' --exclude='__pycache__' \
  /Users/brian.antonelli/Dev/dj-bones/ pi@<PI_IP>:~/dj-bones/
```

### Install uv
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.cargo/env
```

### Install Dependencies
```bash
cd ~/dj-bones
uv sync

# Install critical GPIO library for servos
uv pip install RPi.GPIO
```

### Configure Environment
```bash
# Copy environment template
cp .env.example .env

# Edit configuration
nano .env
```

Update these values:
```bash
# Spotify credentials
SPOTIFY_CLIENT_ID="your_client_id"
SPOTIFY_CLIENT_SECRET="your_client_secret"
SPOTIFY_REDIRECT_URI="http://127.0.0.1:8888/callback"

# Jaw servo configuration
JAW_SERVO_CHANNEL="0"
JAW_CLOSED_ANGLE="180.0"
JAW_OPEN_ANGLE="122.0"
JAW_SYNC_MODE="combo"
JAW_LATENCY_COMPENSATION_MS="150"

# TTS configuration
TTS_JAW_SYNC_ENABLED="true"
TTS_JAW_SYNC_SENSITIVITY="1.5"
TTS_EFFECTS_ENABLED="true"
TTS_EFFECT_PRESET="demon"
```

---

## 4. First Time Spotify Auth

DJ Bones needs one-time Spotify authorization:

```bash
# Run DJ Bones
uv run dj-bones

# You'll see a URL like:
# https://accounts.spotify.com/authorize?client_id=...

# Copy this URL and open it in a browser (can be on another device)
# After authorizing, copy the FULL redirect URL from browser:
# http://127.0.0.1:8888/callback?code=AQA...

# Paste it back in the terminal

# Token is cached to: ~/.cache/dj-bones/.spotify_cache
```

**For headless Pi**: Do auth on your dev machine, then copy cache:
```bash
# On dev machine
scp ~/.cache/dj-bones/.spotify_cache pi@<PI_IP>:~/.cache/dj-bones/
```

---

## 5. Test Hardware

### Manual Servo Test
```bash
# Test servo on channel 0
uv run python -c "
from dj_bones.config.settings import Settings
from dj_bones.servo.controller import ServoController

settings = Settings.load()
servo = ServoController(settings)

# Test jaw movement
print('Moving to closed (180°)')
servo.set_angle(0, 180)
import time; time.sleep(2)

print('Moving to open (122°)')
servo.set_angle(0, 122)
time.sleep(2)

print('Back to closed')
servo.set_angle(0, 180)
print('Test complete!')
"
```

If servo doesn't move:
1. Check I2C connection: `sudo i2cdetect -y 1`
2. Check servo power supply is connected
3. Verify wiring
4. Try different servo channel

---

## 6. Setup Auto-Start with Systemd

### Create systemd service
```bash
sudo nano /etc/systemd/system/dj-bones.service
```

Paste this content (update username if not 'dino'):
```ini
[Unit]
Description=DJ Bones - Halloween Skeleton Controller
After=network.target sound.target pulseaudio.service

[Service]
Type=simple
User=dino
WorkingDirectory=/home/dino/dj-bones
Environment="PATH=/home/dino/.local/bin:/usr/local/bin:/usr/bin:/bin"
Environment="PULSE_RUNTIME_PATH=/run/user/1000/pulse/"
Environment="XDG_RUNTIME_DIR=/run/user/1000"
ExecStart=/home/dino/.local/bin/uv run dj-bones
Restart=always
RestartSec=10

StandardOutput=journal
StandardError=journal
SyslogIdentifier=dj-bones

[Install]
WantedBy=multi-user.target
```

**IMPORTANT**:
- Replace `dino` with your username if different
- Update user ID (`1000`) - run `id -u` to get yours
- Path to uv: run `which uv` to verify location

### Enable and start service
```bash
# Reload systemd
sudo systemctl daemon-reload

# Enable auto-start on boot
sudo systemctl enable dj-bones

# Start service now
sudo systemctl start dj-bones

# Check status
sudo systemctl status dj-bones

# View logs
sudo journalctl -u dj-bones -f
```

### Control commands
```bash
# Start
sudo systemctl start dj-bones

# Stop
sudo systemctl stop dj-bones

# Restart
sudo systemctl restart dj-bones

# Disable auto-start
sudo systemctl disable dj-bones

# View recent logs
sudo journalctl -u dj-bones -n 100

# Follow logs (like tail -f)
sudo journalctl -u dj-bones -f
```

---

## 7. Access Web Interface

### Find Pi IP Address
```bash
hostname -I
```

### Access from any device on your network
```
http://<PI_IP_ADDRESS>:8080
```

Example: `http://192.168.1.100:8080`

### Optional: Setup hostname
```bash
# Edit hostname
sudo nano /etc/hostname
# Change to: dj-bones

# Edit hosts
sudo nano /etc/hosts
# Change 127.0.1.1 line to: 127.0.1.1  dj-bones

# Reboot
sudo reboot

# Now access via: http://dj-bones.local:8080
```

---

## 8. Troubleshooting

### Servo Not Moving
```bash
# Check I2C
sudo i2cdetect -y 1

# Check service logs
sudo journalctl -u dj-bones -n 100

# Test manually
python3 -c "from board import SCL, SDA; import busio; i2c = busio.I2C(SCL, SDA); print('I2C OK')"
```

### Can't Access Web Interface
```bash
# Check service is running
sudo systemctl status dj-bones

# Check port 8080
sudo netstat -tulpn | grep 8080

# Check firewall (usually disabled by default)
sudo ufw status
```

### Spotify Not Working
```bash
# Check token cache exists
ls -la ~/.cache/dj-bones/.spotify_cache

# Re-authenticate
rm ~/.cache/dj-bones/.spotify_cache
sudo systemctl restart dj-bones
# Follow auth steps again
```

### Service Won't Start
```bash
# Check logs
sudo journalctl -u dj-bones -xe

# Test manually
cd ~/dj-bones
uv run dj-bones

# Check Python/uv
which python3
which uv
uv --version
```

---

## 9. Performance Optimization

### Reduce CPU Usage
```bash
# Edit .env
nano ~/dj-bones/.env

# Add/modify:
# Lower audio sync rate
AUDIO_SYNC_UPDATE_RATE="20"  # Default: 30

# Increase cache TTLs
SPOTIFY_CACHE_PLAYBACK_TTL="3.0"  # Default: 2.0
```

### Disable TTS (if not needed)
```bash
# Just don't install Piper
# App will run without TTS, music sync will still work
```

---

## 10. Update Deployment

### Update code
```bash
# SSH to Pi
ssh pi@<PI_IP>

cd ~/dj-bones

# Pull updates
git pull

# Update dependencies
uv sync

# Restart service
sudo systemctl restart dj-bones
```

### Or sync from dev machine
```bash
# On dev machine
rsync -avz --exclude='.venv' --exclude='__pycache__' \
  /Users/brian.antonelli/Dev/dj-bones/ pi@<PI_IP>:~/dj-bones/

# Then on Pi
ssh pi@<PI_IP> "cd dj-bones && uv sync && sudo systemctl restart dj-bones"
```

---

## 11. Makefile Commands (on Pi)

```bash
# Deploy to Pi (run from dev machine)
make deploy_pi

# SSH to Pi
make ssh_pi

# Sync code to Pi
make sync_pi

# Or manually:
cd ~/dj-bones

# Start (foreground)
make run

# Check status
sudo systemctl status dj-bones

# View logs
sudo journalctl -u dj-bones -f
```

---

## Quick Start Checklist

- [ ] Flash Raspberry Pi OS
- [ ] Enable I2C (`sudo raspi-config`)
- [ ] Wire PCA9685 to Pi
- [ ] Wire servo to PCA9685 channel 0
- [ ] Connect servo power supply
- [ ] Install uv
- [ ] Clone/sync DJ Bones code
- [ ] Configure `.env` file
- [ ] Authenticate with Spotify
- [ ] Test servo manually
- [ ] Setup systemd service
- [ ] Enable auto-start
- [ ] Access web interface

---

## Support

- Check logs: `sudo journalctl -u dj-bones -f`
- Test I2C: `sudo i2cdetect -y 1`
- Verify servo power supply voltage (should be 5V)
- Ensure Pi and servo share common ground

---

🎃 Happy Halloween! 💀
