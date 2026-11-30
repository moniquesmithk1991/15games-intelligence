import unittest,tempfile,os
from unittest.mock import patch
import settlement_engine
class SettlementTests(unittest.TestCase):
    def test_nonfinal(self):
        r=settlement_engine.settle_batch([{"fixture_id":"a","status":"postponed","score_type":"regulation"}])
        self.assertEqual(r["results"][0]["status"],"blocked")
    def test_empty_analytics(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"FIFTEEN_RESULTS_DB":d+"/test.sqlite"}):
            r=settlement_engine.analytics()
            self.assertEqual(r["verified"],0)
            self.assertIsNone(r["roi"])
            self.assertEqual(r["markets"],{})
