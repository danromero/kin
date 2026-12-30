"""The research store, exercised with invented people in throwaway folders."""
import contextlib, copy, io, json, os, struct, subprocess, sys, tempfile, unittest, zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parents[1]/'scripts'))
import kin, kin_store, privacy, settings
from kin_store import Store, digest, is_date, said, scan_name

FULL=['--archive','Test archive','--locator','p. 1','--url','https://example.org/1','--accessed','2026-01-02','--kind','original','--copy','image',
      '--informant','the priest','--transcription','Baptized Ann, daughter of Tom.']

def plain_png(words=None):
    part=lambda kind,body:struct.pack('>I',len(body))+kind+body+struct.pack('>I',zlib.crc32(kind+body))
    return b'\x89PNG\r\n\x1a\n'+part(b'IHDR',struct.pack('>IIBBBBB',1,1,8,0,0,0,0))+(part(b'tEXt',words) if words else b'')+part(b'IDAT',zlib.compress(b'\0\x80'))+part(b'IEND',b'')

def person(key,name,**more):
    return dict(id=key,name=name,records=['S0001'],**more)

class Stopped(BaseException):pass

def stop_after(n,run):
    """Run something, and end it as a kill would at its nth change to the disk. Says whether it was stopped."""
    count=[0]
    def step():
        count[0]+=1
        if count[0]==n:raise Stopped()
    real={(kin,'git'):kin.git,(kin.os,'replace'):kin.os.replace,(kin.shutil,'copyfile'):kin.shutil.copyfile,(kin.shutil,'rmtree'):kin.shutil.rmtree}
    writes=('add','commit','merge','reset','update-ref','worktree','branch','clean')
    def git(where,*args,**k):
        if args[0] in writes:step()
        return real[kin,'git'](where,*args,**k)
    def before(f):
        def g(*a,**k):
            step()
            return f(*a,**k)
        return g
    try:
        for (place,name),f in real.items():setattr(place,name,git if name=='git' else before(f))
        run()
    except Stopped:return True
    finally:
        for (place,name),f in real.items():setattr(place,name,f)
    return False

class Home(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(lambda:subprocess.run(['chmod','-R','u+w',tmp.name]))
        self.home=Path(tmp.name).resolve()/'home'
        self.k=kin.Kin(self.home)
        self.home.mkdir()
        (self.home/'kin.json').write_text('{"reports":false}')
        settings.load(self.home)
        s=Store(self.k.main)
        s.write(dict(id='S0001',title='Family chart',type='chart',country='ie',incomplete=True))
        s.write(person('A:1','Ann Test',claims=[dict(id='A:1/i1',field='father',value='A:2',grade='unreviewed',label='proposed',cites=[dict(record='S0001')])]))
        s.write(person('A:2','Tom Test'))
        s.write(person('A:3','Tim Test'))
        s.write(person('B:1','Dee Other',recent=True))
        for i,t in enumerate(('Who was Ann’s father?','Who was Tom’s father?'),1):s.write(dict(id=f'Q00{i}',title=t,status='open',next='Read the register.',people=['A:1'],rank=i))
        kin.git(self.k.main,'init','-q','-b','main')
        kin.git(self.k.main,'add','-A')
        kin.git(self.k.main,'commit','-qm','Start')
        self.k.mark(self.k.main,'main')
        self.k.seal(True)

    def run_kin(self,*args):
        out,err=io.StringIO(),io.StringIO()
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):code=kin.main(['--home',str(self.home),*map(str,args)])
        return code,out.getvalue()+err.getvalue()
    def ok(self,*args):
        code,said=self.run_kin(*args)
        self.assertEqual(code,0,said)
        return said
    def no(self,why,*args):
        code,said=self.run_kin(*args)
        self.assertEqual(code,1,said)
        self.assertIn(why,said)
        return said
    def scan(self,name='scan.jpg',text='pixels'):
        path=self.home.parent/name
        path.write_text(text)
        return path
    def file(self,q='Q001',**more):
        said=self.ok('file',q,more.get('scan') or self.scan(),'--type','baptism','--country','ie','--title','Baptism of Ann','--date','1804-05-06',
                     '--place','Bally Test','--names','Test Ann','--entry','Ann; child; A:1','--entry','Tom; father',*FULL)
        return said.split()[0]
    def link(self,record,*more,q='Q001',grade='possible'):
        return ('claim',q,'A:1','father','A:2','--grade',grade,'--cite',record+'.2:primary:direct','--reason','Named as father.','--next','Read the marriage.',*more)
    def tip(self):return kin.git(self.k.main,'rev-parse','HEAD')
    def main_store(self):return Store(self.k.main).load()

