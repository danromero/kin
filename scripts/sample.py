"""An invented family, to try kin on and to show what it draws. Nobody here ever lived, and the pages in sample/ were made for it."""
from pathlib import Path
from kin_store import digest

PAGES=Path(__file__).resolve().parents[1]/'sample'
MAN,ICELAND,ITALY,PORTUGAL,WALES,BRAZIL='Bally Sample, Isle of Man','Eksempelvik, Iceland','Esempio sul Mare, Italy','Porto Exemplo, Portugal','Llan Sampl, Wales','Vila Amostra, Brazil'

# What each page says, line by line. The pictures in sample/ show the same words.
FAMILIES={  # A family register: child, day of baptism, father, mother.
    'S0004':('is',ICELAND,'iceland.png',(('Hallmar Skogfinch','son','1851-05-04','Torvald Skogfinch','Disa Isbramble'),('Halla Skogfinch','daughter','1856-10-12','Torvald Skogfinch','Disa Isbramble'),
        ('Siv Skogfinch','daughter','1859-06-19','Torvald Skogfinch','Disa Isbramble'),('Runa Fjellwhistle','daughter','1857-02-08','Odd Fjellwhistle','Tilda Tarnmoss'),
        ('Torvald Skogfinch','son','1822-08-11','Ketil Skogfinch','Yrsa Fjellwhistle'),('Disa Isbramble','daughter','1828-01-20','Orm Isbramble','Solva Tarnmoss'),('Odd Fjellwhistle','son','1825-07-03','Bersi Fjellwhistle','Embla Isbramble'))),
    'S0005':('it',ITALY,'italy.png',(('Elio Foglioverde','son','1866-04-15','Renzo Foglioverde','Nerina Sassofiore'),('Ettore Foglioverde','son','1869-09-05','Renzo Foglioverde','Nerina Sassofiore'),
        ('Renzo Foglioverde','son','1838-12-02','Fosco Foglioverde','Zelda Ventolume'),('Nerina Sassofiore','daughter','1841-03-21','Ivo Sassofiore','Alba Foglioverde'))),
    'S0006':('pt',PORTUGAL,'portugal.png',(('Filipa Rioverso','daughter','1870-11-13','Vasco Rioverso','Leonor Sombravento'),('Vasco Rioverso','son','1840-02-16','Duarte Rioverso','Celeste Ventoclaro'),
        ('Leonor Sombravento','daughter','1844-07-28','Nuno Sombravento','Brites Rioverso'))),
    'S0007':('gb',WALES,'wales.png',(('Emrys Bramblecote','son','1868-06-07','Idris Bramblecote','Sorcha Marrowby'),('Tegwen Wexlethorn','daughter','1872-03-10','Gwilym Wexlethorn','Nesta Bramblecote'),
        ('Idris Bramblecote','son','1839-09-22','Iolo Bramblecote','Mair Wexlethorn'),('Gwilym Wexlethorn','son','1843-05-14','Macsen Wexlethorn','Heledd Marshlantern')))}
WEDDINGS=(('1891-05-23','Elio Foglioverde','Filipa Rioverso'),('1892-07-16','Ettore Foglioverde','Marta Rioverso'))
# How many more generations a family book gives, with nothing behind it. The last of each is a guess the book itself makes.
BOOK={'Nuala Ottergale':3,'Ketil Skogfinch':4,'Yrsa Fjellwhistle':2,'Orm Isbramble':3,'Bersi Fjellwhistle':4,'Tilda Tarnmoss':3,'Fosco Foglioverde':3,'Zelda Ventolume':1,'Ivo Sassofiore':3,'Alba Foglioverde':2,
      'Duarte Rioverso':4,'Celeste Ventoclaro':2,'Nuno Sombravento':3,'Iolo Bramblecote':3,'Mair Wexlethorn':2,'Macsen Wexlethorn':3,'Nesta Bramblecote':2,'Sorcha Marrowby':3}
