"""The shareable pages, on invented people."""
import copy,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import pages,places,settings,stories
from kin_store import Problem,build_graph,references

CITE=[dict(record='S0001',information='primary',evidence='direct')]
def record(i,title,text='',**more):return dict(id=i,title=title,type='census',country='xx',transcription=text,incomplete=True,**more)
class People:
    """Writes claims the short way."""
    def __init__(self):self.all={}
    def add(self,k,name,*claims,**more):
        out=[]
        for n,(field,value,grade,*rest) in enumerate(claims,1):
            c=dict(id=f'{k}/c{n}',field=field,value=value,grade=grade,cites=[dict(record='S0001',information='primary',evidence='direct')],reason='The page says so.',next='Read the next page.')
            if grade=='disproven':c.update(search='All of it.',analysis='It fails.',resolution='Out.')
            out.append(dict(c,**(rest[0] if rest else {})))
        self.all[k]=dict(id=k,name=name,records=['S0001'],claims=out,**more)
def family(kids='probable',extra=()):
    """Two Tarnwick sisters who married two Osterby brothers, and three Tarnwick children who left Port Example."""
    p=People()
    home=('birth_place','Port Example, Oldland','probable')
    p.add('A:1','Pip Osterby',('father','A:2','probable'),('mother','A:3','probable'),recent=True,living=True)
    p.add('A:2','Bram Osterby',('father','A:4','probable'),('mother','A:5','probable'),('spouse','A:3','probable'),('birth_date','1880','probable'))
    p.add('A:3','Wren Tarnwick',('father','A:6','probable'),('mother','A:7','probable'),home,('birth_date','1882-05-04','probable'))
    p.add('A:4','Odo Osterby',('birth_place','Hillsample, Newland','probable'))
    p.add('A:5','Fern Quibble')
    p.add('A:6','Jory Tarnwick',('identity','A:20','possible'))
    p.add('A:7','Sorrel Pettibone')
    p.add('A:8','Lark Tarnwick',('father','A:6','probable'),('mother','A:7','probable'),('spouse','A:9','probable'),home,('residence','Farport, Thirdland','probable',dict(when='1901')))
    p.add('A:9','Corin Osterby',('father','A:4',kids))
    p.add('A:10','Finch Tarnwick',('father','A:6',kids),home,('event','Lost with the ship Marigold','possible',dict(when='1899-02-03')))
    p.add('A:20','Jory Tarnwick',('father','A:21','probable'))
    p.add('A:21','Abel Tarnwick')
    for k,c in extra:p.all[k]['claims'].append(dict(c,id=f"{k}/{c['field']}"))
    data=dict(records={'S0001':record('S0001','Sample roll','Lark Tarnwick, a baker, aged 17. Finch, 14.')},people=p.all,questions={
        'Q001':dict(id='Q001',title='Was old Jory the same man?',status='open',next='Read the 1840 roll.',people=['A:6','A:20'])},
        requests={'L001':dict(id='L001',title='The 1840 roll',to='Sample Archive',asks='A copy',questions=['Q001'],events=[dict(step='sent',date='2026-01-04',by='claude',note='Sent.')])})
    assert not references(data),references(data)
    db,_=build_graph(data)
    return pages.Family(data,db,dict(id='A:1',name='Pip Osterby'))

class Base(unittest.TestCase):
    def setUp(self):
        settings.reset()
        self.addCleanup(settings.reset)
class Countries(Base):
    def test_the_end_of_a_place_and_the_rules_beside_it(self):
        settings.REST['countries']={'Sampleshire':'Oldland'}
        for said,want in (('Port Example, Oldland','Oldland'),('Port Example, Sampleshire','Oldland'),('Sampleton, OH','United States'),('Sampleton, QC','Canada'),
                          ('Port Example, Oldland → Newland','Oldland'),('Port Example, Oldland (settled)','Oldland'),('',None),(None,None)):self.assertEqual(places.country(said),want,said)
    def test_a_guess_is_counted_and_settlers_are_sent_home(self):
        settings.REST['settlers']={'Newland':['Oldland',1700]}
        people=dict(a=dict(birth_place='X, Newland',birth_date='1690'),b=dict(),c=dict(birth_place='Y, Thirdland'))
        self.assertEqual(places.born_in(people,['a','b','c'],dict(b='a',c='b')),(dict(a='Newland',b='Oldland',c='Thirdland'),{'b'}))
        people['a']['birth_date']='1790'
        self.assertEqual(places.born_in(people,['a','b'],dict(b='a'))[0]['b'],'Newland')
    def test_settings_are_checked(self):
        with tempfile.TemporaryDirectory() as d:
            for bad in ({'countries':[]},{'countries':{'a':1}},{'settlers':{'a':['b']}},{'lines':{'a':'Q001'}}):
                (Path(d)/'kin.json').write_text(json.dumps(bad))
                self.assertIn('kin.json',settings.load(d),bad)
            (Path(d)/'kin.json').write_text('{"lines":{"The Tarnwick line":"A:6"},"settlers":{"Newland":["Oldland",1700]}}')
            self.assertIsNone(settings.load(d))

