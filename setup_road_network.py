"""
Script to download and save Kathmandu's road network from OpenStreetMap.
Run this ONCE to create the base graph for routing.
"""
import osmnx as ox
import networkx as nx
import pickle

print("🗺️ Downloading Kathmandu road network from OpenStreetMap...")
print("This may take 1-2 minutes depending on your internet speed.")

# Download the road network
G = ox.graph_from_place('Kathmandu, Nepal', network_type='drive')

print(f"✅ Downloaded graph with {len(G.nodes)} nodes and {len(G.edges)} edges")

# Initialize all edge weights with base travel time
print("⚙️ Initializing edge weights...")

def parse_speed(speed_value):
    """
    Parse speed limit from various OSM formats.
    Returns speed in km/h as a float.
    """
    if speed_value is None:
        return 30.0  # Default fallback
    
    # Handle list (take first value)
    if isinstance(speed_value, list):
        speed_value = speed_value[0] if speed_value else '30'
    
    # Convert to string and clean up
    speed_str = str(speed_value).strip()
    
    # Remove units
    speed_str = speed_str.replace(' km/h', '').replace(' mph', '').replace('kph', '')
    
    # Try to extract numeric value
    try:
        # Handle cases like "30|40" (take first)
        if '|' in speed_str:
            speed_str = speed_str.split('|')[0]
        
        speed = float(speed_str)
        
        # Convert mph to km/h if needed
        if 'mph' in str(speed_value).lower():
            speed = speed * 1.60934
        
        return speed
    except (ValueError, TypeError):
        return 30.0  # Default fallback

for u, v, key, data in G.edges(keys=True, data=True):
    # Get and parse speed limit
    maxspeed = data.get('maxspeed')
    speed_kmh = parse_speed(maxspeed)
    
    # Get length in meters
    length_meters = data.get('length', 0)
    
    # Ensure length is a number
    try:
        length_meters = float(length_meters)
    except (ValueError, TypeError):
        length_meters = 0
    
    # Calculate base travel time in minutes
    # time = distance / speed
    # length is in meters, speed in km/h
    # Convert: (meters / 1000) / (km/h / 60) = minutes
    if speed_kmh > 0 and length_meters > 0:
        base_time_minutes = (length_meters / 1000.0) / (speed_kmh / 60.0)
    else:
        base_time_minutes = 1.0  # Default 1 minute if data is missing
    
    # Store as FLOAT (critical!)
    data['base_weight'] = float(base_time_minutes)
    data['weight'] = float(base_time_minutes)
    data['length'] = float(length_meters)

print("✅ Edge weights initialized")

# Save the graph
filename = 'kathmandu_road_network.pkl'
with open(filename, 'wb') as f:
    pickle.dump(G, f)
print(f"✅ Graph saved to {filename}")

# Print statistics
total_length = sum(float(data.get('length', 0)) for u, v, k, data in G.edges(keys=True, data=True))
print(f"\n📊 Graph Statistics:")
print(f"   Nodes (intersections): {len(G.nodes)}")
print(f"   Edges (road segments): {len(G.edges)}")
print(f"   Total road length: {total_length / 1000:.2f} km")
