import unittest
from fixture_predictions import preview
class FixturePreviewTests(unittest.TestCase):
    def test_mixed_batch(self):
        f=dict(league="L",home="A",away="B",kickoff="2030-01-01T12:00:00Z")
        def fake(l,h,a,k):
            if h=="Unknown": raise ValueError("Unknown")
            return {"markets":{"Draw":{"probability":.25}}}
        r=preview([f,dict(f,home="Unknown")],fake)
        self.assertEqual((r["analyzed"],r["blocked"]),(1,1))
        self.assertFalse(r["archived"])
        self.assertFalse(r["publishable"])
    def test_limit(self):
        with self.assertRaises(ValueError): preview([{}]*51)
