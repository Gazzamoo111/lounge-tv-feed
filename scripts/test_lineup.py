import unittest
import lineup as app

class Guide(unittest.TestCase):
    def setUp(self):
        self.groups=[dict(category_id=c,category_name=c) for c in app.MENU]
        self.rows=[]
        for c in app.MENU:self.add(c,'Test '+c)
    def add(self,c,name):
        n=len(self.rows)+1
        self.rows.append(dict(name=name,category_id=c,stream_id=n,num=n,epg_channel_id='test'+str(n),direct_source=''))
    def make(self):
        return app.compile_lineup(self.groups,self.rows)
    def test_stable(self):
        self.add('4','UK | NOW HK Premier Sports 2')
        self.add('13','UK | 24/7 Kids 10')
        self.add('11','US | HBO East')
        menu,rows,buckets=self.make()
        self.assertEqual((menu,rows,buckets),app.compile_lineup(menu,rows))
        self.assertEqual(len(buckets['8']),2)
        self.assertEqual(len(buckets['23']),2)
    def test_standby(self):
        self.add('1','Sky Sport 2 FHD')
        self.add('1','Sky Sports NZ 2')
        self.add('4','Sky Sports Football')
        b=self.make()[2]
        h=app.curate(b)
        self.assertEqual(len(h),1)
        self.assertFalse(h[0]['automatic'])
        self.assertEqual(b['1'][0]['name'],'Sky Sport 2 NZ')
        self.assertEqual(h[0]['primary'],b['1'][0]['stream_id'])
        self.assertEqual(len(b['4']),2)
        self.assertFalse(app.curate(b))
    def test_menu(self):
        self.assertEqual(list(app.MENU)[:3],['1','2','13'])
        self.assertEqual(app.MENU['13'],'🧸 Kids and Family')
        self.assertFalse(any('&' in name for name in app.MENU.values()))
        self.assertEqual(list(app.MENU)[-1], '25')
    def test_order(self):
        self.add('1','NZ | Sky Sport 10')
        self.add('1','NZ | Sky Sport 2')
        self.add('1','NZ | TVNZ 1')
        self.assertEqual([x['name'] for x in self.make()[2]['1']][:3],['TVNZ 1','Sky Sport 2','Sky Sport 10'])
    def test_keep(self):
        self.add('4','UK | Sky Sports F1 +1')
        self.add('4','UK | Sky Sports F1')
        self.add('4','UK | Premier Sports 1 Ireland')
        self.add('4','UK | Sky Sports F1 HEVC')
        self.assertEqual(len(self.make()[2]['4']),5)
    def test_event_order(self):
        for name in ['US | Match 90','US | Match 2','US | Match 2']:self.add('25',name)
        self.assertEqual(self.make()[2]['25'],[x for x in self.rows if x['category_id']=='25'])
    def test_unknown(self):
        self.add('99','New')
        with self.assertRaises(ValueError):self.make()
    def test_collision(self):
        self.add('1','NZ | Three')
        self.add('1','Three')
        self.assertEqual(len({x['name'] for x in self.make()[2]['1']}),3)
    def test_duplicate_id(self):
        self.rows.append(self.rows[0])
        with self.assertRaises(ValueError):self.make()
if __name__=='__main__':unittest.main()
