import firebase_admin
from firebase_admin import credentials, firestore, messaging
from typing import List, Optional
import logging
from datetime import datetime
from models import WakeWordAlert, Device, Subscription

logger = logging.getLogger(__name__)

class FirebaseManager:
    def __init__(self, credentials_path: str, project_id: str, hub_id: str):
        self.project_id = project_id
        self.hub_id = hub_id  # Raspberry Pi's unique ID
        self.db = None
        self._initialize_firebase(credentials_path)
    
    def _initialize_firebase(self, credentials_path: str):
        try:
            if not firebase_admin._apps:
                cred = credentials.Certificate(credentials_path)
                firebase_admin.initialize_app(cred, {
                    'projectId': self.project_id
                })
            
            self.db = firestore.client()
            logger.info(f"Firebase initialized for hub: {self.hub_id}")
        except Exception as e:
            logger.error(f"Failed to initialize Firebase: {e}")
            raise
    
    """Check if device belongs to this hub's subscription"""
    async def validate_device_ownership(self, device_id: str) -> bool:
        try:
            doc_ref = self.db.collection('devices').document(device_id)
            doc = doc_ref.get()
            
            if doc.exists:
                device_hub_id = doc.to_dict().get('hubId')
                belongs_to_hub = device_hub_id == self.hub_id
                
                if belongs_to_hub:
                    logger.info(f"Device {device_id} belongs to hub {self.hub_id}")
                else:
                    logger.info(f"Device {device_id} belongs to hub {device_hub_id}, ignoring")
                
                return belongs_to_hub
            else:
                logger.info(f"Unknown device {device_id} - not in database")
                return False
                
        except Exception as e:
            logger.error(f"Failed to validate device ownership for {device_id}: {e}")
            return False
    
    async def store_alert(self, alert: WakeWordAlert) -> bool:
        try:
            if not await self.validate_device_ownership(alert.device_id):
                logger.info(f"Ignoring alert from device {alert.device_id} - not owned by hub {self.hub_id}")
                return False
            
            device = await self.get_device(alert.device_id)
            if device:
                alert.location = device.location
                alert.hub_id = self.hub_id
            
            doc_ref = self.db.collection('alerts').document()
            doc_ref.set(alert.to_firebase_dict())
            
            await self.update_device_last_seen(alert.device_id)
            
            logger.info(f"Alert stored for device {alert.device_id} (hub: {self.hub_id}) confidence: {alert.confidence}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to store alert: {e}")
            return False
    
    async def register_device_from_app(self, device_data: dict) -> bool:
        try:
            device = Device(
                device_id=device_data['deviceId'],
                name=device_data['name'],
                hub_id=self.hub_id,
                subscription_code=device_data['subscriptionCode'],
                location=device_data['location'],
                enabled=True,
                # Normalize incoming minConfidence (allow percent like 60 or fraction like 0.6)
                min_confidence=(float(device_data.get('minConfidence', 0.6)) / 100.0
                                if float(device_data.get('minConfidence', 0.6)) > 1.0
                                else float(device_data.get('minConfidence', 0.6))),
                created_at=datetime.now(),
                last_seen=datetime.now()
            )
            
            # Store in Firebase
            doc_ref = self.db.collection('devices').document(device.device_id)
            doc_ref.set(device.to_firebase_dict())
            
            logger.info(f"Device {device.device_id} registered for hub {self.hub_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to register device from app: {e}")
            return False
    
    async def get_hub_subscription(self) -> Optional[dict]:
        try:
            query = self.db.collection('subscriptions').where('hubId', '==', self.hub_id)
            docs = list(query.stream())
            
            if docs:
                return docs[0].to_dict()
            return None
            
        except Exception as e:
            logger.error(f"Failed to get subscription for hub {self.hub_id}: {e}")
            return None
    
    async def get_hub_devices(self) -> List[Device]:
        try:
            devices = []
            query = self.db.collection('devices').where('hubId', '==', self.hub_id)
            docs = query.stream()
            
            for doc in docs:
                data = doc.to_dict()
                # Normalize min_confidence: allow Firestore to store either fraction (0.6)
                # or percentage (60.0). If stored value > 1 assume it's percentage and
                # convert to fraction.
                raw_min_conf = data.get('minConfidence', 0.6)
                try:
                    min_conf = float(raw_min_conf)
                except Exception:
                    min_conf = 0.6
                if min_conf > 1.0:
                    min_conf = min_conf / 100.0

                device = Device(
                    device_id=data['deviceId'],
                    name=data['name'],
                    hub_id=data['hubId'],
                    subscription_code=data.get('subscriptionCode'),
                    location=data['location'],
                    enabled=data.get('enabled', True),
                    min_confidence=min_conf,
                    created_at=data.get('createdAt'),
                    last_seen=data.get('lastSeen')
                )
                devices.append(device)
            
            return devices
            
        except Exception as e:
            logger.error(f"Failed to get devices for hub {self.hub_id}: {e}")
            return []
    
    async def get_device(self, device_id: str) -> Optional[Device]:
        try:
            doc_ref = self.db.collection('devices').document(device_id)
            doc = doc_ref.get()
            
            if doc.exists:
                data = doc.to_dict()
                # Normalize min_confidence to fraction if stored as percentage
                raw_min_conf = data.get('minConfidence', 0.6)
                try:
                    min_conf = float(raw_min_conf)
                except Exception:
                    min_conf = 0.6
                if min_conf > 1.0:
                    min_conf = min_conf / 100.0

                return Device(
                    device_id=data['deviceId'],
                    name=data['name'],
                    hub_id=data.get('hubId'),
                    subscription_code=data.get('subscriptionCode'),
                    location=data['location'],
                    enabled=data.get('enabled', True),
                    min_confidence=min_conf,
                    created_at=data.get('createdAt'),
                    last_seen=data.get('lastSeen')
                )
            return None
            
        except Exception as e:
            logger.error(f"Failed to get device {device_id}: {e}")
            return False
    
    async def register_device(self, device: Device) -> bool:
        try:
            doc_ref = self.db.collection('devices').document(device.device_id)
            doc_ref.set(device.to_firebase_dict())
            logger.info(f"Device {device.device_id} registered successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to register device {device.device_id}: {e}")
            return False
    
    async def update_device_last_seen(self, device_id: str):
        try:
            doc_ref = self.db.collection('devices').document(device_id)
            doc_ref.update({'lastSeen': datetime.now()})
            
        except Exception as e:
            logger.error(f"Failed to update last_seen for {device_id}: {e}")
    
    async def get_all_devices(self) -> List[Device]:
        return await self.get_hub_devices()
    
    async def send_push_notification(self, alert: WakeWordAlert) -> bool:
        try:
            device = await self.get_device(alert.device_id)
            location_name = device.location.get('name', 'Unknown Location') if device else 'Unknown Location'
            
            # Customizable
            message = messaging.Message(
                notification=messaging.Notification(
                    title='Alert Detected!',
                    body=f'Detection at {location_name} (Confidence: {alert.confidence:.1%})'
                ),
                data={
                    'device_id': alert.device_id,
                    'confidence': str(alert.confidence),
                    'timestamp': alert.timestamp.isoformat(),
                    'location': str(device.location) if device else '{}',
                    'hub_id': self.hub_id
                },
                # Send to hub-specific topic
                topic=f'hub_{self.hub_id}_alerts'
            )
            
            response = messaging.send(message)
            logger.info(f"Push notification sent for hub {self.hub_id}: {response}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send push notification: {e}")
            return False
