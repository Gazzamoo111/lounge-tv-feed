from datetime import datetime,timezone,timedelta
import unittest, tempfile, gzip, json, io
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET
import refresh_epg as r

now=datetime(2026,12,15,tzinfo=timezone.utc)
def row(a,b,title='Show'):
    a,b=[now+timedelta(hours=x) for x in (a,b)]
    return a,b,f'<programme channel="x" start="{a:%Y%m%d%H%M%S} +0000" stop="{b:%Y%m%d%H%M%S} +0000"><title>{title}</title></programme>'
class Week(unittest.TestCase):
    def test_overlap(self):
        self.assertEqual(r.days([row(-1,2),row(1,3),row(24,168),row(170,180)],now),[10800]+[86400]*6)
    def test_outage(self):
        old=[row(-1,1),row(1,6)]
        self.assertEqual(r.merge_schedule([],old),old)
    def test_correction(self):
        self.assertEqual(r.merge_schedule([row(1,3)],[row(0,1),row(1,2),row(2,4),row(4,6)]),[row(1,3),row(0,1),row(4,6)])
    def test_gap(self):
        self.assertEqual(r.days(r.merge_schedule([row(0,10),row(13,168)],[row(10,13)]),now),[86400]*7)
    def test_window(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'g.gz'
            xml='<tv>'+''.join(row(i,i+1)[2] for i in range(200))+row(12,14,'TBA')[2]+'</tv>'
            path.write_bytes(gzip.compress(xml.encode()))
            with patch.object(r,'fetch',return_value=(path,'downloaded')):
                got=r.download_events(dict(id='x',url='https://example.org'),{'x'},temp,now)
            self.assertEqual(len(got['x']),192)
    def test_denominator(self):
        output=io.StringIO()
        with redirect_stdout(output):
            lost,better=r.audit({1,2,3,4},{1:'a',2:'a',3:'b'},{'b':[row(0,168)]},{'a':[row(0,168)]},now,{'a':('1',1),'b':('2',2)})
        self.assertEqual((lost,better),(1,{'a'}))
        self.assertEqual(json.loads(output.getvalue().splitlines()[1].split(' ',1)[1])['all_airtime_pct'],[50]*7)
    def test_readonly(self):
        with patch.dict(r.os.environ,LTV_WEEK_AUDIT='1'):
            with self.assertRaises(RuntimeError):r.publish(None,now)
    def test_build(self):
        catalogue=[{} for _ in range(14717)]
        mappings=[]
        for i in range(3235):
            gid=str(i%2849)
            catalogue[i]=dict(epg_channel_id=gid,stream_id=i)
            mappings.append(dict(playlist_index=i,matched_tvg_id=gid,source='test',source_id=gid,channel_name='Demo'))
        events={str(i):[row(0,1),row(1,2)] for i in range(2849)}
        events['0']=[row(i,i+1) for i in range(192)]+[row(0,1)]
        assets,count=r.build_assets([dict(id='test')],mappings,catalogue,now,lambda *_:events)
        self.assertEqual(count,2848*2+192)
        self.assertEqual(len(ET.fromstring(gzip.decompress(assets['epg/guide.xml.gz'])).findall('programme')),count)
        self.assertEqual(len(json.loads(gzip.decompress(assets['epg/short/0.json']))['epg_listings']),60)
from refresh_epg import clean_xml
class Feeds(unittest.TestCase):
    def test_xml(self):
        self.assertEqual(clean_xml(b'A & B &amp; C &#x2F; \x00'),b'A &amp; B &amp; C &#x2F; ')
    def test_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'bad.gz'
            xml='<tv>'+row(0,1,'R&B')[2]+'</tv>'
            with patch.object(r,'fetch',return_value=(path,'downloaded')):
                path.write_bytes(gzip.compress(xml.encode()))
                data=r.download_events(dict(id='x',url='https://example.org'),{'x'},temp,now)
                self.assertEqual(ET.fromstring(data['x'][0][2]).findtext('title'),'R&B')
                path.write_bytes(gzip.compress(xml[:-5].encode()))
                with self.assertRaises(ET.ParseError):
                    r.download_events(dict(id='x',url='https://example.org'),{'x'},temp,now)
    def test_sample_catalogue(self):
        from contextlib import redirect_stdout
        from io import StringIO
        output=StringIO()
        catalogue=[{} for _ in range(14717)]
        mappings=[]
        for i in range(3235):
            gid='Test'+str(i%2849)+'.nz'
            catalogue[i]=dict(epg_channel_id=gid,stream_id=i)
            mappings.append(dict(playlist_index=i,matched_tvg_id=gid,source='source',source_id=gid,channel_name='Demo'))
        events={'Test'+str(i)+'.nz':[row(-1,1),row(1,3)] for i in range(2849)}
        visible={0:catalogue[0],1:catalogue[1]}
        def feed(src,keys):
            if src['id']=='source':
                return events
            return {'Test0.nz':[row(2,4),row(4,9)],'Test1.au':[row(4,9)]}
        with patch.dict(r.os.environ,LTV_WEEK_AUDIT='1'),redirect_stdout(output):
            assets,count=r.build_assets([dict(id='source')],mappings,catalogue,now,feed,visible=visible)
        self.assertEqual(count,2849*2+1)
        self.assertIn('WEEK_EXACT_BACKFILL',output.getvalue())
        assets,count=r.build_assets([dict(id='source')],mappings,catalogue,now,feed,visible=visible)
        self.assertEqual(count,2849*2)
    def test_nz(self):
        self.assertEqual(r.nz_label("NZ | Sky Sport 1 HD"), "skysport1")
        self.assertNotEqual(r.nz_label("Sky Sport 10"),r.nz_label("Sky Sport 1"))
        self.assertNotEqual(r.nz_label("Three +1"),r.nz_label("Three"))
        self.assertEqual(r.nz_label("Whakaata Māori"),r.nz_label("Maori TV"))
    def test_sky(self):
        self.assertEqual(r.nz_label("SKY SPORTS NZ PL"),r.nz_label("Sky Sport 8 Premier League"))
        self.assertEqual(r.nz_label("Sky Sports NZ 1"),"skysport1")
        self.assertNotEqual(r.nz_label("Sky Sports NZ Select"),r.nz_label("Sky Sport 8 Premier League"))
    def test_ambiguous(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"nz.xml"
            path.write_text('<tv><channel id="x"><display-name>Three</display-name></channel><channel id="y"><display-name>Three</display-name></channel>'+row(0,1)[2]+'</tv>')
            with patch.object(r,'fetch',return_value=(path,"downloaded")):
                self.assertFalse(r.nz_candidate({1:dict(name='Three',category_id=1)},{1:'abc'},now))
class FurtherCoverage(unittest.TestCase):
    def test_boundary_repair(self):
        old=[row(0,3),row(3,6),row(7,9),row(9,48)]
        donor=[row(3,5),row(5,9)]
        self.assertEqual(r.bridge(old,donor,now),[old[0],*donor,old[-1]])
    def test_no_clipping(self):
        old=[row(0,4),row(6,48)]
        self.assertEqual(r.bridge(old,[row(3,7)],now),old)
    def test_conflict(self):
        old=[row(0,3),row(4,48)]
        self.assertEqual(r.bridge(old,[row(0,3,'Different'),row(3,4)],now),old)
    def test_direction(self):
        self.assertFalse(r.extra_labels('HBO West','us') & r.extra_labels('HBO East','us'))
        self.assertFalse(r.extra_labels('Film4 +1','uk') & r.extra_labels('Film4','uk'))
    def test_abbreviations(self):
        self.assertTrue(r.extra_labels('Fox Sports 1 HD','us') & r.extra_labels('FS1.us','us'))
        self.assertTrue(r.extra_labels('Sky Sports Plus','uk') & r.extra_labels('SkySp+','uk'))

    def test_9now_state(self):
        self.assertEqual(r.extra_labels('9Now 9Gem NSW','au'),{'9gemsydney'})
        self.assertEqual(r.extra_labels('9Now 9Gem VIC','au'),{'9gemmelbourne'})
    def test_prefixes(self):
        self.assertEqual(r.extra_labels('TV | TV Land','us'),{'tvland'})
        self.assertEqual(r.extra_labels('Sky Sports Premier League HEVC','uk'),r.extra_labels('Sky Sports PL','uk'))
        self.assertFalse(r.extra_labels('Sky Sports PL','uk') & r.extra_labels('Sky Sports Plus','uk'))
    def test_regional_dry_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'guide'
            for extra, count in [('',1),('<channel id="y"><display-name>9Gem Sydney</display-name></channel>',0)]:
                path.write_text('<tv><channel id="x"><display-name>9Gem Sydney</display-name></channel>'+extra+row(-1,48)[2]+'</tv>')
                visible={1:dict(category_id=2,name='9Now 9Gem NSW'),2:dict(category_id=2,name='9Now 9Gem VIC'),3:dict(category_id=2,name='9Now 9Gem NSW')}
                with patch.object(r,'fetch',return_value=(path,'downloaded')),patch.object(r,'REGIONAL_FEEDS',{'au-fixture':'unused'}):
                    data=r.regional(visible,{1:'a',2:'b'},{},now)['au-fixture']
                    self.assertEqual(set(data),{('extra',1)} if count else set())
    def test_no_sports_cross_region(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'guide'
            path.write_text('<tv><channel id="x"><display-name>Premier Sports 1</display-name></channel>'+row(-1,48)[2]+'</tv>')
            with patch.object(r,'fetch',return_value=(path,'downloaded')),patch.object(r,'REGIONAL_FEEDS',{'uk-fixture':'unused'}):
                data=r.regional({1:dict(category_id=4,name='NOW HK Premier Sports 1')},{1:'a'},{},now)
                self.assertFalse(data.get('uk-fixture'))

class International(unittest.TestCase):
    def test_region(self):
        self.assertEqual(r.market(dict(category_id=3),'a.us',None),'uk')
        self.assertEqual(r.market(dict(category_id=11),'HBO.us',None),'us')
        self.assertEqual(r.market(dict(category_id=13,name='AU: ABC Kids'),None,None),'au')
        self.assertIsNone(r.market(dict(category_id=11,name='Cinema'),None,None))
    def test_variants(self):
        self.assertEqual(r.simplify('UK | Sky Sports F1 HD'),'skysportsf1')
        self.assertNotEqual(r.simplify('Film4 +1'),r.simplify('Film4'))
        self.assertNotEqual(r.simplify('HBO West'),r.simplify('HBO East'))
    def test_backfill(self):
        self.assertEqual(r.days(r.improve([row(-1,3),row(4,5)], [row(3,4),row(5,168)],now),now),[86400]*7)
        self.assertEqual(r.improve([row(0,1)], [row(.5,1.5)],now),[row(0,1)])
    def test_ambiguous_display_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'guide'
            p.write_text('<tv><channel id="x"><display-name>Sky News</display-name></channel><channel id="y"><display-name>Sky News</display-name></channel>'+row(0,1)[2]+'</tv>')
            with patch.object(r,'fetch',return_value=(p,'downloaded')),patch.object(r,'REGIONAL_FEEDS',{'uk-fixture':'unused'}):
                data=r.regional({1:dict(category_id=3,name='Sky News')},{},{},now)
                self.assertEqual(data,{'uk-fixture':{}})

class Supplier(unittest.TestCase):
    def test_empty_coverage_in_denominator(self):
        from score_supplier import score
        rows=[dict(stream_id=str(i),category='US',current_id='a',supplier_id=k) for i,k in enumerate(['b',''])]
        result=score(rows,{'b':[row(0,168)]},{'a':[row(0,24)]},now)['US']
        self.assertEqual(result['all_168h'],1)
        self.assertEqual(result['combined_pct'],57.14)
        self.assertEqual(result['missing'],1)
        self.assertEqual(result['day7_pct'],50)
        with self.assertRaises(ValueError):score(rows*2,{},{},now)
    def test_us_market(self):
        self.assertIn('market:abcatlanta',r.aliases('ABC 2 Atlanta GA WSB','us',True))
        self.assertNotIn('market:abcatlanta',r.aliases('NBC Atlanta','us',True))
    def test_au_market(self):
        self.assertIn('abcsydney',r.aliases('ABC TV NSW','au'))
        self.assertNotIn('abcsydney',r.aliases('ABC TV VIC','au'))
        self.assertNotEqual(r.aliases('SBS VIC','au'),r.aliases('SBS NSW','au'))

class Core(unittest.TestCase):
    def measure(self,rows):
        return r.coverage48({1:{'category_id':2}},{1:'x'},{'x':rows},now)
    def test_boundary(self):
        result=self.measure([row(-1,2),row(2,48)])
        self.assertEqual(result['mapped'],[1,1,1,1,1,1,0,0,172800,86400,1])
        self.assertEqual(r.check48(result),[])
    def test_gap(self):
        g=self.measure([row(-2,16),row(16.5,75)])
        self.assertEqual(g['linear'][3:9],[0,0,0,1,0,171000])
        self.assertIn('mapped 48h',r.check48(g))
    def test_late(self):
        self.assertEqual(self.measure([row(48,168)])['mapped'][5:8],[0,0,1])
    def test_unlinked(self):
        d=r.coverage48({1:{'category_id':1},2:{'category_id':1},3:{'category_id':25}},
                       {1:'x'},{'x':[row(0,3),row(3,48)]},now)
        self.assertEqual([d[k][0] for k in ['mapped','linear','all']],[1,2,3])
        self.assertIn('linear inventory',r.check48(d))
    def test_shorter_gap(self):
        old=[row(0,2),row(2,8),row(9,50),row(51,110)]
        new=[row(0,2),row(2,12),row(12,50)]
        improved=r.improve(old,new,now)
        self.assertEqual(self.measure(improved)['all'][5],1)
        self.assertIn(old[-1],improved)
    def test_no_publish(self):
        with patch.dict(r.os.environ,clear=True):
            with self.assertRaises(RuntimeError):r.publish(None,now)
    def test_hold(self):
        import check_48h
        self.assertTrue(check_48h.blockers({}))
        g=self.measure([row(-1,2),row(2,48)])
        evidence=dict(CORE_ACTIVE=g,CORE_TEST=g,WEEK_COMPARE={'regressed_streams':0},
                      EPG_RECOVERY_COVERAGE={'visible_regressions':0},WEEK_STORAGE={'exceeds_budget':False},
                      EPG_RECOVERY_STAGED={'programmes':2})
        self.assertEqual(check_48h.blockers(evidence),[])
        evidence['CORE_TEST']=self.measure([row(1,48)])
        self.assertTrue(check_48h.blockers(evidence))

if __name__=='__main__':unittest.main()
