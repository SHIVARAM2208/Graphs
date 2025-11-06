import osmnx as ox
import networkx as nx
import requests
import os
from typing import Dict, Tuple
import pickle
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

class DataCollectionModule:
    def __init__(self, city: str = "Liverpool, UK", tomtom_api_key: str = None):
        self.city = city
        self.tomtom_api_key = tomtom_api_key
        self.graph = None
        self.cache_dir = Path("/app/backend/cache")
        self.cache_dir.mkdir(exist_ok=True)
        
    def load_road_network(self, force_reload: bool = False) -> nx.MultiDiGraph:
        """Load city road network from OSM"""
        cache_file = self.cache_dir / f"{self.city.replace(' ', '_').replace(',', '')}_graph.pkl"
        
        if cache_file.exists() and not force_reload:
            logger.info(f"Loading cached network for {self.city}")
            with open(cache_file, 'rb') as f:
                self.graph = pickle.load(f)
        else:
            logger.info(f"Downloading network for {self.city} from OSM")
            try:
                self.graph = ox.graph_from_place(self.city, network_type='drive')
                # Add edge speeds and travel times
                self.graph = ox.add_edge_speeds(self.graph)
                self.graph = ox.add_edge_travel_times(self.graph)
                
                # Cache the graph
                with open(cache_file, 'wb') as f:
                    pickle.dump(self.graph, f)
                logger.info(f"Cached network to {cache_file}")
            except Exception as e:
                logger.error(f"Error loading network: {e}")
                # Create a simple test graph as fallback
                self.graph = self._create_test_graph()
                
        return self.graph
    
    def _create_test_graph(self) -> nx.MultiDiGraph:
        """Create a simple test graph for development"""
        G = nx.MultiDiGraph()
        # Add some test nodes with Liverpool coordinates
        nodes = [
            (1, {'y': 53.4084, 'x': -2.9916}),
            (2, {'y': 53.4108, 'x': -2.9850}),
            (3, {'y': 53.4050, 'x': -2.9850}),
            (4, {'y': 53.4050, 'x': -2.9780}),
        ]
        for node_id, attrs in nodes:
            G.add_node(node_id, **attrs)
        
        # Add edges with travel time and length
        edges = [
            (1, 2, 0, {'length': 800, 'travel_time': 120, 'speed_kph': 24}),
            (2, 3, 0, {'length': 650, 'travel_time': 90, 'speed_kph': 26}),
            (3, 4, 0, {'length': 700, 'travel_time': 100, 'speed_kph': 25}),
            (1, 3, 0, {'length': 900, 'travel_time': 150, 'speed_kph': 22}),
            (2, 4, 0, {'length': 950, 'travel_time': 160, 'speed_kph': 21}),
        ]
        for u, v, k, attrs in edges:
            G.add_edge(u, v, key=k, **attrs)
        
        return G
    
    def get_realtime_traffic(self, bbox: Tuple[float, float, float, float]) -> Dict:
        """Fetch real-time traffic from TomTom API"""
        if not self.tomtom_api_key:
            logger.warning("No TomTom API key provided")
            return self._generate_mock_traffic()
        
        # TomTom Traffic Flow API
        base_url = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
        
        try:
            # Example point in Liverpool
            point = f"{bbox[0]},{bbox[1]}"
            params = {
                'key': self.tomtom_api_key,
                'point': point,
                'unit': 'KMPH'
            }
            
            response = requests.get(base_url, params=params, timeout=5)
            if response.status_code == 200:
                return response.json()
            else:
                logger.warning(f"TomTom API error: {response.status_code}")
                return self._generate_mock_traffic()
        except Exception as e:
            logger.error(f"Error fetching TomTom data: {e}")
            return self._generate_mock_traffic()
    
    def _generate_mock_traffic(self) -> Dict:
        """Generate mock traffic data for testing"""
        import random
        return {
            'flowSegmentData': {
                'currentSpeed': random.randint(20, 60),
                'freeFlowSpeed': 60,
                'currentTravelTime': random.randint(100, 300),
                'freeFlowTravelTime': 120,
                'confidence': 0.95
            }
        }
    
    def get_historical_traffic(self) -> Dict:
        """Generate or load historical traffic patterns"""
        # For MVP, generate synthetic historical patterns
        import numpy as np
        import random
        
        # Simulate 24-hour traffic pattern
        hours = list(range(24))
        congestion = []
        
        for hour in hours:
            # Peak hours (7-9 AM, 5-7 PM)
            if hour in [7, 8, 17, 18]:
                congestion.append(random.uniform(0.7, 0.9))
            # Night hours
            elif hour < 6 or hour > 22:
                congestion.append(random.uniform(0.1, 0.3))
            else:
                congestion.append(random.uniform(0.4, 0.6))
        
        return {
            'hours': hours,
            'congestion_levels': congestion
        }
