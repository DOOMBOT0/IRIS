"""
Test script to verify the routing algorithm works correctly.
"""
from routing_utils import get_road_graph, find_fastest_route, find_nearest_osm_node, update_edge_weights_for_intersection
import requests

print("🧪 Testing IRIS Routing System\n")

# Test 1: Load the graph
print("Test 1: Loading road network graph...")
try:
    graph = get_road_graph()
    print(f"✅ Graph loaded: {len(graph.nodes)} nodes, {len(graph.edges)} edges\n")
except Exception as e:
    print(f"❌ Failed to load graph: {e}")
    print("   Make sure you ran 'python setup_road_network.py' first!")
    exit(1)

# Test 2: Find nearest node
print("Test 2: Finding nearest OSM node to Kalimati (27.7172, 85.3240)...")
kalimati_node = find_nearest_osm_node(27.7172, 85.3240, graph)
print(f"✅ Nearest node: {kalimati_node}\n")

# Test 3: Calculate a route (Kalimati to Baneshwor)
print("Test 3: Calculating route from Kalimati to Baneshwor...")
route = find_fastest_route(
    start_lat=27.7172,  # Kalimati
    start_lon=85.3240,
    end_lat=27.6989,    # Baneshwor
    end_lon=85.3447
)

if route:
    print(f"✅ Route found!")
    print(f"   Distance: {route['total_distance_meters']} meters")
    print(f"   Estimated time: {route['estimated_time_minutes']} minutes")
    print(f"   Route passes through {len(route['route_nodes'])} intersections\n")
else:
    print("❌ No route found\n")

# Test 4: Simulate congestion and recalculate
print("Test 4: Simulating heavy traffic at Kalimati (80% density)...")
update_edge_weights_for_intersection(kalimati_node, 80.0, graph)
print("✅ Edge weights updated\n")

print("Test 5: Recalculating route with congestion...")
route_congested = find_fastest_route(
    start_lat=27.7172,
    start_lon=85.3240,
    end_lat=27.6989,
    end_lon=85.3447
)

if route_congested:
    print(f"✅ New route calculated!")
    print(f"   Distance: {route_congested['total_distance_meters']} meters")
    print(f"   Estimated time: {route_congested['estimated_time_minutes']} minutes")
    
    if route_congested['estimated_time_minutes'] > route['estimated_time_minutes']:
        print(f"   ⚠️ Route is slower due to congestion (as expected)")
    print()

# Test 6: Test the API endpoint
print("Test 6: Testing FastAPI routing endpoint...")
try:
    response = requests.post(
        'http://127.0.0.1:8000/api/v1/route',
        json={
            'start_lat': 27.7172,
            'start_lon': 85.3240,
            'end_lat': 27.6989,
            'end_lon': 85.3447
        },
        timeout=5
    )
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ API response received!")
        print(f"   Distance: {data['total_distance_meters']} meters")
        print(f"   Estimated time: {data['estimated_time_minutes']} minutes")
    else:
        print(f"❌ API returned status {response.status_code}")
except Exception as e:
    print(f"❌ API request failed: {e}")
    print("   Make sure backend_server.py is running!")

print("\n✅ All tests completed!")
