"""Loose ends: what a page says that no claim has dealt with."""
import copy, unittest
import test_kin
from test_kin import FULL, Home
import lint

def record(key,kind,when,*entries,**more):
    return dict(dict(id=key,title=key,type=kind,date=when,country='xa',entries=[dict(n=n,name=a,role=b) for n,(a,b) in enumerate(entries,1)]),**more)
def claim(field,value,grade,*cites,**more):
    return dict(dict(field=field,value=value,grade=grade,cites=[dict(record=c.split('.')[0],entry=int(c.split('.')[1]),information='primary',evidence='direct') for c in cites],reason='It says so.'),**more)
def person(key,name,records,*claims,**more):
    return dict(dict(id=key,name=name,records=records,claims=[dict(c,id=f'{key}/c{n}') for n,c in enumerate(claims,1)]),**more)
def look(records,people,who=None,run=lint.points):
    data=dict(records={r['id']:r for r in records},people={p['id']:p for p in people})
    return [why for _,_,why in run(data,who)]

BORN=record('S0001','baptism','1840-05-01',('Ann','child'),('Tom Reedle','father, cooper'),('Una Marsh','mother, his wife'),('Kit Bole','sponsor'))
TOM,UNA=person('A:2','Tom Reedle',['S0001']),person('A:3','Una Marsh',['S0001'])

class Roles(unittest.TestCase):
    def who(self,*entries):return lint.relations(record('S0001','marriage','1860',*entries))
    def test_the_ways_a_parent_is_written(self):
        self.assertEqual(lint.relations(BORN),[(1,'father',2),(1,'mother',3)])
        for role in ('father of groom','father of the groom, a cooper','groom’s father',"groom's father (as stated)",'named as father of the groom','father of Ned','late father of Ned'):
            self.assertEqual(self.who(('Ned Reedle','groom, bachelor'),('Tom Reedle',role),('Eve Pond','bride')),[(1,'father',2)],role)
        self.assertEqual(self.who(('Tom Reedle','testator'),('Una Reedle','wife of testator'),('Ann Pond','daughter of the testator')),[(3,'parent',1)])
    def test_two_who_could_be_meant_are_left_alone(self):
        self.assertEqual(self.who(('Ned Reedle','groom'),('Eve Pond','bride'),('Tom Reedle','father')),[])

