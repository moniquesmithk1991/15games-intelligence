import unittest
from team_identity import unique,resolve_team
class IdentityTests(unittest.TestCase):
    def test_normalization(self):
        self.assertEqual(unique("  EPL ",["epl"]),"epl")
    def test_alias(self):
        self.assertEqual(resolve_team("Leeds United",["Leeds"],True),"Leeds")
    def test_conflict(self):
        with self.assertRaises(ValueError): resolve_team("Leeds United",["Leeds","Leeds United"],True)
    def test_no_cross_league(self):
        with self.assertRaises(ValueError): resolve_team("Leeds United",["Leeds"],False)
    def test_no_fuzzy(self):
        with self.assertRaises(ValueError): unique("Manchester",["Manchester City","Manchester United"])
