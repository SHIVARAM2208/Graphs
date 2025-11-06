import numpy as np
import torch
import torch.nn as nn
from torch_geometric.nn import GATConv, SAGEConv
import logging
from typing import Dict, List, Tuple
import networkx as nx

logger = logging.getLogger(__name__)

class LSTMPredictor(nn.Module):
    """LSTM model for time-series traffic prediction"""
    def __init__(self, input_size=1, hidden_size=64, num_layers=2, output_size=1):
        super(LSTMPredictor, self).__init__()
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        
        self.lstm = nn.LSTM(input_size, hidden_size, num_layers, batch_first=True)
        self.fc = nn.Linear(hidden_size, output_size)
    
    def forward(self, x):
        h0 = torch.zeros(self.num_layers, x.size(0), self.hidden_size)
        c0 = torch.zeros(self.num_layers, x.size(0), self.hidden_size)
        
        out, _ = self.lstm(x, (h0, c0))
        out = self.fc(out[:, -1, :])
        return out

class GATPredictor(nn.Module):
    """Graph Attention Network for spatial congestion modeling"""
    def __init__(self, in_channels=8, hidden_channels=64, out_channels=1, heads=4):
        super(GATPredictor, self).__init__()
        self.conv1 = GATConv(in_channels, hidden_channels, heads=heads, dropout=0.1)
        self.conv2 = GATConv(hidden_channels * heads, out_channels, heads=1, concat=False, dropout=0.1)
    
    def forward(self, x, edge_index):
        x = torch.relu(self.conv1(x, edge_index))
        x = self.conv2(x, edge_index)
        return torch.sigmoid(x)

class GraphSAGEPredictor(nn.Module):
    """GraphSAGE for infrastructure importance scoring"""
    def __init__(self, in_channels=8, hidden_channels=64, out_channels=1):
        super(GraphSAGEPredictor, self).__init__()
        self.conv1 = SAGEConv(in_channels, hidden_channels)
        self.conv2 = SAGEConv(hidden_channels, out_channels)
    
    def forward(self, x, edge_index):
        x = torch.relu(self.conv1(x, edge_index))
        x = self.conv2(x, edge_index)
        return torch.sigmoid(x)

class AIPredictionModule:
    """Integrated AI prediction module"""
    def __init__(self):
        self.lstm_model = LSTMPredictor()
        self.gat_model = GATPredictor()
        self.graphsage_model = GraphSAGEPredictor()
        
        # For demo, use pre-initialized weights (in production, load trained models)
        self.lstm_model.eval()
        self.gat_model.eval()
        self.graphsage_model.eval()
    
    def predict_congestion_lstm(self, historical_data: List[float]) -> float:
        """Predict future congestion using LSTM"""
        try:
            # Prepare data
            data = torch.FloatTensor(historical_data).reshape(1, -1, 1)
            
            with torch.no_grad():
                prediction = self.lstm_model(data)
            
            return float(prediction.item())
        except Exception as e:
            logger.error(f"LSTM prediction error: {e}")
            # Fallback: return average of historical data
            return np.mean(historical_data) if historical_data else 0.5
    
    def predict_spatial_congestion_gat(self, graph: nx.Graph, node_features: np.ndarray) -> Dict[int, float]:
        """Predict congestion propagation using GAT"""
        try:
            # Handle empty graph
            if len(graph.nodes()) == 0:
                logger.warning("Empty graph for GAT prediction")
                return {}
            
            # Convert networkx graph to PyTorch Geometric format
            edge_index = self._graph_to_edge_index(graph)
            x = torch.FloatTensor(node_features)
            
            # Skip if no edges (GAT needs edges)
            if edge_index.size(1) == 0:
                logger.warning("No edges for GAT, using fallback")
                return {node: 0.5 for node in graph.nodes()}
            
            with torch.no_grad():
                predictions = self.gat_model(x, edge_index)
            
            # Map predictions back to nodes
            node_congestion = {}
            for idx, node in enumerate(graph.nodes()):
                node_congestion[node] = float(predictions[idx].item())
            
            return node_congestion
        except Exception as e:
            logger.error(f"GAT prediction error: {e}")
            # Fallback: uniform congestion
            return {node: 0.5 for node in graph.nodes()}
    
    def score_infrastructure_importance_graphsage(self, graph: nx.Graph, node_features: np.ndarray, vehicle_type: str) -> Dict[int, float]:
        """Score road importance for emergency vehicles using GraphSAGE"""
        try:
            # Handle empty graph
            if len(graph.nodes()) == 0:
                logger.warning("Empty graph for GraphSAGE scoring")
                return {}
            
            edge_index = self._graph_to_edge_index(graph)
            x = torch.FloatTensor(node_features)
            
            # Skip if no edges
            if edge_index.size(1) == 0:
                logger.warning("No edges for GraphSAGE, using fallback")
                return {node: 0.5 for node in graph.nodes()}
            
            with torch.no_grad():
                importance_scores = self.graphsage_model(x, edge_index)
            
            # Adjust scores based on vehicle type
            vehicle_multipliers = {
                'ambulance': 1.2,  # Prioritize hospital routes
                'fire_truck': 1.3,  # Prioritize major roads
                'police': 1.1
            }
            multiplier = vehicle_multipliers.get(vehicle_type, 1.0)
            
            node_importance = {}
            for idx, node in enumerate(graph.nodes()):
                node_importance[node] = float(importance_scores[idx].item()) * multiplier
            
            return node_importance
        except Exception as e:
            logger.error(f"GraphSAGE scoring error: {e}")
            # Fallback: uniform importance
            return {node: 0.5 for node in graph.nodes()}
    
    def _graph_to_edge_index(self, graph: nx.Graph) -> torch.Tensor:
        """Convert NetworkX graph to PyTorch Geometric edge_index format"""
        node_mapping = {node: idx for idx, node in enumerate(graph.nodes())}
        edges = []
        
        for u, v in graph.edges():
            edges.append([node_mapping[u], node_mapping[v]])
            # Add reverse edge for undirected graph
            edges.append([node_mapping[v], node_mapping[u]])
        
        if not edges:
            # Return empty edge index if no edges
            return torch.zeros((2, 0), dtype=torch.long)
        
        return torch.tensor(edges, dtype=torch.long).t().contiguous()
    
    def get_node_features(self, graph: nx.Graph, traffic_data: Dict = None) -> np.ndarray:
        """Extract node features for ML models"""
        features = []
        
        for node in graph.nodes():
            node_data = graph.nodes[node]
            
            # Feature vector: [degree, betweenness, closeness, traffic, x, y, speed, lanes]
            degree = graph.degree(node)
            
            # Normalized features
            max_degree = max(dict(graph.degree()).values()) if len(graph.nodes()) > 0 else 1
            feature_vec = [
                degree / max(max_degree, 1),  # Normalized degree
                node_data.get('x', 0) / 360.0,  # Normalized longitude
                node_data.get('y', 0) / 180.0,  # Normalized latitude
                0.5,  # Default traffic (can be updated with real data)
                0.5,  # Default speed
                0.5,  # Default betweenness
                0.5,  # Default closeness  
                0.5   # Default lanes
            ]
            features.append(feature_vec)
        
        return np.array(features, dtype=np.float32)
