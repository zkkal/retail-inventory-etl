import unittest
import tempfile
from pathlib import Path
import pandas as pd
from pipeline import ROOT, transform, run, sku, date

class PipelineTests(unittest.TestCase):
    def test_normalization(self):
        self.assertEqual(sku(' ab-101 '),'AB101')
        self.assertEqual(date('11/30/2026'),'2026-11-30')
    def test_transform(self):
        tables,issues=transform(ROOT/'data')
        self.assertEqual(len(tables['products']),3)
        self.assertEqual(len(tables['orders']),3)
        self.assertEqual(len(tables['inventory']),4)
        self.assertEqual(len(issues),7)
        self.assertEqual(tables['orders'][0][5],24)
    def test_repeatable(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            run(ROOT/'data',p,'sqlite')
            first=(p/'stock_risk.csv').read_bytes()
            run(ROOT/'data',p,'sqlite')
            self.assertEqual(first,(p/'stock_risk.csv').read_bytes())
            df=pd.read_csv(p/'stock_risk.csv')
            self.assertEqual(len(df),4)
            self.assertEqual(df.reorder_gap.sum(),41)
