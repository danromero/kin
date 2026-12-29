"""Invented pedigree for the leverage list."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from leverage import summary,report


class Leverage(unittest.TestCase):
    def setUp(self):
        def p(name,link=None,**kin):
            return dict(dict(name=name,sources=['s'],**kin),**({'parent_link':link} if link else {}))
        self.db=dict(people={
            'A:1':p('Child',father='A:2',mother='A:3'),
            'A:2':p('Father','proposed',father='A:4',mother='A:5'),
            'A:3':p('Mother'),
            'A:4':p('Grandfather','supported',father='A:6'),
            'A:5':p('Grandmother'),'A:6':p('Elder'),
        },claims=[dict(id='1',person='A:2',field='father',value='A:4',grade='possible',next='Read the baptism')],families=[])

    def test_everything_above_the_first_weak_link_is_charged_to_it(self):
        s=summary(self.db,'A:1',{'A:2','A:3','A:4','A:5','A:6'}-{'A:1'})
        self.assertEqual([(w[0],w[2],w[3]) for w in s['weak']],[(2,'A:2','father'),(1,'A:2','mother')])
        self.assertEqual(s['recent'],[('A:1',1)])
        self.assertEqual([g[1] for g in s['gaps']],['A:3'])

    def test_historical_link_without_assessment_is_weak(self):
        s=summary(self.db,'A:1',set(self.db['people']))
        self.assertEqual([(w[0],w[2],w[3]) for w in s['weak']],[(4,'A:1','father'),(1,'A:1','mother')])

    def test_separate_claims_override_the_imported_label(self):
        self.db['people']['A:2']['grades']=dict(father='proven')
        s=summary(self.db,'A:1',{'A:2'})
        self.assertEqual([(w[2],w[3]) for w in s['weak']],[('A:2','mother')])

    def test_one_link_reached_twice_is_one_row(self):
        people=self.db['people']
        people['A:3']['father']='A:2'
        s=summary(self.db,'A:1',set(people)-{'A:1','A:3'})
        self.assertEqual([(w[0],w[2],w[3],w[5]) for w in s['weak']],[(4,'A:2','father',2),(2,'A:2','mother',2)])

    def test_report_carries_recorded_checks(self):
        text=report(self.db,{'A:2'})
        self.assertIn('Read the baptism',text)
        self.assertIn('1 of 1 assessed claims concern a direct ancestor',text)
