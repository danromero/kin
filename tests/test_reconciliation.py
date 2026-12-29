"""Synthetic data for transferring late evidence into an imported tree."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from tree import apply
from exports import direct, gedcom


class Reconciliation(unittest.TestCase):
    def setUp(self):
        self.db = dict(people={
            'root': dict(name='Child', sources=['s'], father='p', mother='q',
                         parent_link='proposed', parent_note='Unverified'),
            'p': dict(name='Parent A', sources=['s']),
            'q': dict(name='Original', sources=['s']),
        }, sources={'s': dict(title='Example register')})
        self.records = dict(people={},sources={},claims=[],families=[],associates=[],log=[])

    def claim(self,person,field,value,grade='probable',**kwargs):
        self.records['claims'].append(dict(person=person,field=field,value=value,
            grade=grade,id=str(len(self.records['claims'])),reason='Example',next='Verify',
            citations=[dict(source='s',information='unknown',evidence='direct')],**kwargs))

    def build(self):
        db=deepcopy(self.db)
        apply(db,self.records,set(),True)
        return db

    def test_name_change_requires_explicit_resolution(self):
        self.claim('q','name','Candidate','possible')
        self.assertEqual(self.build()['people']['q']['name'],'Original')
        self.claim('q','name','Updated')
        with self.assertRaisesRegex(ValueError,'resolution'):
            self.build()
        final=self.records['claims'][-1]
        final.update(supersedes='Unrelated',resolution='Source reviewed')
        with self.assertRaisesRegex(ValueError,'conflicting'):
            self.build()
        final.update(supersedes='Original')
        self.assertEqual(direct(self.build(),'root')['q']['name'],'Updated')

    def test_reassess_each_parent_separately(self):
        self.claim('root','mother','q')
        self.assertEqual(self.build()['people']['root']['parent_link'],'proposed')
        self.claim('root','father','p')
        db=self.build()
        self.assertEqual(db['people']['root']['prior_parent_note'],'Unverified')
        self.assertNotIn('2 STAT CHALLENGED',gedcom(db))
        self.assertTrue(direct(db,'root')['q']['conditional'])

    def test_local_notes_and_unplaced_leads(self):
        note=dict(person='root',text='A clue',sources=['s'])
        lead=dict(person='q',place='Town',evidence='Index',verification='Check',sources=['s'])
        self.records.update(profile_notes=[note],leads=[lead])
        with self.assertRaisesRegex(ValueError,'invalid research fields'):
            apply(deepcopy(self.db),self.records,set(),False)
        self.assertIn('1 NOTE A clue',gedcom(self.build()))
        self.assertEqual(self.build()['leads'],[lead])
        lead['person']='missing'
        with self.assertRaisesRegex(ValueError,'lead reference'):self.build()
        lead['person']='q'
        note['sources']=['missing']
        with self.assertRaisesRegex(ValueError,'profile note reference'):self.build()

    def test_event_source_must_be_cited(self):
        self.claim('root','birth_date','1870-03',event_source='missing')
        with self.assertRaisesRegex(ValueError,'uncited event source'):self.build()
        self.records['claims'][0]['event_source']='s'
        self.assertIn('2 DATE MAR 1870',gedcom(self.build()))