class Working(Home):
    def test_a_question_from_start_to_finish(self):
        self.ok('start','Q001','--as','claude')
        s=self.file()
        self.assertEqual(s,'S0002')
        self.ok(*self.link(s))
        self.assertNotIn(s,self.main_store()['records'])
        self.ok('search','Q001','--what','Is there a second Ann?','--scope','Bally Test 1800–1805, every page','--result','read_in_full','--note','No other Ann.')
        self.ok('finish','Q001','--leave-gaps','--status','open','--next','Read the marriage.')
        data=self.main_store()
        self.assertEqual(data['people']['A:1']['claims'][1]['by'],['claude'])
        self.assertEqual(data['records'][s]['scans'][0]['name'],'ie/1804-05-06_bally-test_baptism_test-ann_S0002_p1.jpg')
        self.assertTrue((self.k.scans/data['records'][s]['scans'][0]['name']).is_file())
        self.assertFalse((self.k.drafts/'Q001').exists())
        self.assertEqual(kin.git(self.k.main,'rev-list','--count','HEAD'),'2')
        self.assertIn('possible',self.ok('sql',"select grade from link where child='A:1'"))
        self.assertIn('1 possible',self.ok('check'))
    def test_drop_keeps_the_work_out_of_the_tree_and_recoverable(self):
        self.ok('start','Q001','--as','claude')
        self.file()
        self.no('belongs to','drop','Q001','--as','codex')
        self.assertIn('kept',self.ok('drop','Q001','--as','claude'))
        self.assertEqual(len(self.main_store()['records']),1)
        self.assertIn('refs/dropped/Q001',kin.git(self.k.main,'for-each-ref'))
        self.assertEqual(len([p for p in (self.home/'dropped').rglob('*') if p.is_file()]),1)
        self.ok('start','Q001','--as','codex')
    def test_new_question_family_and_find(self):
        self.assertIn('Q003',self.ok('ask','Who were all the children of Tom?','--next','Read on.','--parents','A:2','--record','S0001'))
        self.no('already exists','ask','Who were all the children of Tom?','--next','Again.')
        self.ok('start','Q003','--as','claude')
        self.ok('family','Q003','--mention','Mary, baptized 1804')
        self.ok('family','Q003','--child','A:1')
        self.no('not listed','family','Q003','--unsure','A:3')
        self.no('--unsure A:3','family','Q003','--child','A:3')
        self.ok('family','Q003','--unsure','A:1')
        self.assertIn('Ann Test (A:1). The parent links are not accepted.',(self.k.drafts/'Q003/store/questions/Q003.json').read_text())
        self.ok('finish','Q003','--status','open','--next','Read 1804.')
        self.assertIn('Mary',self.ok('show','Q003'))
        self.assertIn('A:2',self.ok('find','tom','test'))
    def test_approximate_dates_are_read_and_shown(self):
        self.ok('start','Q001','--as','claude')
        s=self.file()
        self.ok('claim','Q001','A:2','birth_date','1780~','--grade','probable','--cite',s+'.2:secondary:indirect','--reason','Age 22.','--next','Baptism.')
        self.ok('finish','Q001','--status','parked','--next','Wait.')
        self.assertIn('c. 1780',self.ok('sql',"select birth from person where id='A:2'"))
    def test_homes_and_events_add_up(self):
        self.ok('start','Q001','--as','claude')
        s=self.file()
        rest=('--grade','possible','--cite',s+'.2:primary:direct','--reason','The page says so.','--next','Read the roll.')
        self.no('needs a date','claim','Q001','A:2','residence','Bally Test',*rest)
        self.no('takes no --when','claim','Q001','A:2','occupation','Smith','--when','1804',*rest)
        self.no('only an event','claim','Q001','A:2','residence','Bally Test','--when','1804','--where','Elsewhere',*rest)
        self.no('needs a date such as','claim','Q001','A:2','residence','Bally Test','--when','spring',*rest)
        self.ok('claim','Q001','A:2','residence','Bally Test','--when','1804',*rest)
        self.no('already says that','claim','Q001','A:2','residence','Bally Test','--when','1804',*rest)
        self.ok('claim','Q001','A:2','residence','Bally Test','--when','1810',*rest)
        self.ok('claim','Q001','A:2','residence','Port Example','--when','1807~',*rest)
        self.assertIn('Lost his boat, 1809, Port Example',self.ok('claim','Q001','A:2','event','Lost his boat','--when','1809','--where','Port Example',*rest))
        self.ok('claim','Q001','A:2','event','Lost his boat','--revise','A:2/c4',*rest)
        self.assertIn('Lost his boat, 1809, Port Example',self.ok('show','A:2','--draft','Q001'))
        self.ok('finish','Q001','--status','open','--next','Read the roll.')
        self.assertEqual(self.ok('sql',"select value,dated from claim where field='residence' order by dated").split('\n')[1:4],['Bally Test\t1804','Port Example\t1807~','Bally Test\t1810'])
        db,_=self.k.verify(self.main_store())
        self.assertEqual([x['when'] for x in db['people']['A:2']['residence']],['1804','1807~','1810'])
        from exports import gedcom
        made=gedcom(db)
        self.assertIn('1 EVEN Lost his boat\n2 TYPE Event\n2 DATE 1809\n2 PLAC Port Example',made)
        self.assertIn('1 RESI\n2 DATE 1804\n2 PLAC Bally Test',made)
    def test_a_home_ruled_out_does_not_stand(self):
        from tree import stand_together
        claim=lambda i,grade,when='1804',**more:dict(id=i,person='A:2',field='residence',value='Bally Test',when=when,grade=grade,citations=[],**more)
        p=dict(sources=[])
        stand_together(p,'residence',[claim('a','possible'),claim('b','disproven'),claim('c','possible','1805')])
        self.assertEqual([x['when'] for x in p['residence']],['1805'])

    def test_an_entry_can_be_put_right_until_it_is_saved(self):
        self.ok('start','Q001','--as','claude')
        s=self.file()
        self.ok('file','Q001','--record',s,'--entry','1=Ane; child; A:2; 1')
        e=json.loads((self.k.drafts/'Q001/store/records'/(s+'.json')).read_text())['entries']
        self.assertEqual([(x['n'],x['name']) for x in e],[(1,'Ane'),(2,'Tom')])
        self.assertEqual((e[0]['near'],e[0]['page']),('A:2',1))
        self.no('no entry 9','file','Q001','--record',s,'--entry','9=Nobody; child')
        self.ok('finish','Q001','--status','open','--next','Read the marriage.')
        self.ok('start','Q001','--as','claude')
        self.no('already saved','file','Q001','--record',s,'--entry','1=Ann; child; A:1')

