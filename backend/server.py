from fastapi import FastAPI, APIRouter, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
import asyncio
from typing import Dict

# Import our modules
from models import RouteRequest, OptimizedRoute
from data_collection import DataCollectionModule
from ai_prediction import AIPredictionModule
from aco_q_learning import ACOQLearning
from route_optimizer import RouteOptimizerModule
import osmnx as ox

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create the main app
app = FastAPI(title="Emergency Vehicle Routing System")

# Create API router
api_router = APIRouter(prefix="/api")

# Initialize modules
tomtom_api_key = os.environ.get('TOMTOM_API_KEY')
data_module = DataCollectionModule(city="Liverpool, UK", tomtom_api_key=tomtom_api_key)
ai_module = AIPredictionModule()
aco_module = ACOQLearning(n_ants=15, n_iterations=30)
route_optimizer = RouteOptimizerModule()

# Global graph - loaded on startup
graph = None

@app.on_event("startup")
async def startup_event():
    """Load road network on startup"""
    global graph
    logger.info("Loading road network...")
    loop = asyncio.get_event_loop()
    graph = await loop.run_in_executor(None, data_module.load_road_network)
    logger.info(f"Road network loaded: {len(graph.nodes())} nodes, {len(graph.edges())} edges")

@api_router.get("/")
async def root():
    return {"message": "Emergency Vehicle Routing System API"}

@api_router.get("/network/info")
async def get_network_info():
    """Get information about the road network"""
    if graph is None:
        raise HTTPException(status_code=503, detail="Road network not loaded")
    
    return {
        "city": "Liverpool, UK",
        "num_nodes": len(graph.nodes()),
        "num_edges": len(graph.edges()),
        "network_type": "drive"
    }

@api_router.get("/traffic/realtime")
async def get_realtime_traffic():
    """Get real-time traffic data"""
    # Liverpool bounding box
    bbox = (53.4084, -2.9916, 53.4108, -2.9850)
    
    loop = asyncio.get_event_loop()
    traffic_data = await loop.run_in_executor(None, data_module.get_realtime_traffic, bbox)
    
    return {
        "status": "success",
        "data": traffic_data,
        "source": "TomTom API" if tomtom_api_key else "Mock Data"
    }

@api_router.post("/route/optimize", response_model=OptimizedRoute)
async def optimize_route(request: RouteRequest):
    """Main endpoint: Optimize emergency vehicle route"""
    if graph is None:
        raise HTTPException(status_code=503, detail="Road network not loaded")
    
    try:
        logger.info(f"Route request: {request.origin} -> {request.destination}, vehicle: {request.vehicle_type}")
        
        # Find nearest nodes to origin and destination
        start_node = ox.distance.nearest_nodes(graph, request.origin.lon, request.origin.lat)
        end_node = ox.distance.nearest_nodes(graph, request.destination.lon, request.destination.lat)
        
        logger.info(f"Nearest nodes: {start_node} -> {end_node}")
        
        # Extract corridor
        corridor_graph = route_optimizer.extract_corridor(graph, start_node, end_node, corridor_width=5)
        
        # If corridor is empty or too small, use full graph
        if len(corridor_graph.nodes()) < 2:
            logger.warning(f"Corridor too small ({len(corridor_graph.nodes())} nodes), using full graph")
            corridor_graph = graph
        
        # Get historical traffic patterns
        historical_traffic = data_module.get_historical_traffic()
        
        # AI Predictions
        # 1. LSTM: Predict future congestion
        congestion_history = historical_traffic['congestion_levels'][-10:]  # Last 10 hours
        future_congestion = ai_module.predict_congestion_lstm(congestion_history)
        logger.info(f"LSTM predicted congestion: {future_congestion:.2f}")
        
        # 2. Get node features
        node_features = ai_module.get_node_features(corridor_graph)
        
        # 3. GAT: Spatial congestion modeling
        spatial_congestion = ai_module.predict_spatial_congestion_gat(corridor_graph, node_features)
        logger.info(f"GAT spatial congestion computed for {len(spatial_congestion)} nodes")
        
        # 4. GraphSAGE: Infrastructure importance scoring
        importance_scores = ai_module.score_infrastructure_importance_graphsage(
            corridor_graph, node_features, request.vehicle_type
        )
        logger.info(f"GraphSAGE importance scores computed")
        
        # 5. ACO-Q Learning: Route optimization
        optimized_path, path_cost = aco_module.optimize_route(
            corridor_graph, start_node, end_node, 
            spatial_congestion, importance_scores, request.vehicle_type
        )
        logger.info(f"ACO-Q Learning optimized path: {len(optimized_path)} nodes, cost: {path_cost:.2f}")
        
        # 6. Final route optimization
        final_route = route_optimizer.optimize_route(
            graph, optimized_path, spatial_congestion, importance_scores, request.vehicle_type
        )
        
        # Store route in database
        route_doc = final_route.model_dump()
        route_doc['timestamp'] = None  # Will be set by MongoDB
        await db.routes.insert_one(route_doc)
        
        logger.info(f"Route optimized: {final_route.total_distance:.2f}m, {final_route.total_time:.2f}s")
        
        return final_route
        
    except Exception as e:
        logger.error(f"Route optimization error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Route optimization failed: {str(e)}")

@api_router.get("/route/history")
async def get_route_history(limit: int = 10):
    """Get recent route history"""
    routes = await db.routes.find({}, {"_id": 0}).sort("timestamp", -1).limit(limit).to_list(limit)
    return {
        "count": len(routes),
        "routes": routes
    }

# Include the router
app.include_router(api_router)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
