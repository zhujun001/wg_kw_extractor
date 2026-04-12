# -*- coding: utf-8 -*-
"""Debug hex distance and reachable cells"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from wargame.session import create_session_from_battlefield
from wargame.commands import _cell_distance, _odd_r_to_cube, _hex_distance_cube

# Load battlefield - try tests data first (same structure as user's)
bf_path = Path(__file__).parent / "tests" / "data" / "battlefield_data.json"

with open(bf_path) as f:
    bf = json.load(f)

session = create_session_from_battlefield(bf)
print("grid_type:", session.grid_type)
print()

# Find 1坦克连 (red)
tank_cell = None
for cid, cell in session.cells.items():
    for u in cell.get("units", []):
        if u.get("name") == "1坦克连" and u.get("party") == "red":
            tank_cell = cid
            break
    if tank_cell:
        break

print("1坦克连 cell_id:", tank_cell)
print()

# Test distances
cells_check = ["3,0", "3,1", "3,2", "2,0", "2,1", "2,2"]
print("Distance from", tank_cell, "(hex):")
for c in cells_check:
    d_hex = _cell_distance(tank_cell, c, "hex")
    d_man = _cell_distance(tank_cell, c, "square")
    in_map = c in session.cells
    has_enemy = session._has_valid_occupier(c, "blue") if in_map else False
    has_own = session._has_valid_occupier(c, "red") if in_map else False
    print(f"  {c}: hex={d_hex}, manhattan={d_man}, in_map={in_map}, enemy={has_enemy}, own={has_own}")

print()
from wargame.api import WargameAPI
api = WargameAPI(session)
for cid, cell in session.cells.items():
    for u in cell.get("units", []):
        if u.get("name") == "1坦克连" and u.get("party") == "red":
            uid = u.get("id") or u.get("name")
            reachable = api.get_reachable_cells("red", uid)
            attackable = api.get_attackable_cells("red", uid)
            print("Reachable for 1坦克连:")
            for c in cells_check:
                print(f"  {c}: reachable={c in reachable}, attackable={c in attackable}")
            print("Total reachable:", len(reachable))
            break
    else:
        continue
    break