class Refusing(Home):
    def setUp(self):
        super().setUp()
        self.ok('start','Q001','--as','claude')
    def test_a_question_has_one_holder(self):
        self.no('held by claude','start','Q001','--as','codex')
        self.no('held by claude','start','Q001','--as','claude')
        self.ok('start','Q001','--as','claude','--resume')
        self.no('Say who you are','start','Q002','--as','somebody')
    def test_two_drafts_cannot_change_one_person(self):
        self.ok('start','Q002','--as','codex')
        self.ok(*self.link(self.file()))
        s=self.file('Q002',scan=self.scan('b.jpg','other'))
        self.assertEqual(s,'S0003')
        self.no('being changed under Q001 by claude',*self.link(s,q='Q002'))
    def test_two_drafts_on_different_people_both_save(self):
        self.ok('start','Q002','--as','codex')
        self.ok('note','Q001','A:1','One.','--records','S0001')
        self.ok('note','Q002','A:3','Two.','--records','S0001')
        self.ok('finish','Q001','--status','parked','--next','Later.')
        self.ok('finish','Q002','--status','parked','--next','Later.')
        people=self.main_store()['people']
        self.assertTrue('notes' in people['A:1'] and 'notes' in people['A:3'])
    def test_a_parent_needs_a_named_entry(self):
        s=self.file()
        self.no('must cite the named entry','claim','Q001','A:1','father','A:2','--grade','possible','--cite',s+':primary:direct','--reason','x','--next','y')
        self.no('does not list',*self.link(s)[:-6],'--cite',s+'.9:primary:direct','--reason','x','--next','y')
    def test_an_accepted_parent_needs_a_reader_from_another_company(self):
        s=self.file()
        self.assertIn('another company',self.ok(*self.link(s,grade='probable')))
        self.no('another company','finish','Q001','--status','open','--next','More.')
        self.assertEqual(self.main_store()['people']['A:1'].get('claims')[0]['grade'],'unreviewed')
        self.assertIn('will not count',self.ok('read',s,'--as','claude-two','--text','Tom'))
        self.no('another company','finish','Q001','--status','open','--next','More.')
        self.assertNotIn('bally',self.no('cannot be copied','read',s,'--as','codex').casefold())
        self.assertIn('daughter of Tom',self.ok('read',s,'--as','codex','--text','Ann, d. of Tom'))
        self.ok('claim','Q001','A:1','mother','A:3','--grade','possible','--cite',s+'.2:primary:direct','--reason','x','--next','y')
        self.assertIn('mother, proposed and not in the tree: Tim Test',self.ok('show','A:1','--draft','Q001'))
        self.no('compared and agree','finish','Q001','--status','open','--next','More.')
        self.no('has not read','read',s,'--as','gemini','--agrees','yes')
        self.no('Say what differs','read',s,'--as','codex','--agrees','no')
        self.ok('read',s,'--as','codex','--agrees','no','--note','Tim, not Tom?')
        self.no('compared and agree','finish','Q001','--status','open','--next','More.')
        self.no('settled','read',s,'--as','codex','--agrees','yes')
        self.ok('read',s,'--as','codex','--agrees','yes','--note','Tom on the enlarged scan.')
        self.ok('finish','Q001','--leave-gaps','--status','open','--next','More.')
    def test_the_second_reader_is_told_nothing_but_the_page(self):
        path=self.home.parent/'scan.png'
        path.write_bytes(plain_png(b'Title\0Baptism of Ann, daughter of Tom'))
        s=self.file(scan=path)
        said=self.ok('read',s,'--as','codex')
        shown=Path(said.splitlines()[0])
        self.assertEqual(shown.name,'page-1.png')
        for clue in ('ann ','ann,','tom','bally','1804','baptism','test archive','p. 1',str(self.home).casefold()):self.assertNotIn(clue,said.casefold())
        self.assertEqual(shown.read_bytes(),plain_png())
        self.ok('read',s,'--as','codex','--text','Ann, d. of Tom')
        self.assertFalse(shown.exists())
    def test_reading_a_page_again_replaces_what_that_company_said(self):
        s=self.file()
        self.ok(*self.link(s,grade='probable'))
        self.ok('read',s,'--as','codex','--text','Ann, d. of Tom')
        self.ok('read',s,'--as','codex','--agrees','yes')
        self.assertIn('checked',self.ok('show',s,'--draft','Q001'))
        self.ok('read',s,'--as','codex-two','--text','Ann, d. of Tim')
        self.no('compared and agree','finish','Q001','--status','open','--next','More.')
        self.ok('read',s,'--as','codex-two','--agrees','no','--note','Tim, not Tom','--differs','2')
        self.no('compared and agree','finish','Q001','--status','open','--next','More.')
        self.ok('read',s,'--as','codex-two','--text','Ann, d. of Tom')
        self.ok('read',s,'--as','codex-two','--agrees','yes')
        self.assertIn('Tim',self.ok('show',s,'--draft','Q001'))
        self.ok('finish','Q001','--leave-gaps','--status','open','--next','More.')
    def test_an_empty_search_can_say_it_was_tested(self):
        empty=('search','Q001','--what','Ann','--scope','Index, 1801 to 1804','--result','partly_read','--note','Nobody of that name')
        self.assertIn('--tested',self.ok(*empty))
        self.assertNotIn('--tested',self.ok(*empty,'--tested','The same search found Dee, known to be on p. 4'))
        self.assertIn('tested: The same search found Dee',self.ok('show','Q001','--draft','Q001'))
    def test_a_compiled_account_alone_is_possible_at_most(self):
        s=self.ok('file','Q001',self.scan(),'--type','book','--country','ie','--title','A family history','--entry','Ann; child; A:1',*[x if x!='original' else 'authored' for x in FULL]).split()[0]
        born=('claim','Q001','A:1','birth_date','1801-02-03','--cite',s+'.1:secondary:direct','--reason','x','--next','y')
        self.no('possible at most',*born,'--grade','probable')
        self.ok(*born,'--grade','possible')
        self.ok('finish','Q001','--status','open','--next','More.')
    def test_only_the_entries_two_readers_dispute_are_held_back(self):
        s=self.ok('file','Q001',self.scan(),'--type','baptism','--country','ie','--title','Ann','--entry','Ann; child; A:1','--entry','Tom; father; A:2','--entry','Pat; godfather; A:1',*FULL).split()[0]
        self.ok(*self.link(s,grade='probable'))
        self.ok('read',s,'--as','codex','--text','Ann, d. of Tom. Godfather Pat[?]')
        no=('read',s,'--as','codex','--agrees','no','--note','Pat or Mat')
        self.no('entry numbers',*no,'--differs','9')
        self.no('entry numbers',*no,'--differs','Pat')
        for entry in ('1','2'):
            self.ok(*no,'--differs',entry)
            self.no('compared and agree','finish','Q001','--status','open','--next','More.')
        self.ok(*no)
        self.no('compared and agree','finish','Q001','--status','open','--next','More.')
        self.ok(*no,'--differs','3')
        self.ok('finish','Q001','--status','open','--next','More.')
        self.assertIn('sourced',self.ok('show',s))
        self.assertIn('entry 3 Pat',self.ok('queue','settle'))
        self.assertNotIn(s,self.ok('queue','check'))
        self.ok(*no,'--differs','none')
        self.assertNotIn(s,self.ok('queue','settle'))
        self.assertNotIn(s,self.ok('queue','check'))
    def test_every_page_and_record_behind_an_accepted_parent_is_read_again(self):
        two=self.scan('p2.jpg','page two')
        s=self.ok('file','Q001',self.scan(),two,'--type','baptism','--country','ie','--title','Two pages','--entry','Ann; child; A:1','--entry','Tom; father',*FULL).split()[0]
        self.assertIn('page 1, 2',self.ok(*self.link(s,grade='probable')))
        self.ok('read',s,'--as','codex','--text','cover')
        self.ok('read',s,'--as','codex','--agrees','yes')
        self.no('page 2','finish','Q001','--status','open','--next','More.')
        self.ok('read',s,'--as','codex','--page','2','--text','Tom')
        other=self.file(scan=self.scan('c.jpg','third'))
        self.ok(*self.link(s,'--cite',other+'.2:primary:indirect','--revise','A:1/c1',grade='probable'))
        self.no(other,'finish','Q001','--status','open','--next','More.')
    def test_the_first_reader_cannot_be_the_second(self):
        s=self.file()
        self.ok(*self.link(s))
        self.ok('read',s,'--as','claude','--text','Tom')
        self.ok('finish','Q001','--leave-gaps','--status','open','--next','More.')
        self.ok('start','Q001','--as','codex')
        self.assertIn('another company',self.ok(*self.link(s,'--revise','A:1/c1',grade='probable')))
    def test_only_questions_are_started(self):
        self.no('not a question','start','S0001','--as','codex')
        self.no('two sides','ask','Both?','--next','x','--people','A:1,B:1')
    def test_a_draft_follows_what_others_have_saved(self):
        self.ok('start','Q002','--as','codex')
        self.ok('note','Q001','A:1','One.','--records','S0001')
        self.ok('finish','Q001','--status','open','--next','More.')
        self.ok('note','Q002','A:1','Two.','--records','S0001')
        self.ok('finish','Q002','--status','open','--next','More.')
        self.assertEqual([n['text'] for n in self.main_store()['people']['A:1']['notes']],['One.','Two.'])
    def test_grades_need_their_grounds(self):
        s=self.file()
        self.no('needs a reason','claim','Q001','A:1','father','A:2','--grade','possible','--cite',s+'.2:primary:direct','--next','y')
        self.no('needs a next check','claim','Q001','A:1','father','A:2','--grade','possible','--cite',s+'.2:primary:direct','--reason','y')
        self.no('needs search','claim','Q001','A:1','father','A:2','--grade','proven','--cite',s+'.2:primary:direct','--reason','y')
        self.no('what was expected','claim','Q001','A:1','occupation','weaver','--grade','possible','--cite',s+':primary:negative','--reason','y','--next','z')
        self.no('needs a citation','claim','Q001','A:1','occupation','weaver','--grade','possible','--reason','y','--next','z')
    def test_an_incomplete_citation_cannot_be_saved(self):
        out=self.ok('file','Q001',self.scan(),'--type','baptism','--country','ie','--title','Half done')
        self.assertIn('has no archive',out)
        self.no('has no archive','finish','Q001','--status','open','--next','More.')
        self.ok('file','Q001','--record',out.split()[0],*FULL)
        self.ok('finish','Q001','--status','open','--next','More.')
    def test_an_unread_page_is_filed_with_its_origin_and_carries_nothing(self):
        origin=[x for x in FULL[:12]]
        s=self.ok('file','Q001',self.scan(),'--type','baptism','--country','ie','--title','Unread page','--entry','Ann; child; A:1','--entry','Tom; father',*origin).split()[0]
        self.assertIn('stage: filed',self.ok('show',s,'--draft','Q001'))
        self.no('speculative at most',*self.link(s))
        self.ok(*self.link(s,grade='speculative'))
        self.ok('finish','Q001','--status','open','--next','Read it.')
        self.assertIn(s,self.ok('queue','read'))
        self.ok('start','Q001','--as','claude')
        self.ok('file','Q001','--record',s,'--informant','the priest','--transcription','Ann, daughter of Tom.')
        self.ok(*self.link(s,'--revise','A:1/c1'))
        self.ok('finish','Q001','--status','open','--next','More.')
        self.assertIn(s,self.ok('queue','check'))
    def test_a_page_is_unread_until_its_people_are_listed(self):
        s=self.ok('file','Q001',self.scan(),'--type','baptism','--country','ie','--title','Ann',*FULL).split()[0]
        self.ok('finish','Q001','--status','open','--next','Read it.')
        self.assertIn(s,self.ok('queue','read'))
        self.assertNotIn(s,self.ok('queue','check'))
        self.ok('start','Q001','--as','claude')
        self.ok('file','Q001','--record',s,'--nobody','A blank form.')
        self.no('does not fit','file','Q001','--record',s,'--entry','Ann; child; A:1')
        self.ok('finish','Q001','--status','open','--next','More.')
        self.assertNotIn(s,self.ok('queue','read'))
    def test_a_parent_named_on_file_and_missing_from_the_tree_is_listed(self):
        self.assertIn('extend: 0',self.ok('queue','extend'))
        s=self.ok('file','Q001',self.scan(),'--type','baptism','--country','ie','--title','Tim','--entry','Tim; child; A:3','--entry','Pat; late father of Tim','--entry','Una; mother of Joan','--entry','Pat; witness',*FULL).split()[0]
        self.ok('finish','Q001','--status','open','--next','More.')
        said=self.ok('queue','extend')
        self.assertIn(f'father Pat in {s}.2',said)
        self.assertNotIn('Una',said)
    def test_a_page_that_names_someone_is_weighed_against_what_cites_nothing(self):
        with kin.Kin(self.home).lock():
            store=Store(self.k.main);p=store.load()['people']['A:3']
            p['claims']=[dict(id='A:3/i1',field='birth_date',value='1801-02-03',grade='unreviewed'),dict(id='A:3/i2',field='death_date',value='1870',grade='unreviewed')]
            self.k.save_main(p,'Test')
        self.assertNotIn('A:3/i1',self.ok('queue','cite'))
        s=self.ok('file','Q001',self.scan(),'--type','baptism','--country','ie','--title','Tim','--entry','Tim; child; A:3',*FULL).split()[0]
        self.ok('finish','Q001','--status','open','--next','More.')
        self.assertIn('named in '+s+'.1',self.ok('queue','cite'))
        self.ok('start','Q001','--as','claude')
        self.ok('claim','Q001','A:3','birth_date','1801-02-03','--grade','possible','--cite',s+'.1:primary:direct','--reason','x','--next','y')
        self.ok('finish','Q001','--status','open','--next','More.')
        self.assertNotIn('A:3/',self.ok('queue','cite'))
    def test_a_file_and_a_claim_climb_together(self):
        s=self.file()
        self.ok(*self.link(s))
        top=lambda:self.ok('show','A:1','--draft','Q001')
        self.assertIn('can carry: possible, and no higher because it must wait until an agent from another company',top())
        self.ok('read',s,'--as','codex','--text','Ann, d. of Tom')
        self.ok('read',s,'--as','codex','--agrees','yes')
        self.assertIn('stage: checked',self.ok('show',s,'--draft','Q001'))
        self.assertIn('can carry: probable, and no higher because rests on one record',top())
        self.ok('finish','Q001','--leave-gaps','--status','open','--next','More.')
        self.assertIn('A:1/c1',self.ok('queue','raise'))
        self.assertIn('checked',self.ok('sql',f"select stage from record where id='{s}'"))
        self.assertIn('probable',self.ok('sql',"select ceiling from claim where id='A:1/c1'"))
    def test_one_scan_is_filed_once(self):
        self.file()
        self.no('already filed','file','Q001',self.scan('copy.jpg'),'--type','baptism','--country','ie','--title','Again')
        self.ok('start','Q002','--as','codex')
        self.no('already filed','file','Q002',self.scan('copy.jpg'),'--type','baptism','--country','ie','--title','Again')
    def test_the_two_sides_never_join(self):
        s=self.file()
        self.no('two sides','claim','Q001','A:1','mother','B:1','--grade','possible','--cite',s+'.2:primary:direct','--reason','x','--next','y')
    def test_imported_statements_and_repeats(self):
        s=self.file()
        self.no('imported statement','claim','Q001','A:1','father','A:2','--revise','A:1/i1','--grade','possible','--reason','x')
        self.ok(*self.link(s))
        self.no('already says that',*self.link(s))
        self.ok(*self.link(s,'--revise','A:1/c1',grade='speculative'))
    def test_a_namesake_is_questioned(self):
        self.no('Already here','person','Q001','Tóm Test','--side','A','--records','S0001')
        self.assertIn('A:N1',self.ok('person','Q001','Tom Test','--side','A','--records','S0001','--separate'))
    def test_someone_on_file_is_marked_historical_with_a_reason(self):
        self.no('Say why they are not living','person','Q001','--person','B:1','--clear')
        self.no('takes only','person','Q001','--person','B:1','--historical','Born 1850','--side','B')
        self.no('does not exist','person','Q001','--person','A:99','--historical','Born 1850')
        self.no('needs a name','person','Q001','--historical','Born 1850')
        self.ok('person','Q001','--person','B:1','--historical','Born 1850')
        self.no('already historical','person','Q001','--person','B:1','--historical','Born 1851')
        self.assertIn('may be exported',self.ok('person','Q001','--person','B:1','--clear'))
        self.assertTrue(self.main_store()['people']['B:1']['recent'])
        self.ok('finish','Q001','--status','open','--next','Read on.')
        now=self.main_store()['people']['B:1']
        self.assertNotIn('recent',now)
        self.assertEqual((now['basis'],now['cleared'],now['name'],now['records']),('Born 1850',True,'Dee Other',['S0001']))
    def test_a_saved_page_can_be_cleared_and_keeps_its_entries(self):
        s=self.file()
        self.ok('finish','Q001','--status','open','--next','Read on.')
        self.ok('start','Q001','--as','claude')
        before=self.main_store()['records'][s]['entries']
        self.ok('file','Q001','--record',s,'--clear')
        self.ok('finish','Q001','--status','open','--next','Read on.')
        now=self.main_store()['records'][s]
        self.assertTrue(now['cleared'])
        self.assertEqual(now['entries'],[dict(e,cleared=True) for e in before])
        changed=copy.deepcopy(data:=self.main_store())
        changed['records'][s]['entries'][0]['name']='Someone else'
        self.assertIn(f'{s} has lost or changed its entry 1',kin_store.kept(changed,data))
    def test_someone_marked_living_is_never_made_historical(self):
        n=self.ok('person','Q001','Lee Living','--side','A','--records','S0001','--living').split()[0]
        self.no('marked as living','person','Q001','--person',n,'--historical','Born 1850')
    def test_a_find_needs_a_record(self):
        self.no('needs --records','search','Q001','--what','x','--scope','y','--result','found','--note','z')
    def test_unknown_words_are_refused(self):
        for bad in (('--grade','certain'),('--colour','red')):
            with self.assertRaises(SystemExit),contextlib.redirect_stderr(io.StringIO()):self.run_kin(*self.link('S0001'),*bad)
    def test_a_loop_in_the_tree(self):
        s=self.file()
        self.no('ancestry cycle','claim','Q001','A:2','father','A:1','--grade','probable','--cite',s+'.2:primary:direct','--reason','x','--next','y')

