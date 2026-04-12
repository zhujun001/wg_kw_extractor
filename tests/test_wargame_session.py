"""
推演会话、得分点、胜负 单元测试
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wargame.session import WargameSession, create_session_from_battlefield


class TestScorePoints(unittest.TestCase):
    def setUp(self):
        self.grid = [
            [
                {"units": [], "score_point": False, "score_value": 0},
                {"units": [{"party": "red", "status": "ready_for_combat"}], "score_point": True, "score_value": 10},
            ],
            [
                {"units": [], "score_point": False, "score_value": 0},
                {"units": [{"party": "blue", "status": "ready_for_combat"}], "score_point": True, "score_value": 20},
            ],
        ]
        self.sess = WargameSession(
            grid=self.grid,
            total_turns=10,
            victory_score_threshold=25,
            attacker_side="red",
            defender_side="blue",
        )

    def test_get_score_points_config(self):
        cfg = self.sess.get_score_points_config()
        self.assertIn("0,1", cfg)
        self.assertIn("1,1", cfg)
        self.assertEqual(cfg["0,1"], 10)
        self.assertEqual(cfg["1,1"], 20)

    def test_is_cell_occupied_by_side(self):
        self.assertTrue(self.sess.is_cell_occupied_by_side("0,1", "red"))
        self.assertFalse(self.sess.is_cell_occupied_by_side("0,1", "blue"))
        self.assertTrue(self.sess.is_cell_occupied_by_side("1,1", "blue"))

    def test_update_score_from_captured_points(self):
        added = self.sess.update_score_from_captured_points()
        self.assertEqual(added, 10)
        self.assertEqual(self.sess.attacker_score, 10)
        added2 = self.sess.update_score_from_captured_points()
        self.assertEqual(added2, 0)

    def test_check_victory_ongoing(self):
        self.assertEqual(self.sess.check_victory(), "ongoing")

    def test_check_victory_attacker_win(self):
        self.sess.attacker_score = 25
        self.assertEqual(self.sess.check_victory(), "attacker_win")

    def test_check_victory_defender_win(self):
        self.sess.current_round = 10
        self.sess.attacker_score = 15
        self.assertEqual(self.sess.check_victory(), "defender_win")


class TestCreateFromBattlefield(unittest.TestCase):
    def test_create_session(self):
        data = {
            "grid": [[{"units": [], "score_point": False, "score_value": 0}]],
            "total_turns": 72,
            "attacker_win_score_threshold": 20,
        }
        sess = create_session_from_battlefield(data)
        self.assertEqual(sess.get_max_rounds(), 72)
        self.assertEqual(sess.get_current_round(), 0)
