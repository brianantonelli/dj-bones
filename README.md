# DJ Bones

> A music-reactive Halloween skeleton that dances to your Spotify playlist

DJ Bones is a Raspberry Pi-powered animatronic skeleton that synchronizes jaw movements with music playback from Spotify. Complete with spooky text-to-speech announcements and real-time beat detection, DJ Bones brings your Halloween decorations to life.

## Features

### Core Functionality
- **Music-Reactive Jaw Sync** - Jaw movements synchronized to music using BPM-based beat detection and audio energy analysis
- **Spotify Integration** - Full playback control and real-time audio feature extraction
- **Multiple Sync Modes**:
  - `beat` - Opens jaw on beat, closes between beats
  - `loudness` - Jaw opening proportional to audio energy
  - `combo` - Beat timing with energy modulation (recommended)

### Text-to-Speech & Announcements
- **Piper TTS Integration** - High-quality neural TTS with jaw synchronization
- **Audio Effects** - Pitch shifting, reverb, and distortion for creepy voice effects
- **Automatic Announcements** - Spooky track change announcements with cooldown
- **Effect Presets** - `normal`, `deep_voice`, `ghost`, `robot`, `demon`

### Web Interface
- **Real-time Dashboard** - Monitor playback, servos, and system status
- **TTS Control** - Make DJ Bones speak custom messages
- **Settings Management** - Adjust jaw angles, sync modes, and effects on-the-fly
- **Bluetooth Status** - Monitor connected Bluetooth audio devices

### Hardware Control
- **PCA9685 PWM Control** - Support for up to 16 servos
- **Bluetooth Audio** - Connect to Bluetooth speakers for wireless audio
- **I2C Communication** - Reliable servo control via I2C bus
- **Latency Compensation** - Configurable delay compensation for network/processing lag

## Quick Start

### Hardware Requirements
- Raspberry Pi (3/4/5 or Zero 2 W)
- PCA9685 16-Channel PWM Servo Driver
- MG996R servo (or similar) for jaw control
- 5V power supply for servos (2-3A, separate from Pi)
- Bluetooth speaker (optional)

### Software Prerequisites
```bash
# Install uv package manager
curl -LsSf https://astral.sh/uv/install.sh | sh

# Enable I2C on Raspberry Pi
sudo raspi-config
# Navigate to: Interface Options -> I2C -> Enable
```

### Installation

1. **Clone the repository**
   ```bash
   git clone <your-repo-url> dj-bones
   cd dj-bones
   ```

2. **Install dependencies**
   ```bash
   uv sync
   ```

3. **Configure environment**
   ```bash
   cp .env.example .env
   nano .env
   ```

   Set your Spotify credentials:
   ```bash
   SPOTIFY_CLIENT_ID="your_client_id"
   SPOTIFY_CLIENT_SECRET="your_client_secret"
   JAW_SERVO_CHANNEL="0"
   JAW_CLOSED_ANGLE="180.0"
   JAW_OPEN_ANGLE="122.0"
   ```

4. **Spotify authentication**
   ```bash
   uv run dj-bones
   # Follow the URL prompt to authorize with Spotify
   ```

5. **Start dancing!**
   ```bash
   uv run dj-bones
   # Open http://localhost:8080 in your browser
   ```

For production deployment on Raspberry Pi with auto-start, see [Deployment Guide](deployment/DEPLOYMENT.md).

## Configuration

DJ Bones is configured via environment variables or a `.env` file. See `.env.example` for all available options.

### Essential Settings

| Variable | Description | Default |
|----------|-------------|---------|
| `SPOTIFY_CLIENT_ID` | Spotify app client ID | *required* |
| `SPOTIFY_CLIENT_SECRET` | Spotify app client secret | *required* |
| `JAW_SERVO_CHANNEL` | Servo channel (0-15) | `0` |
| `JAW_CLOSED_ANGLE` | Jaw closed position | `180.0` |
| `JAW_OPEN_ANGLE` | Jaw open position | `122.0` |
| `JAW_SYNC_MODE` | Sync mode (`beat`/`loudness`/`combo`) | `combo` |
| `JAW_LATENCY_COMPENSATION_MS` | Network latency compensation | `150` |

### TTS & Effects

