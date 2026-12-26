from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel
from datetime import datetime, timezone
from typing import Optional
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from routing_utils import get_road_graph, update_edge_weights_for_intersection, find_fastest_route, reset_all_weights, find_nearest_osm_node
from pydantic import BaseModel
from typing import List, Optional
from fastapi import BackgroundTasks


# Load environment variables
load_dotenv()

# --- CONFIGURATION ---
MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
DATABASE_NAME = "iris_traffic_db"
COLLECTION_NAME = "intersection_telemetry"

# Global variables for database connection
client = None
db = None
collection = None

# Modern FastAPI Lifespan Context Manager (Replaces deprecated @app.on_event)
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Connect to MongoDB
    global client, db, collection
    client = AsyncIOMotorClient(MONGODB_URL)
    db = client[DATABASE_NAME]
    collection = db[COLLECTION_NAME]
    print("✅ Connected to MongoDB")
    try:
        get_road_graph()
    except Exception as e:
        print(f"❌ Failed to load road network: {e}")
        print("   Run 'python setup_road_network.py' first to create the graph file")
    yield  # This is where the app runs
    # Shutdown: Close MongoDB connection
    client.close()
    print("❌ Disconnected from MongoDB")

# --- FASTAPI APP INITIALIZATION ---
app = FastAPI(
    title="IRIS Traffic Management Backend",
    description="Backend API for receiving traffic density data and serving dashboard",
    version="1.0.0",
    lifespan=lifespan  # Attach the lifespan manager here
)

# Enable CORS (so your React frontend can talk to this backend)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with your React app's URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- DATA MODELS (Pydantic Schemas) ---
class LaneData(BaseModel):
    lane_id: str
    density: float
    count: int

class ApproachData(BaseModel):
    approach_id: str
    lanes: List[LaneData]
    total_density: float
    total_count: int
    graph_edge_id: Optional[List] = None # [u, v, key]

class DensityPayload(BaseModel):
    intersection_id: str
    latitude: float
    longitude: float
    approaches: List[ApproachData]
    density_score: Optional[float] = None
    vehicle_count: Optional[int] = None
    timestamp: Optional[str] = None

class DensityData(BaseModel):
    intersection_id: str
    latitude: float
    longitude: float
    density_score: float
    vehicle_count: Optional[int] = 0
    timestamp: Optional[str] = None

class IntersectionResponse(BaseModel):
    intersection_id: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    density_score: float
    vehicle_count: int = 0
    timestamp: str
    
class RouteRequest(BaseModel):
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float

class RouteResponse(BaseModel):
    route_coordinates: list
    estimated_time_minutes: float
    total_distance_meters: float
    start_node: int
    end_node: int

# --- API ENDPOINTS ---
_node_cache = {}  # intersection_id -> nearest OSM node

def update_graph_weights_async(data: DensityPayload):
    """Runs in the background so it doesn't block the HTTP response."""
    try:
        graph = get_road_graph()

        # The nearest-node search scans the whole city, so do it once per intersection
        node = _node_cache.get(data.intersection_id)
        if node is None:
            node = find_nearest_osm_node(data.latitude, data.longitude, graph)
            _node_cache[data.intersection_id] = node

        max_density = max((a.total_density for a in data.approaches), default=0)
        mult = 1.0 + (max_density / 100.0) * 4.0
        for neighbor in graph.neighbors(node):
            for edge in graph[node][neighbor].values():
                edge['weight'] = float(edge.get('base_weight', 1.0)) * mult
    except Exception as e:
        print(f"⚠️ Background graph update failed: {e}")

@app.post("/api/v1/telemetry/density", status_code=201)
async def receive_density_data(data: DensityPayload, background_tasks: BackgroundTasks):
    try:
        if not data.timestamp:
            data.timestamp = datetime.now(timezone.utc).isoformat()

        # Compute top-level aggregates the frontend expects
        max_density = max((a.total_density for a in data.approaches), default=0.0)
        total_count = sum(a.total_count for a in data.approaches)

        doc = data.model_dump()
        doc["density_score"] = round(max_density, 2)
        doc["vehicle_count"] = total_count

        await collection.update_one(
            {"intersection_id": data.intersection_id},
            {"$set": doc},
            upsert=True
        )

        background_tasks.add_task(update_graph_weights_async, data)
        return {"status": "success", "message": f"Updated {data.intersection_id}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/intersections/{intersection_id}", response_model=IntersectionResponse)
async def get_intersection_data(intersection_id: str):
    try:
        document = await collection.find_one(
            {"intersection_id": intersection_id},
            {"_id": 0}  # Exclude MongoDB's default _id field
        )
        
        if not document:
            raise HTTPException(status_code=404, detail=f"Intersection {intersection_id} not found")
        
        return document
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching data: {str(e)}")

@app.get("/api/v1/intersections", response_model=list[IntersectionResponse])
async def get_all_intersections():
    try:
        # Only return documents that have valid GPS coordinates.
        # This prevents one malformed/placeholder document from crashing the whole list.
        cursor = collection.find(
            {
                "latitude": {"$exists": True, "$ne": None},
                "longitude": {"$exists": True, "$ne": None}
            },
            {"_id": 0}
        )
        results = await cursor.to_list(length=100)
        return results if results else []
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching data: {str(e)}")

@app.get("/api/v1/health")
async def health_check():
    return {"status": "healthy", "service": "IRIS Backend API"}

@app.post("/api/v1/route", response_model=RouteResponse)
def calculate_route(request: RouteRequest):
    """
    Calculate the fastest route between two points, avoiding congested areas.
    Uses A* algorithm with dynamic edge weights based on real-time traffic density.
    """
    try:
        route_data = find_fastest_route(
            request.start_lat,
            request.start_lon,
            request.end_lat,
            request.end_lon
        )
        
        if route_data is None:
            raise HTTPException(status_code=404, detail="No route found between the specified points")
        
        return route_data
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error calculating route: {str(e)}")

@app.post("/api/v1/traffic/reset")
async def reset_traffic_weights():
    """
    Reset all edge weights to base values (remove congestion effects).
    Useful for testing or when traffic clears.
    """
    try:
        reset_all_weights()
        return {"status": "success", "message": "All edge weights reset to base values"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error resetting weights: {str(e)}")

# --- RUN THE SERVER ---
if __name__ == "__main__":
    import uvicorn
    # FIX: Pass as a string "filename:app_variable" to allow reload=True
    uvicorn.run("backend_server:app", host="0.0.0.0", port=8000, reload=True)