class Guarding(Home):
    def test_hand_edits_stop_everything(self):
        path=self.k.main/'people/A-1.json'
        self.assertFalse(os.stat(path).st_mode&0o222)
        path.chmod(0o600)
        path.write_text(path.read_text().replace('Ann Test','Ane Test'))
        for args in (('start','Q001','--as','claude'),('ask','New?','--next','x'),('check',)):self.no('edited by hand',*args)
        kin.git(self.k.main,'checkout','--','.')
        self.ok('start','Q001','--as','claude')
        draft=self.k.drafts/'Q001/store/people/A-1.json'
        draft.write_text(draft.read_text().replace('Ann Test','Ane Test'))
        self.no('edited by hand','note','Q001','A:1','x','--records','S0001')
    def test_nothing_filed_can_vanish(self):
        before=self.main_store()
        for change in (lambda d:d['people'].pop('A:3'),lambda d:d['people']['A:1']['claims'].clear(),lambda d:d['people']['A:1']['claims'][0].update(value='A:3')):
            after=self.main_store()
            change(after)
            self.assertTrue(kin_store.kept(after,before))
    def test_scans_are_checked(self):
        self.ok('start','Q001','--as','claude')
        s=self.file()
        self.ok('finish','Q001','--status','open','--next','More.')
        scan=next(p for p in self.k.scans.rglob('*.jpg'))
        scan.chmod(0o600)
        scan.write_text('changed')
        self.no('has changed since it was filed','check')
        scan.write_text('pixels')
        (self.k.scans/'IMG_1.jpg').write_text('loose')
        self.no('by hand','check')
    def test_a_commit_made_by_hand_is_noticed(self):
        path=self.k.main/'people/A-1.json'
        path.chmod(0o600)
        path.write_text(path.read_text().replace('Ann Test','Ane Test'))
        kin.git(self.k.main,'commit','-qam','quiet edit')
        self.no('kin did not make','check')
    def test_a_correction_keeps_the_old_text(self):
        self.ok('start','Q001','--as','claude')
        s=self.file()
        self.ok('finish','Q001','--status','open','--next','More.')
        self.ok('start','Q002','--as','codex')
        self.no('--correct','file','Q002','--record',s,'--transcription','Something else')
        self.ok('file','Q002','--record',s,'--transcription','Baptized Ann, daughter of Tim.','--correct','The name is Tim')
        self.ok('finish','Q002','--status','open','--next','More.')
        self.assertIn('daughter of Tom',self.ok('show',s))
        after=self.main_store()
        after['records'][s]['corrections'].clear()
        self.assertTrue(kin_store.kept(after,self.main_store()))
    def test_a_failed_filing_leaves_nothing_behind(self):
        self.ok('start','Q001','--as','claude')
        self.no('date','file','Q001',self.scan(),'--type','baptism','--country','ie','--title','x','--date','1804-13')
        self.assertEqual([p for p in (self.k.drafts/'Q001/scans').rglob('*') if p.is_file()],[])
        first=self.file()
        self.ok('drop','Q001','--as','claude')
        self.ok('start','Q001','--as','claude')
        self.assertNotEqual(self.file(),first)
    def test_a_stop_at_every_step(self):
        """Stop finish at each change it makes to the disk. The next command settles it, and nothing is half saved."""
        self.k.inbox.mkdir()
        for n in range(1,200):
            self.ok('start','Q001','--as','claude')
            page=self.k.inbox/f'{n}.jpg'
            page.write_text(f'pixels {n}')
            s=self.file(scan=page)
            stopped=stop_after(n,lambda:self.run_kin('finish','Q001','--status','open','--next',f'Step {n}.'))
            if not stopped:break
            self.ok('check')
            self.assertEqual(page.exists(),s not in self.main_store()['records'])  # Gone from the inbox only once it is saved.
            if s in self.main_store()['records']:self.assertFalse((self.k.drafts/'Q001').exists())
            else:self.ok('finish','Q001','--status','open','--next',f'Step {n}.')
            self.assertIn(s,self.main_store()['records'])
        self.assertGreater(n,8)
    def test_a_download_leaves_the_inbox_only_when_it_is_saved(self):
        box=self.k.inbox/'box-1'
        box.mkdir(parents=True)
        for n in (1,2):(box/f'{n}.jpg').write_text(f'pixels {n}')
        self.assertIn('Nothing says where these came from',self.ok('check'))
        (box/'source.txt').write_text('Test archive, images 1-2')
        said=self.ok('check')
        self.assertIn('2 unfiled downloads',said)
        self.assertNotIn('Nothing says',said)
        self.ok('start','Q001','--as','claude')
        self.file(scan='box-1/1.jpg')
        self.ok('drop','Q001','--as','claude')
        self.assertTrue((box/'1.jpg').is_file())
        self.ok('start','Q001','--as','claude')
        self.file(scan='box-1/1.jpg')
        self.assertTrue((box/'1.jpg').is_file())
        self.ok('finish','Q001','--status','open','--next','More.')
        self.assertEqual(sorted(p.name for p in box.iterdir()),['2.jpg','source.txt'])
        (box/'again.jpg').write_text('pixels 1')
        self.assertIn('already filed under S0003',self.ok('check'))
    def test_loose_pictures_in_the_workspace_are_named(self):
        for name in ('scan.jpg','report.pdf','share/tree.png'):
            path=self.home/'workspace'/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(name)
        said=self.ok('check')
        self.assertIn('workspace/scan.jpg is not filed',said)
        self.assertNotIn('report.pdf',said)
        self.assertNotIn('tree.png',said)
    def test_only_the_cleared_history_is_exported(self):
        data=self.main_store()
        data['people']['A:1'].update(cleared=True)
        data['people']['B:1'].update(cleared=True)
        data['records']['S0001'].update(cleared=True,entries=[dict(n=1,name='Living Person',role='x'),dict(n=2,name='Ann',role='y',cleared=True),dict(n=3,name='Dee Other',role='z',near='B:1',cleared=True)])
        out=kin_store.cleared(data)
        self.assertEqual(list(out['people']),['A:1'])
        self.assertNotIn('Living Person',str(out))
        self.assertNotIn('Dee Other',str(out))
        self.assertNotIn('A:2',str(out))
        self.assertEqual(out['questions'],{})
        cites=lambda *ids:[dict(record=i,information='primary',evidence='direct') for i in ids]
        claim=dict(field='occupation',value='miller',grade='probable',reason='It says so.',next='Look on.',cleared=True)
        data['people']['A:1']['claims']=[dict(claim,id='A:1/one',cites=cites('S0002')),dict(claim,id='A:1/two',cites=cites('S0001','S0002'),addresses=['A:1/one'])]
        found=kin_store.cleared(data)['people']['A:1']['claims']
        self.assertEqual([(c['id'],[t['record'] for t in c['cites']],'addresses' in c) for c in found],[('A:1/two',['S0001'],False)])

    def test_the_text_of_a_page_naming_someone_private_or_recent_stays_here(self):
        data=self.main_store()
        text=dict(cleared=True,transcription='Dee, daughter, 14',informant='Dee')
        data['records']['S0001'].update(text,date='1850',entries=[dict(n=1,name='Dee',role='daughter',near='B:1')])
        self.assertNotIn('Dee',str(kin_store.cleared(data)))
        data['records']['S0001']['entries'][0]['near']='A:1'
        self.assertIn('Dee, daughter',str(kin_store.cleared(data)))
        data['records']['S0001']['date']='1950'
        self.assertNotIn('Dee',str(kin_store.cleared(data)))
    def test_a_private_name_passes_only_in_the_export_and_only_for_a_cleared_namesake(self):
        data=self.main_store()
        self.assertIn('Dee Other',privacy.private_names(data))
        data['people']['A:3'].update(name='Dee Other')
        self.assertIn('Dee Other',privacy.private_names(data))
        data['people']['A:3'].update(cleared=True,recent=True)
        self.assertIn('Dee Other',privacy.private_names(data))
        data['people']['A:3'].pop('recent')
        self.assertNotIn('Dee Other',privacy.private_names(data))
    def test_an_export_stops_at_a_private_name_and_stays_out_of_the_code(self):
        self.ok('start','Q001','--as','claude')
        s=self.file()
        self.ok('file','Q001','--record',s,'--clear')
        self.ok('person','Q001','--person','A:1','--clear')
        self.ok('finish','Q001','--status','open','--next','Read on.')
        self.no('code folder','export','--to',kin.ROOT/'out.json')
        self.ok('export')
        self.assertIn('Baptism of Ann',(self.home/'out/cleared.json').read_text())
        self.ok('start','Q002','--as','claude')
        self.ok('file','Q002','--record',s,'--title','Baptism with Dee Other','--correct','Full title')
        self.ok('finish','Q002','--status','open','--next','Read on.')
        self.no('name someone private: '+s,'export')
        self.ok('start','Q002','--as','claude')
        self.no('Choose --clear or --keep-back','file','Q002','--record',s,'--clear','--keep-back')
        self.ok('file','Q002','--record',s,'--keep-back')
        self.ok('finish','Q002','--status','open','--next','Read on.')
        self.ok('export')
        self.assertNotIn(s,(self.home/'out/cleared.json').read_text())
        kept=self.main_store()['records'][s]
        self.assertEqual((kept['title'],any(x.get('cleared') for x in [kept]+kept['entries'])),('Baptism with Dee Other',False))

