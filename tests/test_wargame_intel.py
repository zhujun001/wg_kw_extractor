"""
战场迷雾与情报 单元测试
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wargame.intel import (
    IntelView,
    get_cell_intel_level,
    get_unit_estimate,
    get_visible_units,
    update_intel,
    INTEL_UNKNOWN,
    INTEL_APPROX_AREA,
    INTEL_ESTIMATE,
)


class TestIntelView(unittest.TestCase):
    def test_cell_intel(self):
        v = IntelView("red")
        self.assertEqual(v.get_cell_intel_level("0,0"), INTEL_UNKNOWN)
        v.set_cell_intel("0,0", INTEL_APPROX_AREA)
        self.assertEqual(v.get_cell_intel_level("0,0"), INTEL_APPROX_AREA)

    def test_update_from_recon(self):
        v = IntelView("red")
        v.update_from_recon({"0,0", "1,1"})
        self.assertEqual(v.get_cell_intel_level("0,0"), INTEL_APPROX_AREA)


class TestUpdateIntel(unittest.TestCase):
    def test_update_intel_recon(self):
        views = {"red": IntelView("red"), "blue": IntelView("blue")}
        update_intel(views, recon_results={"red": {"0,0", "0,1"}})
        self.assertEqual(get_cell_intel_level("red", "0,0", views), INTEL_APPROX_AREA)
        self.assertEqual(get_cell_intel_level("blue", "0,0", views), INTEL_UNKNOWN)
