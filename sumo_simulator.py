import traci
import requests
import time
import os
from datetime import datetime, timezone

API_URL = "http://127.0.0.1:8000/api/v1/telemetry/density"

# Start SUMO (no --remote-port, traci handles it automatically)
sumo_cmd = ["sumo-gui", "-n", "simple.net.xml", "-r", "simple.rou.xml", "--no-step-log", "true"]
traci.start(sumo_cmd)

# Map SUMO edges to IRIS Approaches (clean keys, no trailing spaces)
sumo_mapping = {
    "approach_1": {"sumo_edge": "north_in", "lat": 27.6955, "lon": 85.2985, "edge_id": [123, 456, 0]},
    "approach_2": {"sumo_edge": "south_in", "lat": 27.6955, "lon": 85.2985, "edge_id": [456, 123, 0]},
    "approach_3": {"sumo_edge": "west_in", "lat": 27.6955, "lon": 85.2985, "edge_id": [789, 101, 0]},
    "approach_4": {"sumo_edge": "east_in", "lat": 27.6955, "lon": 85.2985, "edge_id": [101, 789, 0]}
}

print("🚦 SUMO Simulator started. Feeding IRIS backend...")

step = 0
try:
    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
        
        # Send once every 10 simulation steps (about once per second)
        if step % 10 == 0:
            approaches_payload = []
            for app_name, data in sumo_mapping.items():
                # Get vehicle count on the SUMO edge
                count = traci.edge.getLastStepVehicleNumber(data['sumo_edge'])
                # Mock density calculation (vehicles / arbitrary capacity)
                density = min(100.0, (count / 20.0) * 100)
            
                approaches_payload.append({
                    "approach_id": app_name,
                    "lanes": [{"lane_id": f"{app_name}_lane1", "density": round(density, 2), "count": count}],
                    "total_density": round(density, 2),
                    "total_count": count,
                    "graph_edge_id": data['edge_id']
                })

            # Send to backend (same payload as real camera!)
            payload = {
                "intersection_id": "KTM_SUMO_TEST_01",
                "latitude": 27.7172,
                "longitude": 85.3240,
                "approaches": approaches_payload,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        
            try:
                response = requests.post(API_URL, json=payload, timeout=5)
                response.raise_for_status()
                print(f"✅ SUMO Step {step}: Sent {len(approaches_payload)} approaches")
            except Exception as e:
                print(f"❌ Backend error: {e}")

        step += 1
        time.sleep(0.1)
        
except KeyboardInterrupt:
    print("\n🛑 Stopping SUMO...")
finally:
    traci.close()
