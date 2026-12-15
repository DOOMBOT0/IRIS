from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv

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
class DensityData(BaseModel):
    intersection_id: str
    latitude: float
    longitude: float
    density_score: float
    vehicle_count: Optional[int] = 0
    timestamp: Optional[str] = None

class IntersectionResponse(BaseModel):
    intersection_id: str
    latitude: float
    longitude: float
    density_score: float
    vehicle_count: int
    timestamp: str

# --- API ENDPOINTS ---

@app.post("/api/v1/telemetry/density", status_code=201)
async def receive_density_data(data: DensityData):
    try:
        if not data.timestamp:
            data.timestamp = datetime.utcnow().isoformat()
        
        # Use model_dump() instead of dict() for Pydantic v2 compatibility
        document = data.model_dump()
        
        # Insert into MongoDB (upsert: update if exists, insert if new)
        await collection.update_one(
            {"intersection_id": data.intersection_id},
            {"$set": document},
            upsert=True
        )
        
        return {
            "status": "success",
            "message": f"Data for {data.intersection_id} saved successfully",
            "intersection_id": data.intersection_id,
            "density_score": data.density_score
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error saving data: {str(e)}")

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
        cursor = collection.find({}, {"_id": 0})
        results = await cursor.to_list(length=100)
        return results if results else []
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching data: {str(e)}")

@app.get("/api/v1/health")
async def health_check():
    return {"status": "healthy", "service": "IRIS Backend API"}

# --- RUN THE SERVER ---
if __name__ == "__main__":
    import uvicorn
    # FIX: Pass as a string "filename:app_variable" to allow reload=True
    uvicorn.run("backend_server:app", host="0.0.0.0", port=8000, reload=True)
