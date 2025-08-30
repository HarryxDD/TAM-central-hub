from dataclasses import dataclass
from typing import Optional
from datetime import datetime
import json

@dataclass
class WakeWordAlert:
    device_id: str
    confidence: float
    timestamp: datetime
    location: Optional[dict] = None  # {"lat": float, "lng": float, "name": str}
    hub_id: Optional[str] = None  # Hub ID that owns this device
    
    @classmethod
    def from_mqtt_message(cls, payload: str) -> 'WakeWordAlert':
        try:
            data = json.loads(payload)
            return cls(
                device_id=data.get('id', 'unknown'),
                confidence=data.get('conf', 0.0),
                timestamp=datetime.now()
            )
        except (json.JSONDecodeError, KeyError) as e:
            raise ValueError(f"Invalid MQTT payload: {e}")
    
    def to_firebase_dict(self) -> dict:
        return {
            'deviceId': self.device_id,
            'confidence': self.confidence,
            'timestamp': self.timestamp,
            'location': self.location or {},
            'hubId': self.hub_id,
            'processed': False
        }

@dataclass 
class Device:
    device_id: str
    name: str
    hub_id: str  # Hub ID that owns this device
    location: dict  # {"lat": float, "lng": float, "name": str}
    subscription_code: Optional[str] = None  # Subscription code used for this device
    enabled: bool = True
    min_confidence: float = 0.6
    created_at: Optional[datetime] = None
    last_seen: Optional[datetime] = None
    
    def to_firebase_dict(self) -> dict:
        return {
            'deviceId': self.device_id,
            'name': self.name,
            'hubId': self.hub_id,
            'subscriptionCode': self.subscription_code,
            'location': self.location,
            'enabled': self.enabled,
            'minConfidence': self.min_confidence,
            'createdAt': self.created_at or datetime.now(),
            'lastSeen': self.last_seen
        }

@dataclass
class Subscription:
    code: str
    hub_id: str
    max_devices: int
    is_active: bool
    created_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    
    def to_firebase_dict(self) -> dict:
        return {
            'code': self.code,
            'hubId': self.hub_id,
            'maxDevices': self.max_devices,
            'isActive': self.is_active,
            'createdAt': self.created_at or datetime.now(),
            'expiresAt': self.expires_at
        }