| Variable | Description | Default |
|----------|-------------|---------|
| `TTS_ENABLE_EFFECTS` | Enable audio effects | `true` |
| `TTS_EFFECT_PRESET` | Effect preset | `demon` |
| `TTS_JAW_SYNC_ENABLED` | Sync jaw during speech | `true` |
| `ANNOUNCEMENTS_ENABLED` | Auto track announcements | `true` |

### Bluetooth Audio

| Variable | Description | Default |
|----------|-------------|---------|
| `BLUETOOTH_DEVICE_MAC` | Paired speaker MAC address | auto-detect |

## Architecture

DJ Bones uses a multi-threaded Python architecture with separate concerns:

```
┌─────────────────────────────────────────────────────────┐
│                      Main Thread                        │
│                   (main.py:main)                        │
└────────┬─────────────────┬──────────────────┬───────────┘
         │                 │                  │
         ▼                 ▼                  ▼
  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐
  │  Web Server │  │ State Update │  │  Audio Sync  │
  │   Thread    │  │   Thread     │  │   Thread     │
  │             │  │              │  │              │
  │ FastAPI +   │  │ Polls        │  │ 30Hz servo   │
  │ Uvicorn     │  │ Spotify API  │  │ updates      │
  └─────────────┘  └──────────────┘  └──────────────┘
         │                 │                  │
         └─────────────────┴──────────────────┘
                           │
                           ▼
                  ┌────────────────┐
                  │ Shared State   │
                  │ (thread-safe)  │
                  └────────────────┘
```

### Key Components

- **`main.py`** - Application entry point, thread coordination
- **`state.py`** - Thread-safe shared state with RLock
- **`spotify/client.py`** - Spotify API wrapper with caching
- **`servo/controller.py`** - PCA9685 servo control with mock mode
- **`audio/sync.py`** - Music-reactive jaw synchronization
- **`tts/speech_controller.py`** - TTS with jaw animation
- **`tts/piper_client.py`** - Piper neural TTS integration
- **`tts/audio_effects.py`** - Real-time audio effects processing
- **`announcer.py`** - Automatic spooky track announcements
- **`bluetooth/manager.py`** - Bluetooth device management
- **`web/server.py`** - FastAPI REST API and web interface

### State Management

All components communicate through a centralized, thread-safe state manager that tracks:
- Spotify playback status and devices
- Servo positions and configuration
- Jaw sync metrics (BPM, energy, beat detection)
- TTS status and progress
- Bluetooth connectivity
- System errors and uptime

### Caching Strategy

To avoid Spotify API rate limits:
- **Playback data**: 2-second TTL
- **Device list**: 10-second TTL
- **Audio features**: 5-minute TTL (track-scoped)

## Development

### Requirements
- Python 3.12+
- `uv` package manager
- For hardware testing: Raspberry Pi with I2C enabled

### Setup Development Environment

```bash
# Clone and install
git clone <repo> dj-bones && cd dj-bones
uv sync

# Run tests
uv run pytest

# Run with coverage
uv run pytest --cov=src/dj_bones --cov-report=html

# Type checking
uv run mypy src/dj_bones

# Linting
uv run ruff check src tests

# Format code
uv run ruff format src tests
```

### Makefile Commands

```bash
make help          # Show all commands
make dev           # Run all checks (format, lint, type-check, test)
make run           # Run the application
make deploy_pi     # Deploy to Raspberry Pi
make logs_pi       # View logs on Pi
```

### Mock Mode

The servo controller automatically detects non-Pi environments and runs in mock mode, logging movements without hardware:

```python
# Automatically uses mock on non-Pi systems
servo = ServoController(settings)
servo.set_angle(0, 90)  # Logs instead of controlling hardware
```

### Adding Dependencies

```bash
# Runtime dependency
uv add package-name

# Development dependency
uv add --dev package-name
```

## API Endpoints

The web server exposes a REST API on port 8080:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Web dashboard |
| `/api/status` | GET | Complete system status |
| `/api/playback` | GET | Current playback info |
| `/api/devices` | GET | Available Spotify devices |
| `/api/servos` | GET | Servo positions and status |
| `/api/health` | GET | Health check |
| `/api/settings` | GET/PUT | Get/update settings |
| `/api/tts/speak` | POST | Trigger text-to-speech |
| `/api/announcements/toggle` | POST | Toggle announcements |

## Deployment

For production deployment on Raspberry Pi with systemd auto-start:

1. See detailed guide: [deployment/DEPLOYMENT.md](deployment/DEPLOYMENT.md)
2. Quick deploy: `make deploy_pi`
3. Check logs: `make logs_pi`

