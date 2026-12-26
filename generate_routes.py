import xml.etree.ElementTree as ET

def generate_routes(num_approaches, filename="simple"):
    routes = ET.Element("routes")
    
    ET.SubElement(routes, "vType", id="car", accel="2.6", decel="4.5", 
                 sigma="0.5", length="5", minGap="2.5", maxSpeed="15")
    
    for i in range(num_approaches):
        # Again, using 'attrib' to safely write the 'from' attribute
        ET.SubElement(routes, "flow", attrib={
            "id": f"flow_{i}", "type": "car", 
            "from": f"in_{i}", "to": f"out_{i}", 
            "begin": "0", "end": "3600", "vehsPerHour": "800"
        })
    
    tree = ET.ElementTree(routes)
    ET.indent(tree, space="    ")
    tree.write(f"{filename}.rou.xml", encoding="UTF-8", xml_declaration=True)
    print(f"✅ Generated routes for {num_approaches} approaches.")

generate_routes(4, "simple")
