import networkx as nx
from typing import List, Dict, Tuple
import logging
from models import OptimizedRoute, RouteSegment, Location
import numpy as np

logger = logging.getLogger(__name__)

class RouteOptimizerModule:
    """Final route optimization and selection"""
    
    def __init__(self):
        pass
    
    def extract_corridor(self, graph: nx.Graph, start_node: int, end_node: int, 
                        corridor_width: int = 3) -> nx.Graph:
        """Extract relevant corridor subgraph between start and end"""
        try:
            # Verify nodes exist in graph
            if start_node not in graph or end_node not in graph:
                logger.warning(f"Start or end node not in graph, using full graph")
                return graph
            
            # Try to find shortest path first
            try:
                shortest_path = nx.shortest_path(graph, start_node, end_node, weight='length')
                corridor_nodes = set(shortest_path)
            except nx.NetworkXNoPath:
                logger.warning(f"No path between {start_node} and {end_node}, using radius search")
                # Use ego graph as fallback
                start_ego = nx.ego_graph(graph, start_node, radius=corridor_width)
                end_ego = nx.ego_graph(graph, end_node, radius=corridor_width)
                corridor_nodes = set(start_ego.nodes()) | set(end_ego.nodes())
            
            # Expand corridor by adding neighbors
            extended_nodes = set(corridor_nodes)
            for node in corridor_nodes:
                neighbors = list(graph.neighbors(node))
                extended_nodes.update(neighbors[:corridor_width * 2])
            
            # Create subgraph
            corridor_graph = graph.subgraph(extended_nodes).copy()
            
            logger.info(f"Extracted corridor with {len(corridor_graph.nodes())} nodes")
            return corridor_graph
            
        except Exception as e:
            logger.error(f"Corridor extraction error: {e}")
            # Return full graph as fallback
            return graph
    
    def optimize_route(self, graph: nx.Graph, optimized_path: List[int], 
                      congestion_scores: Dict[int, float],
                      importance_scores: Dict[int, float],
                      vehicle_type: str) -> OptimizedRoute:
        """Create final optimized route with all metadata"""
        
        segments = []
        total_distance = 0.0
        total_time = 0.0
        congestion_avoided = 0.0
        
        for i in range(len(optimized_path) - 1):
            start_node = optimized_path[i]
            end_node = optimized_path[i + 1]
            
            # Get edge data
            edge_data = graph.get_edge_data(start_node, end_node)
            if edge_data:
                if isinstance(edge_data, dict) and 0 in edge_data:
                    edge_data = edge_data[0]
                length = edge_data.get('length', 100.0)
                travel_time = edge_data.get('travel_time', 10.0)
            else:
                length = 100.0
                travel_time = 10.0
            
            congestion = congestion_scores.get(end_node, 0.5)
            
            # Get coordinates for visualization
            start_coords = [graph.nodes[start_node]['x'], graph.nodes[start_node]['y']]
            end_coords = [graph.nodes[end_node]['x'], graph.nodes[end_node]['y']]
            
            segment = RouteSegment(
                start_node=start_node,
                end_node=end_node,
                length=length,
                estimated_time=travel_time,
                congestion_score=congestion,
                coordinates=[start_coords, end_coords]
            )
            
            segments.append(segment)
            total_distance += length
            total_time += travel_time * (1 + congestion)  # Adjust time for congestion
            congestion_avoided += (1 - congestion)  # Higher score = less congestion
        
        # Calculate emergency priority score
        emergency_score = self._calculate_emergency_score(
            segments, importance_scores, vehicle_type
        )
        
        # Generate map data for frontend
        map_data = self._generate_map_data(graph, optimized_path)
        
        return OptimizedRoute(
            segments=segments,
            total_distance=total_distance,
            total_time=total_time,
            congestion_avoided=congestion_avoided / max(len(segments), 1),
            emergency_priority_score=emergency_score,
            map_data=map_data
        )
    
    def _calculate_emergency_score(self, segments: List[RouteSegment], 
                                  importance_scores: Dict[int, float],
                                  vehicle_type: str) -> float:
        """Calculate emergency priority score for route"""
        total_importance = 0.0
        
        for segment in segments:
            node_importance = importance_scores.get(segment.end_node, 0.5)
            total_importance += node_importance
        
        avg_importance = total_importance / max(len(segments), 1)
        
        # Vehicle type multipliers
        vehicle_multipliers = {
            'ambulance': 1.2,
            'fire_truck': 1.3,
            'police': 1.1
        }
        
        return avg_importance * vehicle_multipliers.get(vehicle_type, 1.0)
    
    def _generate_map_data(self, graph: nx.Graph, path: List[int]) -> Dict:
        """Generate map visualization data"""
        # Extract coordinates for the path
        coordinates = []
        
        for node in path:
            if node in graph.nodes:
                node_data = graph.nodes[node]
                coordinates.append({
                    'lat': node_data.get('y', 0),
                    'lon': node_data.get('x', 0),
                    'node_id': node
                })
        
        # Calculate bounding box
        if coordinates:
            lats = [c['lat'] for c in coordinates]
            lons = [c['lon'] for c in coordinates]
            
            bounds = {
                'minLat': min(lats),
                'maxLat': max(lats),
                'minLon': min(lons),
                'maxLon': max(lons)
            }
        else:
            bounds = {'minLat': 0, 'maxLat': 0, 'minLon': 0, 'maxLon': 0}
        
        return {
            'coordinates': coordinates,
            'bounds': bounds
        }
    
    def generate_alternative_routes(self, graph: nx.Graph, start_node: int, 
                                   end_node: int, num_alternatives: int = 2) -> List[List[int]]:
        """Generate alternative route options"""
        alternatives = []
        
        try:
            # Get multiple simple paths
            all_paths = nx.all_simple_paths(graph, start_node, end_node, cutoff=15)
            
            for i, path in enumerate(all_paths):
                if i >= num_alternatives:
                    break
                alternatives.append(path)
            
        except Exception as e:
            logger.error(f"Error generating alternatives: {e}")
        
        return alternatives
