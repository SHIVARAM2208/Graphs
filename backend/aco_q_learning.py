import numpy as np
import networkx as nx
import random
from typing import List, Dict, Tuple
import logging

logger = logging.getLogger(__name__)

class ACOQLearning:
    """Hybrid Ant Colony Optimization with Q-Learning"""
    
    def __init__(self, n_ants=20, n_iterations=50, alpha=1.0, beta=2.0, 
                 evaporation_rate=0.1, q_learning_rate=0.1, discount_factor=0.9):
        self.n_ants = n_ants
        self.n_iterations = n_iterations
        self.alpha = alpha  # Pheromone importance
        self.beta = beta    # Heuristic importance
        self.evaporation_rate = evaporation_rate
        self.q_learning_rate = q_learning_rate
        self.discount_factor = discount_factor
        
        self.pheromones = {}
        self.q_values = {}
    
    def optimize_route(self, graph: nx.Graph, start: int, end: int, 
                       congestion_scores: Dict[int, float], 
                       importance_scores: Dict[int, float],
                       vehicle_type: str = "ambulance") -> Tuple[List[int], float]:
        """Find optimal route using ACO-Q Learning hybrid"""
        
        # Initialize pheromones and Q-values
        self._initialize_pheromones(graph)
        self._initialize_q_values(graph)
        
        best_path = None
        best_cost = float('inf')
        
        for iteration in range(self.n_iterations):
            iteration_paths = []
            
            # Deploy ants
            for ant in range(self.n_ants):
                path = self._construct_solution(graph, start, end, congestion_scores, importance_scores)
                
                if path:
                    cost = self._calculate_path_cost(graph, path, congestion_scores, importance_scores, vehicle_type)
                    iteration_paths.append((path, cost))
                    
                    if cost < best_cost:
                        best_cost = cost
                        best_path = path
            
            # Update pheromones and Q-values
            self._update_pheromones(iteration_paths)
            self._update_q_values(iteration_paths, graph)
            
            # Evaporate pheromones
            self._evaporate_pheromones()
        
        if best_path is None:
            # Fallback to shortest path
            try:
                # Verify nodes are in graph
                if start not in graph or end not in graph:
                    logger.warning(f"Start or end node not in graph")
                    return [], float('inf')
                
                best_path = nx.shortest_path(graph, start, end, weight='length')
                best_cost = self._calculate_path_cost(graph, best_path, congestion_scores, importance_scores, vehicle_type)
            except nx.NetworkXNoPath:
                logger.warning(f"No path found between {start} and {end}")
                return [], float('inf')
        
        return best_path, best_cost
    
    def _initialize_pheromones(self, graph: nx.Graph, initial_value: float = 1.0):
        """Initialize pheromone levels on all edges"""
        for u, v in graph.edges():
            self.pheromones[(u, v)] = initial_value
            self.pheromones[(v, u)] = initial_value
    
    def _initialize_q_values(self, graph: nx.Graph, initial_value: float = 0.0):
        """Initialize Q-values for all state-action pairs"""
        for node in graph.nodes():
            for neighbor in graph.neighbors(node):
                self.q_values[(node, neighbor)] = initial_value
    
    def _construct_solution(self, graph: nx.Graph, start: int, end: int,
                           congestion_scores: Dict[int, float],
                           importance_scores: Dict[int, float]) -> List[int]:
        """Construct a solution path using probabilistic rules"""
        path = [start]
        visited = {start}
        current = start
        max_steps = len(graph.nodes()) * 2  # Prevent infinite loops
        
        for step in range(max_steps):
            if current == end:
                return path
            
            neighbors = [n for n in graph.neighbors(current) if n not in visited]
            
            if not neighbors:
                # Dead end - backtrack or restart
                return None
            
            # Calculate transition probabilities
            probabilities = self._calculate_transition_probabilities(
                current, neighbors, graph, congestion_scores, importance_scores
            )
            
            # Select next node
            next_node = random.choices(neighbors, weights=probabilities)[0]
            path.append(next_node)
            visited.add(next_node)
            current = next_node
        
        return None  # Max steps exceeded
    
    def _calculate_transition_probabilities(self, current: int, neighbors: List[int],
                                           graph: nx.Graph,
                                           congestion_scores: Dict[int, float],
                                           importance_scores: Dict[int, float]) -> List[float]:
        """Calculate transition probabilities based on pheromones and heuristics"""
        probabilities = []
        
        for neighbor in neighbors:
            # Pheromone level
            pheromone = self.pheromones.get((current, neighbor), 1.0)
            
            # Heuristic: combination of distance, congestion, and importance
            edge_data = graph.get_edge_data(current, neighbor)
            if edge_data:
                # Handle MultiDiGraph - get first edge
                if isinstance(edge_data, dict) and 0 in edge_data:
                    edge_data = edge_data[0]
                length = edge_data.get('length', 1.0)
            else:
                length = 1.0
            
            congestion = congestion_scores.get(neighbor, 0.5)
            importance = importance_scores.get(neighbor, 0.5)
            
            # Inverse of cost as heuristic (lower cost = higher desirability)
            heuristic = 1.0 / (length * (1 + congestion) / (importance + 0.1) + 1e-6)
            
            # Q-value contribution
            q_value = self.q_values.get((current, neighbor), 0.0)
            q_contribution = max(0, q_value)  # Only positive Q-values
            
            # Combined probability
            prob = (pheromone ** self.alpha) * (heuristic ** self.beta) * (1 + q_contribution)
            probabilities.append(prob)
        
        # Normalize probabilities
        total = sum(probabilities)
        if total > 0:
            probabilities = [p / total for p in probabilities]
        else:
            probabilities = [1.0 / len(neighbors)] * len(neighbors)
        
        return probabilities
    
    def _calculate_path_cost(self, graph: nx.Graph, path: List[int],
                            congestion_scores: Dict[int, float],
                            importance_scores: Dict[int, float],
                            vehicle_type: str) -> float:
        """Calculate total cost of a path"""
        total_cost = 0.0
        
        for i in range(len(path) - 1):
            u, v = path[i], path[i + 1]
            
            # Get edge data
            edge_data = graph.get_edge_data(u, v)
            if edge_data:
                if isinstance(edge_data, dict) and 0 in edge_data:
                    edge_data = edge_data[0]
                length = edge_data.get('length', 1.0)
                travel_time = edge_data.get('travel_time', length / 10.0)
            else:
                length = 1.0
                travel_time = 1.0
            
            # Congestion penalty
            congestion = congestion_scores.get(v, 0.5)
            
            # Importance bonus (higher importance = lower cost)
            importance = importance_scores.get(v, 0.5)
            
            # Composite cost: prioritize time and avoid congestion
            segment_cost = travel_time * (1 + congestion * 2) / (importance + 0.5)
            total_cost += segment_cost
        
        return total_cost
    
    def _update_pheromones(self, iteration_paths: List[Tuple[List[int], float]]):
        """Update pheromone levels based on ant solutions"""
        for path, cost in iteration_paths:
            # Deposit pheromones inversely proportional to cost
            pheromone_deposit = 1.0 / (cost + 1.0)
            
            for i in range(len(path) - 1):
                edge = (path[i], path[i + 1])
                self.pheromones[edge] = self.pheromones.get(edge, 1.0) + pheromone_deposit
    
    def _update_q_values(self, iteration_paths: List[Tuple[List[int], float]], graph: nx.Graph):
        """Update Q-values using reinforcement learning"""
        for path, cost in iteration_paths:
            # Reward is inverse of cost
            reward = -cost
            
            for i in range(len(path) - 1):
                state = path[i]
                action = path[i + 1]
                
                # Get max Q-value for next state
                next_state = path[i + 1]
                next_actions = list(graph.neighbors(next_state))
                
                if next_actions:
                    max_q_next = max([self.q_values.get((next_state, a), 0.0) for a in next_actions])
                else:
                    max_q_next = 0.0
                
                # Q-learning update
                current_q = self.q_values.get((state, action), 0.0)
                new_q = current_q + self.q_learning_rate * (reward + self.discount_factor * max_q_next - current_q)
                self.q_values[(state, action)] = new_q
    
    def _evaporate_pheromones(self):
        """Evaporate pheromones over time"""
        for edge in self.pheromones:
            self.pheromones[edge] *= (1 - self.evaporation_rate)
