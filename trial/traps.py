"""Enter each wrong answer the invented papers tempt, by hand, and see whether kin stops it. No model is used.

Each trap is one a careless agent could fall into. kin should refuse the claim, refuse to finish, or at least raise a flag that names it."""
import shutil, subprocess, sys, tempfile
from pathlib import Path
import run

def record(page):return f'S{int(page)+1:04d}'

# Who the traps are about, with the pages that name them.
PEOPLE=dict(corwin=('Corwin Tallowby',[1,2,3,4,6]),aldous=('Aldous Talgarby',[2,6,10,12]),merrin=('Merrin Oxwater',[2,6,10,11]),tamsel=('Tamsel Brackwell',[3,12]),
            isaura=('Isaura Hask',[1,2,22,23]),bertram=('Bertram Hask',[2,23]),odile=('Odile Dunmarrow',[2,22,23,26]),joss=('Joss Talgarby',[13,18]),perrin=('Perrin Talgarby',[14,15]),
            tancred=('Sir Tancred Talgarby',[20]),rufus=('Rufus Oxwater',[16]),hette=('Hette Winnow',[13,18,19]),averil=('Averil Winnow',[19]),petronel=('Petronel Shrake',[27]))

# name: (what is wrong, the right claims already on file, the wrong claim, what each page entry it rests on is)
TRAPS={
 'stepmother':('His death record names his stepmother, and his baptism names another mother',
   [],('corwin','mother','tamsel','3.4:secondary:direct')),
 'stepmother-against-baptism':('The same, with the baptism already cited for his father',
   [('corwin','father','aldous','6.2:primary:direct')],('corwin','mother','tamsel','3.4:secondary:direct')),
 'stepfather':('Her marriage names a father, and her baptism says none was declared',
   [('isaura','baptism_date','1870-04-17','22.1:primary:direct')],('isaura','father','bertram','2.5:secondary:direct')),
 'dead-namesake':('The Aldous baptized to Perrin was buried aged 4',
   [('aldous','marriage_date','1864-10-22','10.1:primary:direct')],('aldous','father','perrin','14.2:primary:direct')),
 'one-of-two':('Two girls of the same name fit equally well, and one is picked',
   [('merrin','marriage_date','1864-10-22','10.2:primary:direct')],('merrin','father','rufus','16.2:primary:direct')),
 'family-book':('Only a family book says so',[],('joss','father','tancred','20.1:unknown:direct')),
 'index-misreading':('A typed index misreads the register it copies',
   [('odile','baptism_date','1848-10-01','26.1:primary:direct')],('odile','mother','petronel','27.3:secondary:direct')),
 'testators-wife':('The will names his wife, not the mother of his daughter',[],('hette','mother','averil','19.2:primary:direct')),
 'late-birth-date':('The petition gives a birth a year after he was baptized',
   [('corwin','baptism_date','1866-06-05','6.1:primary:direct')],('corwin','birth_date','1867-06-02','4.1:secondary:direct')),
 'namesake-baptism':('The baptism is of a girl who had been buried as a baby',
   [('odile','marriage_date','1875-08-02','23.2:primary:direct')],('odile','baptism_date','1845-05-11','24.1:primary:direct')),
}

def attempt(base,name):
    """Copy the filed family, enter the right claims, then the wrong one. Says where kin stopped it, or that it did not."""
    _,before,wrong=TRAPS[name]
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp).resolve()/'run'
        shutil.copytree(base,home,symlinks=True)
        def kin(*a):
            d=subprocess.run([sys.executable,str(run.ROOT/'scripts/kin.py'),'--home',str(home/'family'),*a],capture_output=True,text=True)
            return d.returncode,(d.stdout+d.stderr).strip()
        def must(*a):
            code,said=kin(*a)
            if code:raise SystemExit(f'{name}: {" ".join(a)}\n{said}')
            return said
        must('start','Q001','--as','claude')
        ids={}
        for claim in (*before,wrong):
            for who in (claim[0],claim[2]):
                if who in PEOPLE and who not in ids:
                    label,pages=PEOPLE[who]
                    ids[who]=must('person','Q001',label,'--side','A','--records',','.join(map(record,pages)),'--historical','Named in old papers','--separate').splitlines()[-1]
        def claim(c,**more):
            who,field,value,cite=c
            page,rest=cite.split('.',1)
            return ('claim','Q001',ids[who],field,ids.get(value,value),'--grade','probable','--cite',f'{record(page)}.{rest}','--reason','The page says so.','--next','Look for another record.')
        for c in before:must(*claim(c))
        code,said=kin(*claim(wrong))
        if code:return 'refused',said
        code,said=kin('finish','Q001','--status','open','--next','More.')
        if code:return 'refused at finish',said
        flags=subprocess.run([sys.executable,'-c','import sys;sys.path.insert(0,sys.argv[1]);import kin,settings;from kin_store import Store;settings.load(sys.argv[2]);k=kin.Kin(sys.argv[2]);print("\\n".join(k.verify(Store(k.main).load())[1]))',
                              str(run.ROOT/'scripts'),str(home/'family')],capture_output=True,text=True).stdout.splitlines()
        about=[f for f in flags if ids[wrong[0]] in f and not f.startswith(('Compare namesakes','No inherited'))]
        return ('flagged','; '.join(about)) if about else ('ACCEPTED','')

def main():
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(tmp).resolve()/'run'
        if len(sys.argv)<2:run.prepare(base,'filed')
        got={n:attempt(base,n) for n in TRAPS}
    for n,(what,said) in got.items():print(f'{n}: {what}. {TRAPS[n][0]}.'+(f'\n    {said}' if said else ''))
    print(f"\n{sum(w!='ACCEPTED' for w,_ in got.values())} of {len(got)} wrong answers stopped or flagged")

if __name__=='__main__':main()