The deployment guide covers:
- Hardware wiring diagrams
- systemd service setup
- Auto-start on boot
- Troubleshooting steps
- Performance optimization

## Project Structure

```
dj-bones/
├── src/dj_bones/           # Main application code
│   ├── audio/              # Audio sync controllers
│   ├── bluetooth/          # Bluetooth device management
│   ├── config/             # Settings and persistence
│   ├── servo/              # Servo control
│   ├── spotify/            # Spotify API client
│   ├── tts/                # Text-to-speech system
│   ├── web/                # Web server and UI
│   │   └── static/         # HTML/CSS/JS files
│   ├── announcer.py        # Track announcements
│   ├── main.py             # Application entry point
│   └── state.py            # Shared state manager
├── tests/                  # Test suite
├── deployment/             # Deployment files
│   ├── dj-bones.service    # systemd service
│   └── DEPLOYMENT.md       # Deployment guide
├── pyproject.toml          # Project config
├── Makefile                # Development commands
└── README.md               # This file
```

## Hardware Wiring

### PCA9685 to Raspberry Pi

```
PCA9685          Raspberry Pi
-------          ------------
VCC      ─────>  3.3V (Pin 1)
GND      ─────>  GND  (Pin 6)
SDA      ─────>  GPIO 2 / SDA (Pin 3)
SCL      ─────>  GPIO 3 / SCL (Pin 5)
V+       ─────>  5V External Power Supply (+)
GND      ─────>  External Power Supply (-) + Pi GND
```

### Servo Connections

```
Servo Wire       PCA9685 Channel 0
----------       -----------------
Signal (Yellow)  PWM 0
Power  (Red)     V+ (from external 5V)
Ground (Brown)   GND
```

**Important:** Always use a separate 5V power supply for servos. Never power servos from the Pi's 5V pin.

## Troubleshooting

### I2C Not Detected

```bash
# Verify I2C is enabled
ls /dev/i2c*

# Scan for devices (should show 0x40)
sudo i2cdetect -y 1

# Check I2C permissions
sudo usermod -a -G i2c $USER
```

### Servo Not Moving

1. Check power supply voltage (should be 5V)
2. Verify servo connections to PCA9685
3. Test with different channel
4. Check logs: `sudo journalctl -u dj-bones -f`

### Spotify Authentication Failed

```bash
# Clear cache and re-authenticate
rm ~/.cache/dj-bones/.spotify_cache
uv run dj-bones
```

### Web Interface Not Accessible

```bash
# Check service status
sudo systemctl status dj-bones

# Verify port 8080 is open
sudo netstat -tulpn | grep 8080
```

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes with tests
4. Ensure all checks pass (`make dev`)
5. Commit your changes (`git commit -m 'Add amazing feature'`)
6. Push to the branch (`git push origin feature/amazing-feature`)
7. Open a Pull Request

### Development Standards

- **Type Safety**: All code must pass `mypy --strict`
- **Testing**: Maintain test coverage above 80%
- **Code Style**: Follow `ruff` formatting and linting rules
- **Documentation**: Update README for user-facing changes

## Roadmap

- [ ] Multi-servo choreography system
- [ ] Web-based servo calibration tool
- [ ] Audio input from microphone (react to ambient sound)
- [ ] Multiple skeleton support
- [ ] Movement pattern presets and sequencer
- [ ] PIR motion sensor integration
- [ ] LED light synchronization
- [ ] Mobile app for remote control

## License

MIT License - see [LICENSE](LICENSE) file for details.

Copyright (c) 2025 Brian Antonelli

## Acknowledgments

- [Adafruit](https://adafruit.com) for excellent CircuitPython libraries and hardware
- [Spotify](https://developer.spotify.com) for the comprehensive Web API
- [Piper TTS](https://github.com/rhasspy/piper) for high-quality neural text-to-speech
- The Python community for amazing open source tools

## Resources

- [Spotify Web API Docs](https://developer.spotify.com/documentation/web-api)
- [PCA9685 Servo Driver Guide](https://learn.adafruit.com/16-channel-pwm-servo-driver)
- [Raspberry Pi I2C Setup](https://learn.adafruit.com/adafruits-raspberry-pi-lesson-4-gpio-setup/configuring-i2c)
- [Piper TTS Documentation](https://github.com/rhasspy/piper)

---

**Made with ❤️ for Halloween 2025**
