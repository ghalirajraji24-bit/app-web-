import unittest
from engine import forecast, portfolio

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.p={'material':'f','today':'2026-12-12','data':{'materials':[{'id':'f','name':'Farine','unit':'kg','stock':90,'min':10}],'recipes':[{'id':'b','ingredients':[{'id':'f','qty':.5}]}],'history':[]},'horizon':7,'lead_min':2,'lead_max':2,'pack':5,'price':10,'target':95,'plans':[{'recipe':'b','day':5,'qty':220}]}
    def test_known_demand(self):
        r=forecast(self.p); self.assertEqual(r['risk'],1); self.assertEqual(r['recommended']['qty'],20); self.assertEqual(r['recommended']['risk'],0); self.assertFalse(r['reliable'])
    def test_urgent_shortage(self):
        self.p['plans'][0]['day']=1; self.assertFalse(forecast(self.p)['target_met'])
    def test_receipt(self):
        self.p['receipts']=[{'material':'f','day':4,'qty':30}]; self.assertEqual(forecast(self.p)['recommended']['qty'],0)
    def test_demo(self):
        self.p['plans']=[];self.p['demo']=True;r=forecast(self.p);self.assertTrue(r['reliable']);self.assertEqual(len(r['p50']),7)
    def test_invalid_lead(self):
        self.p['lead_max']=1
        with self.assertRaises(ValueError): forecast(self.p)

    def test_portfolio_horizons(self):
        p=self.p.copy(); p['plans']=[{'recipe':'b','day':10,'qty':220}]; p['settings']={'f':{'lead_min':2,'lead_max':2,'pack':5,'price':10,'fee':0,'holding':.02}}
        r=portfolio(p)['rows'][0]['forecasts']; self.assertEqual(r['7']['qty'],0); self.assertEqual(r['14']['qty'],20); self.assertEqual(r['30']['qty'],20)
    def test_portfolio_multiple(self):
        p=self.p.copy();p['data']['materials'].append({'id':'s','name':'Sucre','unit':'kg','stock':20,'min':2});p['settings']={m['id']:{'lead_min':2,'lead_max':4,'pack':1,'price':15,'fee':20,'holding':.02} for m in p['data']['materials']};p['demo']=True
        r=portfolio(p);self.assertEqual(len(r['rows']),2);self.assertTrue(all(len(m['forecasts'])==3 for m in r['rows']))

if __name__=='__main__':unittest.main()
