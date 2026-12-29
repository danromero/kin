"""An invented family, to try kin on. Nobody here ever lived, and the two pages were drawn for it."""
from pathlib import Path
from kin_store import digest

PAGES=Path(__file__).resolve().parents[1]/'sample'
SCANS={'ie/1851-03-09_bally-sample_baptism_quillfeather_S0002_p1.png':PAGES/'baptism.png',
       'ie/1849-02-11_bally-sample_marriage_quillfeather-ottergale_S0003_p1.png':PAGES/'marriage.png'}

def scans():return SCANS

def data():
    names=list(SCANS)
    page=lambda n:dict(name=names[n],sha256=digest(SCANS[names[n]]))
    def record(key,title,**more):return dict(id=key,title=title,**more)
    def person(key,name,records,claims=(),**more):
        claims=[dict(id=f'{key}/{"i" if c["grade"]=="unreviewed" else "c"}{n}',**c) for n,c in enumerate(claims,1)]
        return dict(dict(id=key,name=name,records=records,**more),**({'claims':claims} if claims else {}))
    said=lambda f,v:dict(field=f,value=v,grade='unreviewed',label='supported',cites=[dict(record='S0001')])
    def judged(f,v,grade,cite,reason,then):
        s,e=cite.split('.')
        return dict(field=f,value=v,grade=grade,cites=[dict(record=s,entry=int(e),information='primary',evidence='direct')],reason=reason,next=then,by=['claude'])
    full=dict(country='ie',place='Bally Sample',archive='Sample Parish Archive',accessed='2026-01-02',kind='original',copy='image',informant='The parish priest',read_by=['claude'],cleared=True)
    entry=lambda n,name,role,near=None:dict(dict(n=n,name=name,role=role,cleared=True),**({'near':near} if near else {}))
    baptism='9 March 1851. Baptized Orla, daughter of Fergus Quillfeather and Nuala Ottergale. Sponsor, Hob Marrowby.'
    marriage='11 February 1849. Married Fergus Quillfeather, son of Cormac, and Nuala Ottergale. Witness, Hob Marrowby.'
    seen=lambda n,text:[dict(by='codex',date='2026-01-03',sha256=page(n)['sha256'],text=text,agrees='yes')]
    A,B='S0002','S0003'
    return [
        record('S0001','What the family remembers',type='account',country='ie',incomplete=True),
        record(A,'Baptism of Orla Quillfeather',type='baptism',date='1851-03-09',names='Quillfeather',locator='Baptisms, page 12',url='https://example.org/baptisms/12',
               transcription=baptism,entries=[entry(1,'Orla Quillfeather','child','A:3'),entry(2,'Fergus Quillfeather','father of Orla','A:4'),entry(3,'Nuala Ottergale','mother of Orla','A:5'),entry(4,'Hob Marrowby','sponsor')],
               scans=[page(0)],blind=seen(0,baptism),**full),
        record(B,'Marriage of Fergus Quillfeather and Nuala Ottergale',type='marriage',date='1849-02-11',names='Quillfeather Ottergale',locator='Marriages, page 7',url='https://example.org/marriages/7',
               transcription=marriage,entries=[entry(1,'Fergus Quillfeather','groom','A:4'),entry(2,'Cormac Quillfeather','father of groom','A:6'),entry(3,'Nuala Ottergale','bride','A:5'),entry(4,'Hob Marrowby','witness')],
               scans=[page(1)],**full),
        person('A:1','Tansy Quillfeather',['S0001'],[said('father','A:2')],recent=True),
        person('A:2','Barnaby Quillfeather',['S0001'],[said('mother','A:3'),said('birth_date','1880')],recent=True),
        person('A:3','Orla Quillfeather',[A],[judged('father','A:4','probable',A+'.2','Named as her father.','Look for a second record that names him.'),
                                              judged('mother','A:5','probable',A+'.3','Named as her mother.','Look for a second record that names her.'),
                                              judged('baptism_date','1851-03-09','probable',A+'.1','Entered on the day.','Check the civil register.')],basis='Baptized 1851',cleared=True),
        person('A:4','Fergus Quillfeather',[A,B],[judged('father','A:6','possible',B+'.2','Named as his father. Nobody has read the page a second time.','Ask another company to read the page.')],basis='Married 1849',cleared=True),
        person('A:5','Nuala Ottergale',[A,B],basis='Married 1849',cleared=True),
        person('A:6','Cormac Quillfeather',[B],basis='Had a married son in 1849',cleared=True),
        person('B:1','Linus Fenwhistle',['S0001'],[said('mother','B:2')],recent=True),
        person('B:2','Petra Fenwhistle',['S0001'],recent=True),
        dict(id='Q001',title='Who was Cormac Quillfeather’s wife?',status='open',next='Read the baptisms for 1820 to 1830.',people=['A:4','A:6'],rank=1,
             searches=[dict(date='2026-01-04',what='Is there a baptism for Fergus?',scope='Bally Sample baptisms, 1826, every page',result='read_in_full',note='No Quillfeather in that year.',by='claude')]),
        dict(id='Q002',title='Who were all the children of Fergus and Nuala?',status='open',next='Read the baptisms from 1849 to 1870.',people=['A:4','A:5'],
             family=dict(parents=['A:4','A:5'],children=['A:3'],mentions=['A son, seen in the 1853 index'],record=A)),
        dict(id='L001',title='Civil marriage of Fergus and Nuala',to='Sample County Clerk',asks='The 1849 marriage certificate',questions=['Q001'],cost='$10, seen 4 January 2026',
             events=[dict(step='drafted',date='2026-01-04',by='claude',note='Ready to send.')])]
