"""Requests to archives, with invented people and places."""
import json, unittest
from test_kin import Home, stop_after
import kin, letters
from kin_store import Store, kept

class Requests(Home):
    def ask(self,title='Marriage of Tom Test',*more,**k):
        return self.ok('request',title,'--as',k.get('who','claude'),'--to',k.get('to','Test County Clerk'),'--asks','Marriage book 1, page 2','--questions',k.get('q','Q001,Q002'),'--note','Drafted.','--date','2026-01-02',*more)
    def step(self,now,date,*more):return self.ok('request','L001','--as','claude','--now',now,'--date',date,'--note','It happened.',*more)
    def test_a_request_from_draft_to_answer(self):
        self.assertIn('needs your yes',self.ask('Marriage of Tom Test','--cost','$5'))
        self.assertIn('L001 to Test County Clerk, drafted 2026-01-02',self.ok('next'))
        self.assertIn('Each needs your yes first: 1',self.ok('requests'))
        self.step('sent','2026-01-03','--link','https://example.org/m')
        self.step('waiting','2026-01-04','--again','2026-01-20')
        said=self.ok('requests','Q002')
        self.assertIn('Look again on 2026-01-20, which has come',said)
        self.assertIn('helps Q002 Who was Tom’s father?',said)
        self.assertIn('log the search',self.step('answered','2026-01-05','--records','S0001'))
        self.assertNotIn('Marriage of Tom',self.ok('requests'))
        self.assertIn('Marriage of Tom',self.ok('requests','--all'))
        self.assertIn('request L001 answered 2026-01-05',self.ok('show','Q001'))
        self.assertIn('https://example.org/m',self.ok('show','L001'))
        self.assertIn('answered\t2026-01-05',self.ok('sql','select step,since from request'))
        self.assertIn('L001',self.ok('find','county','clerk'))
        self.assertEqual([e['step'] for e in self.main_store()['requests']['L001']['events']],['drafted','sent','waiting','answered'])
    def test_steps_come_in_order_and_on_real_days(self):
        self.ask()
        go=lambda why,now,*more:self.no(why,'request','L001','--as','claude','--now',now,'--note','x',*more)
        go('cannot become answered','answered')
        go('has not come yet','sent','--date','2999-01-01')
        go('cannot be earlier','sent','--date','2026-01-01')
        go('needs a full date','sent','--date','January')
        go('needs a full date','sent','--again','soon')
        go('File what came back first','sent','--records','S0001')
        self.step('withdrawn','2026-01-03')
        go('Add a new request instead','sent')
        self.no('cannot change','request','L001','--as','claude','--note','x','--to','Someone else')
    def test_what_a_new_request_needs(self):
        new=('request','A lookup','--as','claude','--note','x')
        self.no('needs --to',*new)
        self.no('Q009, which is not a question',*new,'--to','A','--asks','B','--questions','Q009')
        self.no('Say who you are','request','A lookup','--as','someone','--note','x')
        self.no('Add the request first',*new,'--now','sent')
        self.no('No such file',*new,'--to','A','--asks','B','--questions','Q001','--text','nowhere.md')
        self.no('Keep the text',*new,'--to','A','--asks','B','--questions','Q001','--text',self.scan('letter.md'))
        self.assertIn('L001',self.ask())
        self.no('already exists',*(new[:1]+('marriage of tom test',)+new[2:]),'--to','A','--asks','B','--questions','Q001')
        self.assertIn('Also open with them: L001',self.ask('Another marriage'))
    def test_the_letter_is_found_from_the_list(self):
        desk=self.home/'workspace'
        desk.mkdir()
        (desk/'letter.md').write_text('Hello')
        self.ask('A','--text',str(desk/'letter.md')+'#2')
        self.assertIn('text: workspace/letter.md#2',self.ok('requests'))
    def test_a_request_is_entered_while_someone_holds_the_question(self):
        self.ok('start','Q001','--as','claude')
        self.ask(who='codex')
        self.ok('finish','Q001','--status','open','--next','Read on.')
        self.assertIn('L001',self.main_store()['requests'])
    def test_steps_are_never_lost(self):
        self.ask()
        before=self.main_store()
        after=json.loads(json.dumps(before))
        after['requests']['L001']['events'][0]['note']='Changed.'
        self.assertIn('L001 has lost or changed a step',kept(after,before))
        after['requests']={}
        self.assertIn('L001 has been removed',kept(after,before))
    def test_a_stop_leaves_the_whole_request_or_none(self):
        for n in range(1,30):
            stopped=stop_after(n,lambda:self.run_kin('request',f'Lookup {n}','--as','claude','--to','A','--asks','B','--questions','Q001','--note','x'))
            self.ok('check')
            kin.git(self.k.main,'fsck')
            if not stopped:break
        self.assertFalse(stopped)
        self.assertIn(f'Lookup {n}',str(self.main_store()['requests']))

if __name__=='__main__':unittest.main()
