import xml.etree.ElementTree as ET
import math

def generate_intersection(num_approaches, filename="simple"):
    # 1. Create Nodes
    nodes = ET.Element("nodes")
    ET.SubElement(nodes, "node", id="center", x="0.0", y="0.0", type="priority")
    
    outer_nodes = []
    for i in range(num_approaches):
        angle = (2 * math.pi * i) / num_approaches
        x = 100 * math.cos(angle)
        y = 100 * math.sin(angle)
        node_id = f"node_{i}"
        ET.SubElement(nodes, "node", id=node_id, x=str(x), y=str(y), type="dead_end")
        outer_nodes.append(node_id)
    
    # 2. Create Edges
    edges = ET.Element("edges")
    for i, node_id in enumerate(outer_nodes):
        # We use 'attrib' dictionary to safely write the 'from' attribute
        ET.SubElement(edges, "edge", attrib={
            "id": f"in_{i}", "from": node_id, "to": "center", 
            "priority": "1", "numLanes": "1", "speed": "13.89"
        })
        ET.SubElement(edges, "edge", attrib={
            "id": f"out_{i}", "from": "center", "to": node_id, 
            "priority": "1", "numLanes": "1", "speed": "13.89"
        })
    
    # 3. Write to XML files
    for element, fname in [(nodes, f"{filename}.nod.xml"), (edges, f"{filename}.edg.xml")]:
        tree = ET.ElementTree(element)
        ET.indent(tree, space="    ")
        tree.write(fname, encoding="UTF-8", xml_declaration=True)
        
    print(f"✅ Generated {num_approaches}-way intersection network files.")

# Generate a 4-way intersection
generate_intersection(4, "simple")