class Pages(Base):
    def test_the_picture_names_nobody(self):
        f=family()
        told=json.dumps(pages.picture(f))
        self.assertNotIn('A:',told)
        for p in f.people.values():
            for word in p['name'].split():self.assertNotIn(word,told)
    def test_nobody_is_shown_surer_than_the_way_to_them(self):
        f=family(extra=[('A:5',dict(field='father',value='A:21',grade='speculative',cites=CITE,reason='A guess.',next='Look.'))])
        self.assertEqual((f.level['A:4'],f.level['A:21']),(2,0))
        self.assertEqual(pages.tree(f,'A:5')['people']['A:5']['f'],['A:21',0])
    def test_the_living_have_no_dates(self):
        f=family()
        self.assertEqual((f.years('A:1'),f.place('A:1'),f.facts('A:1')),('Living','',[]))
    def test_a_line_crosses_to_a_profile_that_may_be_the_same_person(self):
        x=pages.line(family(),'A:3')
        self.assertEqual([s['who'] for s in x['stops']],['A:21','A:20','A:6','A:3'])
        self.assertEqual([s['down'] for s in x['stops']],[2,1,2,2])
        self.assertEqual(x['title'],'The Tarnwick line')
        self.assertIn('One step is not proven: that Jory Tarnwick',x['lede'])
        self.assertEqual([(q['at'],q['id'],q['next']) for q in x['asks']],[('A:6','Q001','Read the 1840 roll.')])
        self.assertEqual(x['waiting'],['The 1840 roll, from Sample Archive. Sent 4 January 2026.'])
        self.assertIsNone(pages.line(family(),'A:9'))
    def test_a_date_and_a_place_known_unequally_are_said_apart(self):
        said=dict(cites=CITE,reason='.',next='.')
        f=family(extra=[('A:9',dict(said,field='birth_date',value='1884',grade='probable')),('A:9',dict(said,field='birth_place',value='Hillsample, Newland',grade='possible'))])
        self.assertEqual([x['short'] for x in f.facts('A:9')],['Born in 1884','Born in Hillsample, Newland (unproven)'])
    def test_dates_are_said_plainly(self):
        for v,want in (('1804-05-06','on 6 May 1804'),('1804-05','in May 1804'),('1780~','about 1780'),('144X~','about the 1440s'),('1780/1781','between 1780 and 1781'),('../1801','before 1801')):self.assertEqual(pages.dated(v),want)
    def test_a_page_is_one_file(self):
        f=family()
        with tempfile.TemporaryDirectory() as d:
            pages.write(dict(title='A & B',colors=pages.colors(f),picture=pages.picture(f)),Path(d)/'x/p.html')
            made=(Path(d)/'x/p.html').read_text()
        self.assertIn('<title>A &amp; B</title>',made)
        for gone in ('/*data*/','/*style*/','/*script*/','http://','https://'):self.assertNotIn(gone,made.replace('http://www.w3.org/2000/svg',''))

class Stories(Base):
    def one(self,f,kind):return next(s for s in stories.find(f) if s['kind']==kind)
    def test_two_siblings_who_married_two_siblings(self):
        s=self.one(family(),'pairs')
        self.assertEqual(set(s['people']),{'A:2','A:3','A:8','A:9'})
        self.assertEqual((s['l'],s['near']),(2,True))
        self.assertEqual(self.one(family('possible'),'pairs')['l'],1)
    def test_half_siblings_are_not_called_siblings(self):
        f=family(extra=[('A:9',dict(field='mother',value='A:21',grade='probable',cites=CITE,reason='.',next='.'))])
        s=self.one(f,'pairs')
        self.assertIn('half-',s['title'])
        self.assertIn('three grandparents',s['lede'])
    def test_a_missing_parent_is_not_taken_for_the_same_one(self):
        s=self.one(family(),'pairs')  # Corin has no mother on file.
        self.assertIn('children of one father',s['title'])
        self.assertNotIn('four',s['lede'])
        self.assertEqual((s['fig']['top']['n'],s['fig']['bottom']['n']) if 'one father married' in s['title'] else (s['fig']['bottom']['n'],s['fig']['top']['n']),('Odo Osterby','Sorrel Pettibone and Jory Tarnwick'))
        ruled=dict(field='mother',value='A:5',grade='disproven',cites=CITE,reason='.',search='.',analysis='.',resolution='.')
        self.assertIn('half-',self.one(family(extra=[('A:9',ruled)]),'pairs')['title'])
        self.assertIn('four grandparents',self.one(family(extra=[('A:9',dict(ruled,grade='probable',next='.'))]),'pairs')['lede'])
    def test_siblings_who_scattered(self):
        s=self.one(family(),'scatter')
        self.assertEqual([(w['n'],w['c']) for w in s['fig']['who']],[('Finch Tarnwick','Lost with the ship Marigold'),('Lark Tarnwick','Thirdland')])
        self.assertEqual(s['title'],'Two siblings, two ways out of Port Example')
    def test_an_event_without_a_place_sends_nobody_abroad(self):
        f=family()
        f.people['A:10']['event'][0]['what']='Died before his wife'
        self.assertEqual([s for s in stories.find(f) if s['kind']=='scatter'],[])
    def test_a_couple_with_one_ancestor(self):
        f=family(extra=[('A:5',dict(field='father',value='A:21',grade='possible',cites=CITE,reason='.',next='.')),
                        ('A:7',dict(field='father',value='A:21',grade='possible',cites=CITE,reason='.',next='.'))])
        s=self.one(f,'loop')
        self.assertEqual((s['people'],s['title'],s['l']),(['A:2','A:3'],'A husband and wife with the same ancestor',1))
    def test_a_sibling_ruled_out_makes_no_story(self):
        self.assertEqual([s for s in stories.find(family('disproven')) if s['kind']=='pairs'],[])
    def test_the_order_is_always_the_same(self):
        a=family()
        b=copy.deepcopy(a.data)
        b['people']=dict(reversed(list(b['people'].items())))
        db,_=build_graph(b)
        self.assertEqual([s['id'] for s in stories.find(a)],[s['id'] for s in stories.find(pages.Family(b,db,dict(id='A:1',name='Pip Osterby')))])