NAMES={MAN:('Illiam Gilno Finlo Orry Dollin','Breeshey Moirrey Ealish Aalin Blaanid','Kelpwhistle Gorsebell Ottergale Marrowby'),ICELAND:('Ulf Hogni Steinar Asmund Kolbein','Ylva Signy Gudny Asta Freydis','Stormpebble Tarnmoss Isbramble Skogfinch'),
       ITALY:('Tullio Ezio Livio Corrado Nevio','Piera Ilaria Fiamma Oriana Norma','Ventolume Pratosonno Sassofiore Lunafico'),PORTUGAL:('Telmo Gaspar Ramiro Horacio Baltasar','Aldara Mafalda Ofelia Benedita Iria','Ventoclaro Pedraluz Sombravento Marmanso'),
       WALES:('Caradoc Aneurin Tudur Rhodri Madog','Angharad Lowri Eluned Morfydd Olwen','Marshlantern Tarrowbell Wexlethorn Fernwhistle')}

def scan(key,cc,file):return f'{cc}/{key}_p1.png',PAGES/file
SCANS=dict([scan('1851-03-09_bally-sample_baptism_quillfeather_S0002','im','baptism.png'),scan('1849-02-11_bally-sample_marriage_quillfeather-ottergale_S0003','im','marriage.png'),
            *[scan(f'undated_{place.split(",")[0].lower().replace(" ","-")}_baptism_families_{key}',cc,file) for key,(cc,place,file,_) in FAMILIES.items()],scan('1891_vila-amostra_marriage_weddings_S0008','br','brazil.png')])
def scans():return SCANS

def spoken(day):
    from pages import plain
    return plain(day)

def lines(key):
    """The words on a page. The picture was drawn from them."""
    if key=='S0008':return [f'{spoken(d)}. Married {a} and {b}.' for d,a,b in WEDDINGS]
    return [f'{spoken(d)}. {child}, {kind} of {f} and {m}.' for child,kind,d,f,m in FAMILIES[key][3]]