class Folder(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(settings.reset)
        self.addCleanup(lambda:subprocess.run(['chmod','-R','u+w',tmp.name]))
        self.home=Path(tmp.name).resolve()/'family'
    run_kin,ok,no=Home.run_kin,Home.ok,Home.no
    def test_a_new_family_starts_with_one_person_or_two(self):
        self.no('kin init','next')
        self.no('Give the name','init')
        self.ok('init','Ann Test','--partner','Ben Test','--country','ie')
        self.no('already holds','init','Ann Test')
        self.assertIn('Ann Test (A:1)',self.ok('tree'))
        self.assertIn('Recent, private',self.ok('show','B:1'))
        self.assertIn('0 of 32',self.ok('goal','--score'))
        self.assertIn('finish',(self.home/'AGENTS.md').read_text())
    def test_one_person_alone_has_one_side(self):
        self.ok('init','Ann Test')
        self.assertIn('0 of 16',self.ok('goal','--score'))
        self.assertTrue((self.home/'out/tree.html').is_file())
    def test_the_invented_family_opens_everywhere(self):
        self.ok('init','--sample')
        self.assertIn('Every ID resolves and every scan matches',self.ok('check'))
        self.assertIn('Q001',self.ok('next'))
        self.assertIn('checked',self.ok('queue'))
        self.assertIn('Quillfeather',(self.home/'out/tree.html').read_text())
        self.assertIn('L001',self.ok('requests'))
        self.assertIn('all.html',self.ok('page'))
        self.assertNotIn('Quillfeather',(self.ok('page','picture'),(self.home/'out/pages/picture.html').read_text())[1])
        self.ok('page','line','A:6')
        self.assertIn('The Quillfeather line',(self.home/'out/pages/line-A6.html').read_text())
        self.no('not a person','page','tree','A:99')
        self.assertIn('pairs.html',self.ok('page','story','pairs-B10-B29-B4-B5').replace('-B10-B29-B4-B5',''))
        self.assertIn('2 found',self.ok('story'))
        self.assertIn('0 loose ends',self.ok('lint'))
        self.no('no story','story','pairs-A1')
        self.ok('export')
    def test_the_family_stays_out_of_the_code_folder(self):
        self.home=kin.ROOT/'family'
        self.no('outside the code folder','init','Ann Test')
        self.assertFalse(self.home.exists())
    def test_settings(self):
        self.home.mkdir()
        write=lambda **k:(self.home/'kin.json').write_text(json.dumps(k))
        for bad,why in ((dict(sides=['A']),'sides lists'),(dict(sides=['A:1','A:2']),'letter of their own'),(dict(colour='red'),'unknown setting'),(dict(owner=1),'should be text'),(dict(readers={'Ann':'x'}),'small letters')):
            write(**bad)
            self.no(why,'next')
        write(sides=['X:9','Y:R2'],owner='Ann',readers={'robin':'nest'})
        self.assertIsNone(settings.load(self.home))
        self.assertEqual((settings.sides(),settings.possessive(),kin_store.company('robin-two')),(['X','Y'],'Ann’s','nest'))
        settings.reset()
        self.assertEqual((kin_store.ROOTS,kin_store.company('robin')),(['A:1','B:1'],'robin'))

class Names(unittest.TestCase):
    def test_dates(self):
        for v,w in (('1804-05-06','1804-05-06'),('1780~','c. 1780'),('144X~','c. 1440s'),('1890/1891','1890–1891'),('1801/..','after 1801'),('../1801','before 1801')):
            self.assertTrue(is_date(v),v)
            self.assertEqual(said(v),w)
        for v in ('1804-13','1804-02-30','c. 1780','May 1804','',None,1804):self.assertFalse(is_date(v),v)
    def test_scan_names(self):
        r=dict(id='S0009',country='ca',type='marriage',names='DeTest Œuvré',place='Testœur',date='1804-05')
        self.assertEqual(scan_name(r,2,'.JPG'),'ca/1804-05_testoeur_marriage_detest-oeuvre_S0009_p2.jpg')
        self.assertEqual(scan_name(dict(id='S0009',country='ca',type='map'),1,'.png'),'ca/undated_no-place_map_no-names_S0009_p1.png')
if __name__=='__main__':unittest.main()