class Writing(Base):
    def setUp(self):
        super().setUp()
        self.f=family('possible')
        self.s=next(s for s in stories.find(self.f) if s['kind']=='scatter')
        self.good=dict(title='Two who left Port Example',lede='Lark went to Thirdland. Finch may have been lost with a ship.',paragraphs=[
            dict(text='Lark Tarnwick was a baker, and lived in Farport in 1901.',facts=['A:8.father.A:6','A:8/c5']),
            dict(text='Finch may have been a brother. He was perhaps lost with the Marigold on 3 February 1899.',facts=['A:10.father.A:6','A:10/c3'])])
    def bad(self,why,**change):
        draft=copy.deepcopy(self.good)
        for k,v in change.items():
            if k in ('p0','p1'):draft['paragraphs'][int(k[1])]['text']=v
            else:draft[k]=v
        self.assertIn(why,'. '.join(stories.faults(self.f,self.s,draft)))
    def test_a_story_inside_its_facts_passes(self):self.assertEqual(stories.faults(self.f,self.s,self.good),[])
    def test_anything_from_outside_is_refused(self):
        self.bad('uses Bristlecombe',p0='Lark Tarnwick lived in Farport in 1901, near Bristlecombe.')
        self.bad('uses Bristlecombe',p0='Bristlecombe was near Farport.')
        self.bad('uses 1902',p0='Lark lived in Farport until 1902.')
        self.bad('uses 4 February 1899',p1='Finch may have been lost with the Marigold on 4 February 1899.')
        self.bad('uses forty',p0='Lark lived in Farport for forty years.')
        self.bad('uses Marigold',p0='Lark lived in Farport and knew the Marigold.')
        self.bad('The title uses Bristlecombe',title='The Bristlecombe two')
    def test_the_unproven_is_said_to_be_unproven(self):
        self.bad('does not say so',p1='Finch was lost with the Marigold.')
        self.bad('says probably',p1='Finch was probably lost with the Marigold, if he was a brother.')
        self.bad('The lede tells it as settled',lede='Lark went to Thirdland and Finch was lost.')
        self.bad('It leaves out A:10.father.A:6',paragraphs=self.good['paragraphs'][:1])
    def test_a_telling_is_dropped_when_a_fact_moves(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            with self.assertRaises(Problem):stories.save(self.f,self.s,dict(self.good,lede='Lost.'),d,'claude')
            self.assertEqual(list(d.iterdir()),[])
            stories.save(self.f,self.s,self.good,d,'claude')
            self.assertTrue(stories.page(self.f,self.s,d)['told'])
            f=family()  # The link to Finch's father is now probable.
            s=next(s for s in stories.find(f) if s['kind']=='scatter')
            self.assertIn('Out of date. Changed since it was written: A:10.father.A:6',stories.written(f,s,d)[1])
            self.assertFalse(stories.page(f,s,d)['told'])
    def test_a_paragraph_is_only_as_sure_as_its_weakest_fact(self):
        with tempfile.TemporaryDirectory() as d:
            stories.save(self.f,self.s,self.good,Path(d),'claude')
            page=stories.page(self.f,self.s,Path(d))
        self.assertEqual([p['l'] for p in page['body']],[2,1])
        self.assertEqual(page['open'][0]['t'],'Finch Tarnwick may have been a child of Jory Tarnwick.')

if __name__=='__main__':unittest.main()
