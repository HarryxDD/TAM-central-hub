# Raspberry Pi Hub

Central hub server for managing ESP32 wake word detection devices. Handles MQTT communication, Firebase integration, and device management.

## Features

- MQTT broker communication with ESP32 devices
- Firebase Realtime Database integration
- Real-time alert processing and forwarding
- Device status monitoring and heartbeat tracking
- Web API for device management
- Push notifications via Firebase Cloud Messaging

## Setup

### Prerequisites
- Python 3.8+
- Raspberry Pi or any Linux system
- Firebase project with service account
- MQTT broker (Mosquitto recommended)

### Installation

1. **Clone the project**
   ```bash
   git clone <repository-url>
   cd TAM-central-hub
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment**
   ```bash
   cp env.example .env
   # Edit .env with your configuration
   ```

4. **Firebase Setup**
   - Download service account key from Firebase Console
   - Place the JSON file in project directory
   - Update `FIREBASE_CREDENTIALS_PATH` in `.env`

5. **MQTT Broker Setup** (if using local broker)
   ```bash
   # Install Mosquitto on Raspberry Pi
   sudo apt update
   sudo apt install mosquitto mosquitto-clients
   sudo systemctl enable mosquitto
   sudo systemctl start mosquitto
   ```

### Configuration

Edit `.env` file with your settings:

```env
# Firebase Configuration
FIREBASE_CREDENTIALS_PATH=/path/to/serviceAccountKey.json
FIREBASE_PROJECT_ID=your-firebase-project-id

# Hub Configuration
HUB_ID=raspberry_pi_001

# MQTT Configuration
MQTT_BROKER_HOST=localhost
MQTT_BROKER_PORT=1883
MQTT_USERNAME=your_mqtt_username
MQTT_PASSWORD=your_mqtt_password

# Logging
LOG_LEVEL=INFO
```

### Running

```bash
# Start the hub
python main.py

# Or run as service (optional)
sudo systemctl enable your-service
sudo systemctl start your-service
```

## Project Structure

```
├── main.py              # Main application entry point
├── models.py            # Data models (Device, Alert)
├── firebase_manager.py  # Firebase integration
├── file_server.py       # Web API endpoints
├── requirements.txt     # Python dependencies
├── .env.example        # Environment configuration template
└── README.md           # This file
```

## API Endpoints

- `GET /devices` - List all devices
- `POST /devices` - Add new device  
- `PUT /devices/{id}` - Update device
- `DELETE /devices/{id}` - Remove device
- `GET /alerts` - Get recent alerts

## Data Flow

1. **ESP32 devices** send wake word alerts via MQTT
2. **Hub receives** MQTT messages and processes them
3. **Alerts are stored** in Firebase Realtime Database
4. **Push notifications** are sent to Android app users
5. **Device status** is tracked and updated

## Technologies Used

- **Python 3** - Programming language
- **Paho MQTT** - MQTT client library
- **Firebase Admin SDK** - Firebase integration
- **Flask** - Web framework for API
- **AsyncIO** - Asynchronous programming
- **Pydantic** - Data validation and modeling