class Points(unittest.TestCase):
    def test_a_supported_family_has_none(self):
        self.assertEqual(look([BORN],[person('A:1','Ann Reedle',['S0001'],claim('father','A:2','probable','S0001.2'),claim('mother','A:3','probable','S0001.3'),claim('baptism_date','1840-05-01','probable','S0001.1')),TOM,UNA]),[])
    def test_a_page_that_names_another_mother(self):
        died=record('S0002','death','1900-01-01',('Ann Reedle','deceased'),('Joan Pitt','mother of deceased'))
        ann=person('A:1','Ann Reedle',['S0001','S0002'],claim('mother','A:4','probable','S0002.2'))
        joan=person('A:4','Joan Pitt',['S0002'])
        self.assertIn('S0001.3 names Una Marsh as mother',look([BORN,died],[ann,joan])[0])
        ann['claims'][0]['reason']='S0001 is of another child.'
        self.assertEqual(look([BORN,died],[ann,joan],['A:1']),[])
        ann['claims'][0]['reason']='It says so.'
        ann['claims'].append(dict(claim('mother','A:3','disproven','S0001.3'),id='A:1/c2'))
        self.assertEqual(look([BORN,died],[ann,joan,UNA],['A:1']),[])
    def test_a_married_name_and_a_drifting_spelling_are_not_another_parent(self):
        wed=record('S0002','marriage','1862-01-01',('Ann Reedle','bride'),('Jem Pool','witness'),('Tom Reedel','father of bride'),('Una Reedle','mother of bride'))
        ann=person('A:1','Ann Reedle',['S0001','S0002'],claim('father','A:2','probable','S0001.2'),claim('mother','A:3','probable','S0001.3'))
        self.assertEqual(look([BORN,wed],[ann,TOM,UNA]),[])
    def test_a_baptism_that_names_no_father(self):
        born=record('S0001','baptism','1840-05-01',('Ann Marsh','child'),('Una Marsh','mother'))
        wed=record('S0002','marriage','1862-01-01',('Ann Pitt','bride'),('Rob Pitt','father of bride'))
        ann=person('A:1','Ann Pitt',['S0001','S0002'],claim('father','A:4','probable','S0002.2'),claim('baptism_date','1840-05-01','probable','S0001.1'))
        rob=person('A:4','Rob Pitt',['S0002'])
        self.assertIn('names a mother and no father',look([born,wed],[ann,rob])[0])
        ann['claims'][0]['analysis']='S0001 is silent, and he raised her.'
        self.assertIn('until two separate records',look([born,wed],[ann,rob])[0])
        died=record('S0003','death','1890-01-01',('Ann Pitt','deceased'),('Rob Pitt','father of deceased'))
        died['entries'][0]['near'],died['entries'][1]['near']='A:1','A:4'
        self.assertEqual(look([born,wed,died],[ann,rob]),[])
    def test_a_child_who_was_buried(self):
        buried=record('S0002','burial','1844-01-01',('Ann Reedle','deceased'),('Tom Reedle','father of deceased'))
        wed=record('S0003','marriage','1862-01-01',('Ann Reedle','bride'))
        ann=person('A:1','Ann Reedle',['S0001'],claim('father','A:2','probable','S0001.2'),claim('mother','A:3','probable','S0001.3'),claim('marriage_date','1862-01-01','probable','S0003.1'))
        self.assertIn('S0002 buries Ann Reedle in 1844',look([BORN,buried,wed],[ann,TOM,UNA])[0])
    def test_two_of_one_name(self):
        other=record('S0002','baptism','1841-02-01',('Ann Reedle','child'),('Rob Reedle','father'))
        ann=person('A:1','Ann Reedle',['S0001'],claim('father','A:2','probable','S0001.2'),claim('mother','A:3','probable','S0001.3'))
        self.assertIn('another Ann Reedle, in 1841',look([BORN,other],[ann,TOM,UNA])[0])
        told=copy.deepcopy(other)
        told['entries'][0]['near']='A:5'
        self.assertEqual(look([BORN,told],[ann,TOM,UNA,person('A:5','Ann Reedle',['S0002'])],['A:1']),[])
        nobody=person('A:1','Ann Reedle',['S0003'],claim('marriage_date','1862-01-01','probable','S0003.1'))
        self.assertIn('S0001, S0002 baptize someone of that name',look([BORN,other,record('S0003','marriage','1862-01-01',('Ann Reedle','bride'))],[nobody])[0])
    def test_an_entry_that_does_not_say_it(self):
        will=record('S0001','probate','1842',('Tom Reedle','testator'),('Una Reedle','wife of testator'),('Ann Pond','daughter of testator'))
        ann=person('A:1','Ann Pond',['S0001'],claim('father','A:2','probable','S0001.1'),claim('mother','A:3','probable','S0001.2'))
        found=look([will],[ann,TOM,UNA])
        self.assertEqual(len(found),1)
        self.assertIn('no entry it cites says so',found[0])
    def test_a_copy_in_place_of_the_page(self):
        card=dict(record('S0002','baptism','1840-05-01',('Ann','child'),('Una Mash','mother')),version_of='S0001')
        ann=person('A:1','Ann Reedle',['S0002'],claim('mother','A:3','probable','S0002.2'))
        self.assertIn('Cite the page itself',' '.join(look([BORN,card],[ann,UNA])))
    def test_dates_out_of_order(self):
        ann=person('A:1','Ann Reedle',['S0001'],claim('baptism_date','1840-05-01','probable','S0001.1'),claim('birth_date','1841','probable','S0001.1'))
        self.assertIn('after a baptism date',' '.join(look([BORN],[ann])))
        ann['claims'][1]['value']='1840'
        self.assertNotIn('after a baptism date',' '.join(look([BORN],[ann])))
    def test_a_wedding_belongs_to_both(self):
        wed=record('S0001','marriage','1862-01-01',('Tom Reedle','groom'),('Una Marsh','bride'),('Rob Marsh','bride’s father'))
        tom=person('A:2','Tom Reedle',['S0001'],claim('marriage_date','1862-01-01','probable','S0001.1'),claim('spouse','A:3','probable','S0001.2'))
        una=person('A:3','Una Marsh',['S0001'],claim('occupation','weaver','probable','S0001.2'))
        self.assertIn('Give Una Marsh (A:3) the spouse',' '.join(look([wed],[tom,una],run=lint.missing)))
        self.assertIn('Una Marsh (A:3), who has no marriage date',' '.join(look([wed],[tom,una],run=lint.missing)))

    def test_a_parent_nobody_entered(self):
        ann=person('A:1','Ann Reedle',['S0001'],claim('father','A:2','probable','S0001.2'),claim('baptism_date','1840-05-01','probable','S0001.1'))
        self.assertEqual(look([BORN],[ann,TOM],run=lint.missing),['S0001.3 names Una Marsh as mother of Ann Reedle (A:1), who has none on file. Claim it at the grade it deserves'])

    def test_a_child_nobody_added(self):
        self.assertIn('S0001.1 names Ann Reedle as a child of Tom Reedle (A:2)',look([dict(BORN,entries=[dict(e,**({'near':'A:2'} if e['n']==2 else {})) for e in BORN['entries']])],[TOM],run=lint.missing)[0])

    def test_one_entry_is_one_person(self):
        two=[person('A:3','Una Marsh',['S0001']),person('A:4','Una Marsh, baptized 1810',['S0001'])]
        ann=person('A:1','Ann Reedle',['S0001'],claim('mother','A:3','possible','S0001.3'),claim('mother','A:4','possible','S0001.3'))
        self.assertIn('S0001.3 is one person',look([BORN],[ann,*two])[0])
        ann['claims'][0]['grade']='probable'
        self.assertEqual(look([BORN],[ann,*two]),[])

class Finishing(Home):
    def test_a_finish_waits_for_loose_ends(self):
        self.ok('start','Q001','--as','claude')
        s=self.file()
        said=self.ok('claim','Q001','A:1','father','A:3','--grade','possible','--cite',s+'.2:primary:direct','--reason','A guess.','--next','Read on.')
        self.no('is only possible','finish','Q001','--status','settled')
        self.assertIn('loose end',self.ok('lint','Q001'))
        self.no('has no baptism date','finish','Q001','--status','open','--next','Read on.')
        self.ok('finish','Q001','--status','open','--next','Read on.','--leave-gaps')

del Home
if __name__=='__main__':unittest.main()
