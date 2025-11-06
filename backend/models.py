from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime
import uuid

class Location(BaseModel):
    lat: float
    lon: float

class RouteRequest(BaseModel):
    origin: Location
    destination: Location
    vehicle_type: str = "ambulance"  # ambulance, fire_truck, police
    emergency_status: bool = True

class TrafficData(BaseModel):
    segment_id: str
    speed: float
    congestion_level: float  # 0-1
    timestamp: datetime

class RouteSegment(BaseModel):
    start_node: int
    end_node: int
    length: float
    estimated_time: float
    congestion_score: float
    coordinates: List[List[float]]

class OptimizedRoute(BaseModel):
    route_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    segments: List[RouteSegment]
    total_distance: float
    total_time: float
    congestion_avoided: float
    emergency_priority_score: float
    alternative_routes: Optional[List[Dict]] = None
    map_data: Optional[Dict] = None
