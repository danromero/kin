import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from family_view import about,origin,pedigree,place,reasons,years

def one(name,**links):return dict(name=name,sources=[],**links)

class FamilyView(unittest.TestCase):
    def setUp(self):
        self.people={
            'A:1':one('A',father='A:2',mother='A:3'),
            'A:2':one('B',father='A:4',grades={'father':'proposed'}),
            'A:3':one('C',father='A:4',grades={'father':'supported'}),
            'A:4':one('D',father='A:5',grades={'father':'probable'}),
            'A:5':one('E'),'B:1':one('F',father='B:2'),'B:2':one('G')}
        self.child=dict(id='T:x',name='X',father='A:1',mother='B:1')
    def view(self,historical=()):
        return pedigree(dict(people=self.people,sources={}),self.child,set(historical))
    def test_joins_both_sides_without_touching_the_evidence(self):
        before=repr(self.people);v=self.view()
        self.assertEqual([s['p'] for s in v['slots'] if s['d']==1],['A:1','B:1'])
        self.assertEqual(repr(self.people),before);self.assertNotIn('T:x',self.people)
    def test_everything_above_a_weak_link_is_unconfirmed(self):
        paths={(self.view()['slots'][s['c']]['p'],s['p']):s for s in self.view()['slots'] if s['c']>=0}
        self.assertEqual(paths[('A:2','A:4')]['ok'],0);self.assertEqual(paths[('A:3','A:4')]['ok'],1)
    def test_repeated_ancestor_keeps_both_places(self):
        found=[s for s in self.view()['slots'] if s['p']=='A:5']
        self.assertEqual(sorted(s['ok'] for s in found),[0,1])
        weak=next(s for s in found if not s['ok']);self.assertEqual(self.view()['slots'][weak['w']]['p'],'A:4')
    def test_unassessed_historical_link_is_not_confirmed(self):
        self.assertEqual(self.view(['B:1'])['slots'][-1]['ok'],0);self.assertEqual(self.view()['slots'][-1]['ok'],1)
    def test_link_shows_its_own_reasoning_and_rivals(self):
        self.people['A:2'].update(sources=['S:own'],parent_sources=['S:2'],parent_note='Old note',evidence='About B')
        cite=lambda s:[dict(source=s,evidence='direct',information='unknown')]
        claims=[dict(id='b',person='A:2',field='father',value='A:5',grade='speculative',citations=cite('S:9'),reason='Rival case',next='Check rival'),
                dict(id='a',person='A:2',field='father',value='A:4',grade='possible',citations=cite('S:1'),reason='The case',next='Check it')]
        db=dict(people=self.people,sources={},claims=claims);found=reasons(db,'A:2','father',set())
        self.assertEqual(found['why'],[['Why','The case'],['Also considered: E','Rival case']])
        self.assertEqual(found['docs'],[['S:1','direct'],['S:2','']]);self.assertEqual(found['next'],['Check rival','Check it']);self.assertNotIn('own',found)
        plain=reasons(dict(people=self.people),'A:2','father',set())
        self.assertEqual(plain['why'],[['Why','Old note']]);self.assertEqual(plain['next'],[])
    def test_link_without_its_own_records_says_so(self):
        self.people['B:1'].update(sources=['S:1'],evidence='Family account')
        found=reasons(dict(people=self.people),'B:1','father',set())
        self.assertEqual(found,dict(g='recent',why=[],next=[],about='Family account',own=1,docs=[['S:1','']]))
        self.assertEqual(reasons(dict(people=self.people),'B:1','father',{'B:1'})['g'],'unassessed')
    def test_recent_link_judged_only_possible_is_not_confirmed(self):
        self.people['B:1']['tentative']={'father':'possible'}
        self.assertEqual(self.view()['slots'][-1]['ok'],0)
    def test_approximate_dates_stay_marked(self):
        self.assertEqual(about('1954'),'c. 1954');self.assertEqual(about('about 1954'),'about 1954')
        self.assertEqual(years({'birth_date':'1868-03-04','death_date_approx':'1954'}),'1868–c. 1954')
    def test_birth_line_never_overstates_the_record(self):
        self.assertEqual(origin({'birth_date':'1744-05-06','birth_place':'Town, Island, Region'}),'1744 · Town, Region')
        self.assertEqual(origin({'birth_date_approx':'1744'}),'c. 1744')
        self.assertEqual(origin({'baptism_date':'1744','baptism_place':'Town, Region'}),'bap. 1744 · Town, Region')
        self.assertEqual(place('Town, County, ST (settled)'),'Town, County, ST (settled)');self.assertEqual(origin({}),'')

if __name__=='__main__':unittest.main()
