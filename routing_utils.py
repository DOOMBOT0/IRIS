"""
Utility functions for routing: graph loading, node finding, weight updates, and A* routing.
"""
import osmnx as ox
import networkx as nx
from geopy.distance import geodesic
import pickle

# Global graph variable (loaded once)
_road_graph = None

def get_road_graph():
    """Load the road network graph (preserves data types)"""
    global _road_graph
    if _road_graph is None:
        print("📂 Loading road network graph...")
        with open('kathmandu_road_network.pkl', 'rb') as f:
            _road_graph = pickle.load(f)
        print(f"✅ Graph loaded: {len(_road_graph.nodes)} nodes, {len(_road_graph.edges)} edges")
    return _road_graph

def find_nearest_osm_node(lat, lon, graph=None):
    """
    Find the OSM node closest to the given GPS coordinates.
    """
    if graph is None:
        graph = get_road_graph()
    
    target_point = (lat, lon)
    min_distance = float('inf')
    nearest_node = None
    
    for node, data in graph.nodes(data=True):
        node_point = (data['y'], data['x'])
        distance = geodesic(target_point, node_point).meters
        
        if distance < min_distance:
            min_distance = distance
            nearest_node = node
    
    return nearest_node

def update_edge_weights_for_intersection(intersection_node, density_score, graph=None):
    """
    Update edge weights connected to an intersection based on traffic density.
    """
    if graph is None:
        graph = get_road_graph()
    
    # Congestion multiplier: 0% = 1x, 50% = 3x, 100% = 5x
    congestion_multiplier = 1.0 + (float(density_score) / 100.0) * 4.0
    
    # Update all edges connected to this intersection
    for neighbor in graph.neighbors(intersection_node):
        for key in graph[intersection_node][neighbor]:
            edge_data = graph[intersection_node][neighbor][key]
            
            # Get base travel time (ensure it's a float)
            base_time = edge_data.get('base_weight', edge_data.get('weight', 1.0))
            
            # Ensure base_time is a number
            try:
                base_time = float(base_time)
            except (ValueError, TypeError):
                base_time = 1.0
            
            # Apply congestion multiplier
            edge_data['weight'] = float(base_time * congestion_multiplier)

def find_fastest_route(start_lat, start_lon, end_lat, end_lon, graph=None):
    """
    Find the fastest route between two GPS coordinates using A* algorithm.
    """
    if graph is None:
        graph = get_road_graph()
    
    # Find nearest OSM nodes
    start_node = find_nearest_osm_node(start_lat, start_lon, graph)
    end_node = find_nearest_osm_node(end_lat, end_lon, graph)
    
    if start_node is None or end_node is None:
        return None
    
    try:
        # A* algorithm with weight as cost function
        def heuristic(u, v):
            u_data = graph.nodes[u]
            v_data = graph.nodes[v]
            return geodesic((u_data['y'], u_data['x']), (v_data['y'], v_data['x'])).meters / 1000.0
        
        route_nodes = nx.astar_path(graph, start_node, end_node, heuristic=heuristic, weight='weight')
        
        # Calculate total travel time and distance
        total_time_minutes = 0.0
        total_distance_meters = 0.0
        
        for i in range(len(route_nodes) - 1):
            u = route_nodes[i]
            v = route_nodes[i + 1]
            
            # Get edge data (handle multi-graph)
            edge_data = graph[u][v][0]
            
            # Ensure weights are numbers
            weight = edge_data.get('weight', 0)
            length = edge_data.get('length', 0)
            
            try:
                weight = float(weight)
                length = float(length)
            except (ValueError, TypeError):
                weight = 0
                length = 0
            
            total_time_minutes += weight
            total_distance_meters += length
        
        # Get route coordinates for mapping
        route_coordinates = [
            [graph.nodes[node]['y'], graph.nodes[node]['x']]
            for node in route_nodes
        ]
        
        return {
            'route_nodes': route_nodes,
            'route_coordinates': route_coordinates,
            'estimated_time_minutes': round(total_time_minutes, 2),
            'total_distance_meters': round(total_distance_meters, 2),
            'start_node': start_node,
            'end_node': end_node
        }
    
    except nx.NetworkXNoPath:
        return None
    except Exception as e:
        print(f"❌ Routing error: {e}")
        import traceback
        traceback.print_exc()
        return None

def reset_all_weights(graph=None):
    """Reset all edge weights to their base values"""
    if graph is None:
        graph = get_road_graph()
    
    for u, v, key, data in graph.edges(keys=True, data=True):
        base_weight = data.get('base_weight', data.get('weight', 1.0))
        try:
            data['weight'] = float(base_weight)
        except (ValueError, TypeError):
            data['weight'] = 1.0
