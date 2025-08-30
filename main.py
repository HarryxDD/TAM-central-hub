import asyncio
import json
import logging
import os
from typing import Dict, Any
from datetime import datetime
import threading

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

from models import WakeWordAlert, Device
from firebase_manager import FirebaseManager

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(
    level=getattr(logging, os.getenv('LOG_LEVEL', 'INFO')),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class MQTTHandler:
    """Handles MQTT communication with ESP32 devices"""
    
    def __init__(self, firebase_manager: FirebaseManager):
        self.firebase_manager = firebase_manager
        self.client = mqtt.Client()
        self.connected = False
        self.event_loop = None

        # MQTT Configuration
        self.broker_host = os.getenv('MQTT_BROKER_HOST', 'localhost')
        self.broker_port = int(os.getenv('MQTT_BROKER_PORT', 1883))
        self.username = os.getenv('MQTT_USERNAME')
        self.password = os.getenv('MQTT_PASSWORD')
        self.topic_alerts = os.getenv('MQTT_TOPIC_ALERTS', 'wake_word/alerts')

        # Setup MQTT callbacks
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

        # Authentication if provided
        if self.username and self.password:
            self.client.username_pw_set(self.username, self.password)
    
    def set_event_loop(self, loop):
        """Set the event loop for async operations"""
        self.event_loop = loop
    
    def _on_connect(self, client, userdata, flags, rc):
        """Callback for MQTT connection"""
        if rc == 0:
            self.connected = True
            logger.info(f"Connected to MQTT broker at {self.broker_host}:{self.broker_port}")
            
            # Subscribe to unified and legacy topics
            client.subscribe(self.topic_alerts)  # wake_word/alerts
            client.subscribe("alerts/+")  # alerts/{device_id} - legacy format
            logger.info(f"Subscribed to {self.topic_alerts}, alerts/+")
        else:
            logger.error(f"Failed to connect to MQTT broker. Return code: {rc}")
    
    def _on_disconnect(self, client, userdata, rc):
        """Callback for MQTT disconnection"""
        self.connected = False
        logger.warning(f"Disconnected from MQTT broker. Return code: {rc}")
    
    def _on_message(self, client, userdata, msg):
        """Callback for MQTT message received"""
        try:
            payload = msg.payload.decode('utf-8')
            logger.info(f"Received message on {msg.topic}: {payload}")

            # Parse wake word alert
            alert = WakeWordAlert.from_mqtt_message(payload)

            # Schedule the async processing in the event loop
            if self.event_loop and self.event_loop.is_running():
                asyncio.run_coroutine_threadsafe(
                    self._process_alert(alert), 
                    self.event_loop
                )
            else:
                logger.error("No event loop available for async processing")
            
        except Exception as e:
            logger.error(f"Error processing MQTT message: {e}")
    
    async def _process_alert(self, alert: WakeWordAlert):
        """Process wake word alert"""
        try:
            logger.info(f"Processing alert from {alert.device_id} with confidence {alert.confidence}")
            
            # Check if device is registered and enabled
            device = await self.firebase_manager.get_device(alert.device_id)
            
            if not device:
                logger.warning(f"Unknown device {alert.device_id}. Auto-registering with default settings.")
                return
            
            if not device.enabled:
                logger.info(f"Device {alert.device_id} is disabled. Ignoring alert.")
                return
            
            # Check confidence threshold
            if alert.confidence < device.min_confidence:
                logger.info(f"Alert confidence {alert.confidence} below threshold {device.min_confidence}")
                return
            
            # Store alert in Firebase (will validate ownership)
            success = await self.firebase_manager.store_alert(alert)
            if not success:
                logger.error("Failed to store alert in Firebase")
                return
            
            # Send push notification
            notification_sent = await self.firebase_manager.send_push_notification(alert)
            if notification_sent:
                logger.info("Push notification sent successfully")
            else:
                logger.error("Failed to send push notification")
                
        except Exception as e:
            logger.error(f"Error processing alert: {e}")
    
    def connect(self):
        """Connect to MQTT broker"""
        try:
            self.client.connect(self.broker_host, self.broker_port, 60)
            return True
        except Exception as e:
            logger.error(f"Failed to connect to MQTT broker: {e}")
            return False
    
    def start_loop(self):
        """Start MQTT client loop"""
        self.client.loop_start()
    
    def stop_loop(self):
        """Stop MQTT client loop"""
        self.client.loop_stop()
    
    def disconnect(self):
        """Disconnect from MQTT broker"""
        self.client.disconnect()


class CentralHub:
    """Main Central Hub application"""
    
    def __init__(self):
        self.firebase_manager = None
        self.mqtt_handler = None
    
    async def initialize(self):
        """Initialize Firebase and MQTT connections"""
        try:
            # Initialize Firebase
            credentials_path = os.getenv('FIREBASE_CREDENTIALS_PATH')
            project_id = os.getenv('FIREBASE_PROJECT_ID')
            hub_id = os.getenv('HUB_ID')  # Get hub ID from environment
            
            if not credentials_path or not project_id:
                raise ValueError("Firebase credentials path and project ID must be set")
            
            if not hub_id:
                raise ValueError("HUB_ID environment variable must be set")
            
            self.firebase_manager = FirebaseManager(credentials_path, project_id, hub_id)
            
            # Initialize MQTT
            self.mqtt_handler = MQTTHandler(self.firebase_manager)
            
            # Set the current event loop for MQTT async operations
            self.mqtt_handler.set_event_loop(asyncio.get_running_loop())
            
            if not self.mqtt_handler.connect():
                raise Exception("Failed to connect to MQTT broker")
            
            self.mqtt_handler.start_loop()
            
            logger.info(f"Central Hub initialized successfully for hub: {hub_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize Central Hub: {e}")
            return False
    
    async def run(self):
        """Run the central hub"""
        logger.info("🚀 Starting Wake Word Detection Central Hub")
        
        if not await self.initialize():
            logger.error("Failed to initialize. Exiting.")
            return
        
        try:
            # Keep the application running
            logger.info("✅ Central Hub running. Press Ctrl+C to stop.")
            while True:
                await asyncio.sleep(1)
                
                # Optional: Periodic health check
                if not self.mqtt_handler.connected:
                    logger.warning("MQTT connection lost. Attempting to reconnect...")
                    self.mqtt_handler.connect()
        
        except KeyboardInterrupt:
            logger.info("Shutdown signal received")
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
        finally:
            await self.shutdown()
    
    async def shutdown(self):
        """Graceful shutdown"""
        logger.info("Shutting down Central Hub...")
        
        if self.mqtt_handler:
            self.mqtt_handler.stop_loop()
            self.mqtt_handler.disconnect()
        
        logger.info("Central Hub stopped")


async def main():
    """Main entry point"""
    hub = CentralHub()
    await hub.run()


if __name__ == "__main__":
    asyncio.run(main())
