"""Invented people. Verdicts must not depend on filing order, and the two trees stay apart."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from tree import apply,apply_all,validate


def claim(cid,value,grade,person='A:kid',field='father',**extra):
    c=dict(id=cid,person=person,field=field,value=value,grade=grade,reason='Example',
           citations=[dict(source='A:s',information='primary',evidence='direct')])
    if grade in ('proven','disproven'):c.update(search='Registers',analysis='Compared',resolution='Settled')
    else:c['next']='Check'
    return dict(c,**extra)

def records(claims=(),**extra):
    return dict(dict(people={},sources={},claims=list(claims),associates=[],families=[],log=[]),**extra)


class Claims(unittest.TestCase):
    def setUp(self):
        self.db=dict(people={k:dict(name=k,sources=['A:s']) for k in ('A:kid','A:a','A:b','B:x','B:y')},
                     sources={'A:s':dict(title='Example register')})

    def outcomes(self,claims):
        """Every order, in one file and split across two."""
        found=set()
        for order in permutations(claims):
            for cut in range(len(order)+1):
                db=deepcopy(self.db)
                try:
                    apply_all(db,[(records(order[:cut]),False),(records(order[cut:]),True)],set())
                    kid=db['people']['A:kid']
                    found.add((kid.get('father'),kid.get('grades',{}).get('father')))
                except ValueError as e:
                    found.add(str(e).split(' A:')[0].split(' 1')[0].split(' 2')[0])
        return found

    def test_unaccepted_assessment_is_kept_beside_the_link(self):
        self.db['people']['A:kid'].update(father='A:a',mother='A:b')
        for claims,want in (([claim('1','A:a','speculative'),claim('2','A:a','possible')],{'father':'possible'}),
                            ([claim('1','A:a','possible'),claim('2','A:a','probable')],None),
                            ([claim('1','A:b','possible')],None)):
            for order in permutations(claims):
                db=deepcopy(self.db);apply(db,records(order),set())
                self.assertEqual(db['people']['A:kid'].get('tentative'),want)

    def test_rival_blocks_proof_in_any_order(self):
        rival=claim('2','A:b','possible')
        self.assertEqual(self.outcomes([claim('1','A:a','proven'),rival]),{'unaddressed alternative'})
        self.assertEqual(self.outcomes([claim('1','A:a','proven',addresses=['2']),rival]),{('A:a','proven')})
        self.assertEqual(self.outcomes([claim('1','A:a','proven'),claim('2','A:b','disproven')]),{('A:a','proven')})

    def test_opposite_verdicts_need_an_explicit_override(self):
        proof=claim('1','A:a','proven')
        self.assertEqual(self.outcomes([proof,claim('2','A:a','disproven')]),{'contradictory assessments'})
        self.assertEqual(self.outcomes([proof,claim('2','A:a','disproven',addresses=['1'])]),{(None,None)})
        self.assertEqual(self.outcomes([claim('1','A:a','proven',addresses=['2']),claim('2','A:a','disproven')]),
                         {('A:a','proven')})

    def test_disproof_removes_an_imported_link_and_keeps_the_argument(self):
        self.db['people']['A:kid']['father']='A:a'
        apply(self.db,records([claim('1','A:a','disproven')]),set())
        kid=self.db['people']['A:kid']
        self.assertNotIn('father',kid)
        self.assertEqual(kid['rejected'],{'father':['A:a']})
        self.assertEqual(self.db['claims'][0]['grade'],'disproven')

    def test_correction_chain_in_any_order(self):
        first=claim('1','A:a','probable')
        fix=claim('2','A:b','probable',supersedes='A:a',resolution='Clearer image')
        self.assertEqual(self.outcomes([first,fix]),{('A:b','probable')})
        self.assertEqual(self.outcomes([first,claim('2','A:b','probable')]),
                         {'missing resolution'})

    def test_corrections_never_depend_on_order(self):
        def fix(cid,value,old,**k):return claim(cid,value,'probable',supersedes=old,resolution='Clearer image',**k)
        self.db['people']['A:c']=dict(name='c',sources=['A:s'])
        self.assertEqual(self.outcomes([claim('1','A:b','probable'),claim('2','A:c','probable'),fix('3','A:b','A:c')]),
                         {('A:b','probable')})
        self.assertEqual(self.outcomes([claim('1','A:a','probable'),fix('2','A:b','A:a'),fix('3','A:a','A:b')]),
                         {'circular corrections'})
        self.db['people']['A:kid']['father']='A:a'
        chain=[fix('1','A:b','A:a'),fix('2','A:c','A:b')]
        self.assertEqual(self.outcomes(chain),{('A:c','probable')})
        self.assertEqual(self.outcomes(chain+[claim('3','A:b','disproven',addresses=['1'])]),{('A:c','probable')})
        self.assertEqual(self.outcomes([chain[0],claim('3','A:b','disproven',addresses=['1'])]),{('A:a',None)})

    def test_every_small_set_is_order_independent(self):
        from itertools import combinations
        self.db['people']['A:c']=dict(name='c',sources=['A:s'])
        pool=[claim('1','A:a','probable'),claim('2','A:b','probable'),claim('3','A:b','possible'),
              claim('4','A:a','proven',addresses=['2','3']),claim('5','A:b','disproven',addresses=['2']),
              claim('6','A:b','probable',supersedes='A:a',resolution='x'),
              claim('7','A:c','probable',supersedes='A:b',resolution='x'),
              claim('8','A:a','probable',supersedes='A:c',resolution='x'),claim('9','A:a','disproven')]
        for imported in (None,'A:a'):
            self.db['people']['A:kid'].pop('father',None)
            if imported:self.db['people']['A:kid']['father']=imported
            for size in (2,3):
                for group in combinations(pool,size):
                    ids={c['id'] for c in group}
                    group=[dict(c,addresses=[a for a in c.get('addresses',[]) if a in ids]) for c in group]
                    results=set()
                    for order in permutations(group):
                        db=deepcopy(self.db)
                        try:
                            apply(db,records(order),set())
                            results.add(str((db['people']['A:kid'].get('father'),db['people']['A:kid'].get('grades'))))
                        except ValueError:results.add('refused')
                    self.assertEqual(len(results),1,(sorted(ids),imported,results))

    def test_identity_contradiction_is_refused(self):
        for order in permutations([claim('1','A:a','proven',field='identity'),claim('2','A:a','disproven',field='identity')]):
            with self.assertRaisesRegex(ValueError,'contradictory'):apply(deepcopy(self.db),records(order),set())

    def test_event_source_follows_the_date(self):
        self.db['sources']['A:t']=dict(title='Second register')
        cite=lambda s:[dict(source=s,information='primary',evidence='direct')]
        pair=[claim(i,'1700','probable',field='birth_date',event_source=s,citations=None) for i,s in (('1','A:s'),('2','A:t'))]
        for c in pair:c['citations']=cite(c['event_source'])
        for order in permutations(pair):
            db=deepcopy(self.db);apply(db,records(order),set())
            self.assertEqual(db['people']['A:kid']['birth_source'],'A:s')
        self.db['people']['A:kid'].update(birth_date='1700',birth_source='A:s')
        fix=claim('1','1701','probable',field='birth_date',supersedes='1700',resolution='Reread')
        fix['citations']=cite('A:t')
        apply(self.db,records([fix]),set())
        self.assertEqual(self.db['people']['A:kid']['birth_source'],'A:t')

    def test_strongest_agreeing_grade_stands(self):
        self.assertEqual(self.outcomes([claim('1','A:a','proven'),claim('2','A:a','probable')]),{('A:a','proven')})

    def test_addressed_claim_must_exist(self):
        with self.assertRaisesRegex(ValueError,'unknown addressed'):
            apply(self.db,records([claim('1','A:a','proven',addresses=['missing'])]),set())

    def test_no_kinship_or_identity_across_trees(self):
        for person,value in (('A:kid','B:x'),('B:x','A:kid')):
            for field in ('father','mother','spouse','identity'):
                for grade in ('probable','speculative'):
                    with self.assertRaisesRegex(ValueError,'cross-tree'):
                        apply(deepcopy(self.db),records([claim('1',value,grade,person,field)]),set())

    def test_no_imported_or_family_link_across_trees(self):
        for a,b in (('A:kid','B:x'),('B:x','A:kid')):
            db=deepcopy(self.db)
            db['people'][a]['mother']=b
            with self.assertRaisesRegex(ValueError,'cross-tree'):validate(db,set())
            family=dict(parents=[a,b],status='open',source='A:s',next='Check')
            with self.assertRaisesRegex(ValueError,'cross-tree'):
                apply(deepcopy(self.db),records(families=[family]),set())

    def test_both_trees_may_cite_one_source(self):
        apply(self.db,records([claim('1','A:a','probable'),claim('2','B:y','probable','B:x')]),set())
        self.assertEqual(self.db['people']['B:x']['father'],'B:y')