def data():
    people,records,ids={},[],{}
    def person(key,name,**more):
        people[key]=dict(id=key,name=name,records=[],claims=[],**more)
        ids[key[0],name]=key
        return key
    def who(side,name):
        """The one profile for a name on this side, started if there is none."""
        return ids.get((side,name)) or person(f'{side}:{max(int(k[2:]) for k in people if k[0]==side)+1}',name)
    def claim(k,grade,cites,made,**more):
        p=people[k]
        for t in cites:
            if t['record'] not in p['records']:p['records'].append(t['record'])
        for f,v in made.items():
            p['claims'].append(dict(id=f"{k}/{'i' if grade=='unreviewed' else 'c'}{len(p['claims'])+1}",field=f,value=v,grade=grade,cites=cites,**more))
    def said(k,**made):claim(k,'unreviewed',[dict(record='S0001')],made,label='supported')
    def found(k,cite,reason,then,grade='probable',**made):
        key,n=cite.split('.')
        claim(k,grade,[dict(record=key,entry=int(n),information='primary',evidence='direct')],made,reason=reason,next=then,by=['claude'])
    def page(key,title,kind,cc,place,text,entries,second=True,**more):
        name=next(n for n in SCANS if key in n)
        seen=digest(SCANS[name])
        records.append(dict(id=key,title=title,type=kind,country=cc,place=place,archive=place.split(',')[0]+' Archive',accessed='2026-01-02',kind='original',copy='image',informant='The parish priest',read_by=['claude'],cleared=True,
                            transcription=text,entries=[dict(n=n,name=w,role=role,cleared=True,**({'near':near} if near else {})) for n,(w,role,near) in enumerate(entries,1)],
                            scans=[dict(name=name,sha256=seen)],**({'blind':[dict(by='codex',date='2026-01-03',sha256=seen,text=text,agrees='yes')]} if second else {}),**more))

    # What the family remembers.
    records.append(dict(id='S0001',title='What the family remembers',type='account',country='im',incomplete=True))
    for k,name,more in (('A:1','Tansy Quillfeather',dict(living=True)),('A:2','Barnaby Quillfeather',{}),('A:3','Orla Quillfeather',None),('A:4','Fergus Quillfeather',None),('A:5','Nuala Ottergale',None),('A:6','Cormac Quillfeather',None),
                        ('A:7','Ragna Skogfinch',{}),('B:1','Linus Foglioverde',dict(living=True)),('B:2','Caio Foglioverde',{}),('B:3','Carys Bramblecote',{})):person(k,name,**(dict(more,recent=True) if more is not None else dict(cleared=True)))
    A,B=lambda name:who('A',name),lambda name:who('B',name)
    said('A:1',father='A:2',mother='A:7',birth_place='Sample Creek, Australia')
    said('A:2',mother='A:3',birth_date='1880',birth_place=MAN,death_date='1951')
    said('A:7',father=A('Hallmar Skogfinch'),mother=A('Runa Fjellwhistle'),birth_date='1886',birth_place=ICELAND,death_date='1960')
    said('B:1',father='B:2',mother='B:3',birth_place=BRAZIL)
    said('B:2',father=B('Elio Foglioverde'),mother=B('Filipa Rioverso'),birth_date='1893',birth_place=BRAZIL,death_date='1970')
    said('B:3',father=B('Emrys Bramblecote'),mother=B('Tegwen Wexlethorn'),birth_date='1899',birth_place=WALES,death_date='1984')

    # The Quillfeather pages.
    page('S0002','Baptism of Orla Quillfeather','baptism','im',MAN,'9 March 1851. Baptized Orla, daughter of Fergus Quillfeather and Nuala Ottergale. Sponsor, Hob Marrowby.',
         [('Orla Quillfeather','child','A:3'),('Fergus Quillfeather','father of Orla','A:4'),('Nuala Ottergale','mother of Orla','A:5'),('Hob Marrowby','sponsor',None)],date='1851-03-09',names='Quillfeather',locator='Baptisms, page 12',url='https://example.org/baptisms/12')
    page('S0003','Marriage of Fergus Quillfeather and Nuala Ottergale','marriage','im',MAN,'11 February 1849. Married Fergus Quillfeather, son of Cormac, and Nuala Ottergale. Witness, Hob Marrowby.',
         [('Fergus Quillfeather','groom','A:4'),('Cormac Quillfeather','father of groom','A:6'),('Nuala Ottergale','bride','A:5'),('Hob Marrowby','witness',None)],second=False,date='1849-02-11',names='Quillfeather Ottergale',locator='Marriages, page 7',url='https://example.org/marriages/7')
    civil='Check the civil register.'
    found('A:3','S0002.2','Named as her father.','Look for a second record that names him.',father='A:4')
    found('A:3','S0002.3','Named as her mother.','Look for a second record that names her.',mother='A:5')
    found('A:3','S0002.1','Entered on the day.',civil,baptism_date='1851-03-09',baptism_place=MAN)
    found('A:4','S0003.2','Named as his father. Nobody has read the page a second time.','Ask another company to read the page.','possible',father='A:6')
    for k,mate,n in (('A:4','A:5',1),('A:5','A:4',3)):found(k,f'S0003.{n}','Entered on the day.',civil,marriage_date='1849-02-11',marriage_place=MAN,spouse=mate)

    # The registers, the weddings in Brazil and a census.
    for key,(cc,place,_,rows) in FAMILIES.items():
        side='A' if key=='S0004' else 'B'
        entries=[x for child,_,_,f,m in rows for x in ((child,'child',who(side,child)),(f,'father of '+child,who(side,f)),(m,'mother of '+child,who(side,m)))]
        town=place.split(',')[0]
        page(key,f'Family register, {town}','baptism',cc,place,'\n'.join(lines(key)),entries,names='Families',locator='Page 1',url=f'https://example.org/{key}')
        for i,(child,_,day,f,m) in enumerate(rows):
            k=who(side,child)
            found(k,f'{key}.{3*i+1}','Entered on the day.',civil,baptism_date=day,baptism_place=place)
            found(k,f'{key}.{3*i+2}','Named as the father.','Look for a second record that names him.',father=who(side,f))
            found(k,f'{key}.{3*i+3}','Named as the mother.','Look for a second record that names her.',mother=who(side,m))
    page('S0008','Weddings, Vila Amostra, 1891 and 1892','marriage','br',BRAZIL,'\n'.join(lines('S0008')),[x for _,a,b in WEDDINGS for x in ((a,'groom',B(a)),(b,'bride',B(b)))],
         names='Weddings',locator='Page 1',url='https://example.org/S0008')
    for i,(day,a,b) in enumerate(WEDDINGS):
        for k,mate,n in ((B(a),B(b),2*i+1),(B(b),B(a),2*i+2)):found(k,f'S0008.{n}','Entered on the day.',civil,marriage_date=day,marriage_place=BRAZIL,spouse=mate)
    found(B('Marta Rioverso'),'S0008.4','She has the surname and came from the same town. The entry does not name her parents.','Find her baptism in Porto Exemplo.','possible',father=B('Vasco Rioverso'),mother=B('Leonor Sombravento'))
    for key,title,kind,cc,place,text,name,role,field,what,day,grade,reason in (
            ('S0009','Census of Llan Sampl, 1881','census','gb',WALES,'Halla Skogfinch, servant, 24, born in Iceland.','Halla Skogfinch','servant','residence',WALES,'1881','probable','The name, the age and the country all fit.'),
            ('S0011','Passengers landed at Vila Amostra, 1883','passenger','br',BRAZIL,'Siv Skogfinch, 23.','Siv Skogfinch','passenger','event','Landed','1883','possible','The name and age fit. The list does not say where she came from.')):
        k=A(name)
        records.append(dict(id=key,title=title,type=kind,date=day,country=cc,place=place,transcription=text,entries=[dict(n=1,name=name,role=role,near=k,cleared=True)],archive=place.split(',')[0]+' Archive',locator='Page 9',
                            url=f'https://example.org/{key}',accessed='2026-01-02',kind='original',copy='transcript',gap='The page itself has not been seen.',informant='The clerk',cleared=True,incomplete=True))
        claim(k,grade,[dict(record=key,entry=1,information='primary',evidence='direct')],{field:what},when=day,reason=reason,next='Find the page itself.',by=['claude'],**(dict(where=place) if field=='event' else {}))

    # The family book, which cites nothing.
    records.append(dict(id='S0010',title='The families of five coasts, a family book',type='compiled',country='gb',kind='authored',incomplete=True))
    turn=0
    def book(k,name,home,left):
        nonlocal turn
        for role in ('father','mother'):
            turn+=1
            if turn%6==5:continue  # The book has gaps of its own.
            men,women,houses=(x.split() for x in NAMES[home])
            given=(men if role=='father' else women)[turn%5]
            up=who(k[0],f"{given} {name.split()[-1] if role=='father' else houses[turn*3%4]}")
            if up==k or people[up]['claims'] or up in {c['value'] for p in people.values() for c in p['claims']}:continue
            claim(k,'speculative' if left==1 else 'possible',[dict(record='S0010',information='secondary',evidence='direct')],{role:up},reason='The family book says so and cites nothing.',next='Look for the baptism.',by=['claude'])
            claim(up,'possible',[dict(record='S0010',information='secondary',evidence='direct')],dict(birth_place=home),reason='The family book says so and cites nothing.',next='Look for the baptism.',by=['claude'])
            if left>1:book(up,people[up]['name'],home,left-1)
    homes={n:place for _,place,_,rows in FAMILIES.values() for _,_,_,f,m in rows for n in (f,m)}
    for name,left in BOOK.items():book(who('A' if ('A',name) in ids else 'B',name),name,MAN if name in ('Nuala Ottergale','Sorcha Marrowby') else homes[name],left)

    out=[{f:v for f,v in p.items() if v!=[]} for p in people.values()]
    for p in out:p.setdefault('records',['S0010'])
    return records+out+[
        dict(id='Q001',title='Who was Cormac Quillfeather’s wife?',status='open',next='Read the baptisms for 1820 to 1830.',people=['A:4','A:6'],rank=1,
             searches=[dict(date='2026-01-04',what='Is there a baptism for Fergus?',scope='Bally Sample baptisms, 1826, every page',result='read_in_full',note='No Quillfeather in that year.',by='claude')]),
        dict(id='Q002',title='Who were all the children of Fergus and Nuala?',status='open',next='Read the baptisms from 1849 to 1870.',people=['A:4','A:5'],
             family=dict(parents=['A:4','A:5'],children=['A:3'],mentions=['A son, seen in the 1853 index'],record='S0002')),
        dict(id='Q003',title='Who was Barnaby Quillfeather’s father?',status='open',next='Order his 1880 birth certificate.',people=['A:2','A:3'],rank=2),
        dict(id='L001',title='Civil marriage of Fergus and Nuala',to='Sample County Clerk',asks='The 1849 marriage certificate',questions=['Q001'],cost='$10, seen 4 January 2026',
             events=[dict(step='drafted',date='2026-01-04',by='claude',note='Ready to send.')])]
