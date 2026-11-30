import unittest
from model_engine import analyze
class ModelTests(unittest.TestCase):
    def test_probabilities(self):
        p=analyze(1.5,1.1)["markets"]
        self.assertEqual(len(p),22)
        self.assertTrue(all(0<=v<=1.000000000001 for v in p.values()))
        self.assertAlmostEqual(p["Home win"]+p["Draw"]+p["Away win"],1)
        self.assertAlmostEqual(p["BTTS yes"]+p["BTTS no"],1)
        for k in (1,2,3,4): self.assertAlmostEqual(p[f"Over {k}.5"]+p[f"Under {k}.5"],1)
    def test_symmetry(self):
        p=analyze(1.2,1.2)["markets"]
        self.assertAlmostEqual(p["Home win"],p["Away win"])
    def test_invalid(self):
        for x in (0,6,float("nan")):
            with self.assertRaises(ValueError): analyze(x,1)
if __name__=="__main__": unittest.main()
