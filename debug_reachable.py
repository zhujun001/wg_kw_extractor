# -*- coding: utf-8 -*-
"""调试可达格：使用用户指定的 battlefield_data.json"""
import json
import sys
from pathlib import Path

# 支持从命令行传入路径，或使用默认
BF_PATH = sys.argv[1] if len(sys.argv) > 1 else r"c:\Users\zhujun\Downloads\battlefield_data.json"

sys.path.insert(0, str(Path(__file__).parent))

from wargame.session import create_session_from_battlefield
from wargame.commands import _cell_distance
from wargame.api import WargameAPI

with open(BF_PATH, encoding="utf-8") as f:
    bf = json.load(f)

# 确保有 grid_type
if "grid_type" not in bf:
    bf["grid_type"] = "hex"
    print("(已补全 grid_type: hex)")

session = create_session_from_battlefield(bf)
print("grid_type:", session.grid_type)
print()

# 找红方 1坦克连
tank_cell = None
tank_uid = None
for cid, cell in session.cells.items():
    for u in cell.get("units", []):
        if u.get("name") == "1坦克连" and u.get("party") == "red":
            tank_cell = cid
            tank_uid = u.get("id") or u.get("name")
            break
    if tank_cell:
        break

if not tank_cell:
    print("未找到红方 1坦克连")
    sys.exit(1)

print("1坦克连 cell_id:", tank_cell, "unit_id:", tank_uid)
print()

# 检查目标格
cells_check = ["3,0", "3,1", "3,2", "2,0", "2,1", "2,2"]
print("从", tank_cell, "的六边形距离 (hex) 与曼哈顿距离 (square):")
for c in cells_check:
    d_hex = _cell_distance(tank_cell, c, "hex")
    d_sq = _cell_distance(tank_cell, c, "square")
    in_map = c in session.cells
    has_enemy = session._has_valid_occupier(c, "blue") if in_map else False
    print(f"  {c}: hex={d_hex}, manhattan={d_sq}, in_map={in_map}, enemy={has_enemy}")

print()
api = WargameAPI(session)
reachable = api.get_reachable_cells("red", tank_uid)
print("可达格 (reachable_cells):")
for c in cells_check:
    print(f"  {c}: reachable={c in reachable}")
print("总可达格数:", len(reachable))
