"""
补给与后勤模块单元测试
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wargame.session import create_session_from_battlefield
from wargame.supply import (
    apply_logistics_level_update,
    apply_supply_consumption,
    apply_supply_replenishment,
    apply_supply_zero_decay,
    get_supply_consumption,
)


def _load_battlefield():
    path = Path(__file__).parent / "data" / "battlefield_data.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class TestSupplyConsumption(unittest.TestCase):
    """补给消耗测试"""

    def test_get_supply_consumption_attacking(self):
        unit = {"type": "tank", "number": 100, "authorized_number": 100, "status": "attacking"}
        c = get_supply_consumption(unit)
        self.assertGreater(c, 0)
        self.assertEqual(c, 150 * 1.0)  # tank base 150, attacking mult 1.0

    def test_get_supply_consumption_standby(self):
        unit = {"type": "infantry", "number": 100, "authorized_number": 100, "status": "ready_for_combat"}
        c = get_supply_consumption(unit)
        self.assertLess(c, 50)  # infantry 50 * 0.2 = 10

    def test_get_supply_consumption_defending_attacked(self):
        unit = {"type": "tank", "number": 100, "authorized_number": 100, "status": "defending"}
        c_attacked = get_supply_consumption(unit, cell_was_attacked=True)
        c_not = get_supply_consumption(unit, cell_was_attacked=False)
        self.assertGreater(c_attacked, c_not)
        self.assertEqual(c_attacked, 150 * 0.8)
        self.assertEqual(c_not, 150 * 0.5)


class TestSupplyIntegration(unittest.TestCase):
    """补给流程集成测试"""

    def test_apply_supply_consumption_reduces_supplies(self):
        bf = _load_battlefield()
        session = create_session_from_battlefield(bf)
        units = [u for u in session._real_units.values() if u.get("status") != "destroyed"]
        self.assertGreater(len(units), 0)
        unit = units[0]
        old_supply = float(unit.get("supplies", 1000))
        apply_supply_consumption(session, set())
        new_supply = float(unit.get("supplies", 0))
        self.assertLess(new_supply, old_supply)

    def test_logistics_level_max_preserved(self):
        bf = _load_battlefield()
        session = create_session_from_battlefield(bf)
        for cell in session.cells.values():
            self.assertIn("logistics_level_max", cell)
            self.assertEqual(cell["logistics_level_max"], cell.get("logistics_level", 0.5))

    def test_units_get_default_supplies(self):
        bf = _load_battlefield()
        session = create_session_from_battlefield(bf)
        for unit in session._real_units.values():
            self.assertTrue("supplies" in unit or "supply" in unit)
