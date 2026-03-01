import json
import subprocess
import time

def get_ui_tree():
    timestamp = int(time.time() * 1000)
    remote_path = f"/data/local/tmp/layout_{timestamp}.json"
    
    # Dump
    cmd_dump = ["hdc", "-t", "127.0.0.1:5555", "shell", "uitest", "dumpLayout", "-p", remote_path]
    subprocess.run(cmd_dump, capture_output=True)
    
    # Read
    cmd_cat = ["hdc", "-t", "127.0.0.1:5555", "shell", "cat", remote_path]
    res = subprocess.run(cmd_cat, capture_output=True, text=True, encoding="utf-8")
    
    # Cleanup
    cmd_rm = ["hdc", "-t", "127.0.0.1:5555", "shell", "rm", remote_path]
    subprocess.run(cmd_rm, capture_output=True)
    
    return res.stdout

def parse_tree(node, elements):
    attr = node.get("attributes", {})
    text = attr.get("text", "") or attr.get("description", "") or attr.get("hint", "")
    bounds = attr.get("bounds", "")
    type_ = attr.get("type", "")
    
    if bounds and bounds != "[0,0][0,0]":
        try:
            b1, b2 = bounds.split("][")
            x1, y1 = map(int, b1[1:].split(","))
            x2, y2 = map(int, b2[:-1].split(","))
            
            cx = int((x1 + x2) / 2 / 1320 * 1000)
            cy = int((y1 + y2) / 2 / 2856 * 1000)
            
            if text:
                elements.append((text, cx, cy))
            elif type_ == "Image":
                # sometimes images are clickable without text, let's see them
                elements.append((f"[{type_}]", cx, cy))
        except Exception:
            pass

    for child in node.get("children", []):
        parse_tree(child, elements)

raw = get_ui_tree()
data = json.loads(raw)
elements = []
parse_tree(data, elements)

for t, x, y in elements:
    print(f"[{x}, {y}] {t}")
