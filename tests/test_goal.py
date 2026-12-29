"""The goal view, with invented families."""
import copy, unittest
from test_kin import Home, person
import goal, kin, kin_store
from kin_store import Store

def claim(key,role,parent,grade='unreviewed',n=1,**more):
    return dict(id=f'{key}/{role[0]}{n}',field=role,value=parent,grade=grade,**more)

def family(grade=None,depth=4,skip=(),recent=2):
    """A full pedigree on side A. People up to the generation in recent are living or recent."""
    people={}
    def add(key,gen):
        x=dict(id=key,name='Person '+key[2:],records=['S0001'],claims=[],**({'recent':True} if gen<=recent else {}))
        people[key]=x
        if gen==depth:return
        for role,step in (('father','0'),('mother','1')):
            up=key+step
            if up in skip:continue
            x['claims'].append(claim(key,role,up))
            if grade and gen==depth-1:x['claims'].append(claim(key,role,up,grade,2,reason='Named.',next='Read on.',cites=[dict(record='S0001',entry=1,information='primary',evidence='direct')]))
            add(up,gen+1)
    add('A:1',0)
    return dict(people=people,records=dict(S0001=dict(id='S0001',title='Chart',type='chart',country='ie',incomplete=True)),questions={})

def rows(data):
    db,_=kin_store.build_graph(data)
    return goal.places(data,db),db

def states(data):
    out={}
    for x in rows(data)[0]:out[x['state']]=out.get(x['state'],0)+1
    return out

class Places(unittest.TestCase):
    def test_what_the_family_knows_is_told_apart_from_a_graded_record(self):
        self.assertEqual(states(family(recent=3)),{'family':16})
        self.assertEqual(states(family('probable',recent=3)),{'record':16})
        self.assertEqual(states(family('possible',recent=3)),{'weak':16})
        self.assertEqual(states(family(recent=2)),{'weak':16})
    def test_a_missing_parent_still_has_its_places(self):
        self.assertEqual(states(family(recent=3,skip=('A:1000',))),{'family':14,'missing':2})
        self.assertEqual(states(family(recent=3,skip=('A:10',))),{'family':8,'missing':8})
    def test_a_weak_link_lower_down_is_the_one_named(self):
        data=family('probable',recent=3)
        data['people']['A:100']['claims'].append(claim('A:100','father','A:1000','possible',3,reason='Maybe.',next='Read.',cites=[dict(record='S0001',entry=1,information='primary',evidence='direct')]))
        found,db=rows(data)
        x=next(x for x in found if x['person']=='A:10000')
        self.assertEqual((x['state'],x['link']['child'],x['link']['grade']),('weak','A:100','possible'))
        self.assertIn('Weakest link is lower down: Person 100 (A:100)','\n'.join(goal.detail(x,data,db,{})))
    def test_the_score_agrees_with_the_tree(self):
        data=family('probable',recent=2,skip=('A:1000',))
        db,_=kin_store.build_graph(data)
        best=kin_store.paths(db,{k for k,p in data['people'].items() if p.get('recent')})
        strong=sum(1 for depth,g in best.values() if depth==4 and g in ('family','proven','probable'))
        self.assertEqual(strong,sum(x['state'] in ('record','family') for x in goal.places(data,db)))

class Steps(unittest.TestCase):
    def ask(self,*people,**more):return dict(title='Who?',status='open',next='Read 1850.',people=list(people),**more)
    def said(self,questions,held={}):
        data=family(recent=2)
        data['questions']=questions
        found,db=rows(data)
        return '\n'.join(goal.detail(next(x for x in found if x['person']=='A:10000'),data,db,held))
    def test_the_question_about_the_link_comes_before_one_that_only_names_the_child(self):
        both,child=self.ask('A:1000','A:10000','A:10001'),self.ask('A:1000')
        said=self.said({'Q001':child,'Q002':both},{'Q002':dict(by='claude',since='today')})
        self.assertIn('Q002, no searches logged, held by claude. Next: Read 1850.',said)
        self.assertIn('Nearest is Q001',self.said({'Q001':child}))
    def test_a_request_shows_beside_the_question_it_would_help(self):
        data=family(recent=2)
        data['questions']={'Q001':self.ask('A:1000','A:10000')}
        data['requests']={'L001':dict(id='L001',title='Marriage page',to='The clerk',questions=['Q001'],events=[dict(step='sent',date='2026-01-03')])}
        found,db=rows(data)
        self.assertIn('Request L001 sent 2026-01-03, to The clerk: Marriage page',goal.detail(next(x for x in found if x['person']=='A:10000'),data,db,{}))
    def test_a_link_no_question_covers_says_so(self):
        self.assertIn('Add one with kin ask',self.said({'Q001':dict(self.ask('A:1000','A:10000'),status='settled'),'Q002':self.ask('A:10000')}))
        self.assertIn('Cites no record',self.said({}))

class Command(Home):
    def test_it_prints_and_changes_nothing(self):
        before={p:p.stat().st_mtime_ns for p in self.home.rglob('*')}
        self.assertIn('0 of 32 great-great-grandparents settled',self.ok('goal','--score'))
        said=self.ok('goal')
        self.assertIn('32 with no name',said)
        self.assertIn('above the unknown father of Dee Other (B:1)',said)
        self.assertIn('0 of 16',self.ok('goal','--side','A','--score'))
        self.assertEqual(before,{p:p.stat().st_mtime_ns for p in self.home.rglob('*')})
    def test_a_compiled_account_asks_for_a_record_and_not_for_another_reader(self):
        self.ok('start','Q001','--as','claude')
        s=self.file()
        r=Store(self.k.drafts/'Q001/store').load()['records']
        r[s]['kind']='authored'
        top,why=kin_store.ceiling(dict(field='father',value='A:2',cites=[dict(record=s,entry=2)]),r)
        self.assertEqual(top,'possible')
        self.assertIn('Find a record behind them',why)

if __name__=='__main__':unittest.main()
