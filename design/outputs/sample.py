"""The invented family behind the mockup. Nobody here ever lived. Prints the page's data; build.py puts it in the page."""
import json, random
R=random.Random(11)
PLACE=dict(**{'Isle of Man':'Bally Sample'},Portugal='Porto Exemplo',Italy='Esempio sul Mare',Brazil='Vila Amostra',Iceland='Eksempelvik',Wales='Llan Sampl',Australia='Sample Creek')

P={}
def add(k,name,c,years,place=None,f=None,m=None):P[k]=dict(name=name,c=c,years=years,place=PLACE[c] if place is None else place,**({'f':f} if f else {}),**({'m':m} if m else {}))
add('T','The next generation','Australia','','',('A1',2),('B1',2))
P['T']['place']=''
add('A1','Tansy Quillfeather','Australia','','Sample Creek',('A2',2),('A20',2))
add('A2','Barnaby Quillfeather','Isle of Man','1880–1951',None,None,('A3',1))
add('A3','Orla Quillfeather','Isle of Man','bap. 1851',None,('A4',2),('A5',2))
add('A4','Fergus Quillfeather','Isle of Man','m. 1849',None,('A6',1),None)
add('A5','Nuala Ottergale','Isle of Man','m. 1849')
add('A6','Cormac Quillfeather','Isle of Man','alive in 1849')
add('A20','Ragna Skogfinch','Iceland','1886–1960',None,('A21',2),('A22',2))
add('A21','Hallmar Skogfinch','Iceland','1851–1919',None,('A23',2),('A24',1))
add('A22','Runa Fjellwhistle','Iceland','1857–1930',None,('A25',2),('A26',2))
add('B1','Linus Foglioverde','Brazil','','Vila Amostra',('B2',2),('B3',2))
add('B2','Caio Foglioverde','Brazil','1893–1970',None,('B4',2),('B5',2))
add('B3','Carys Bramblecote','Wales','1899–1984',None,('B6',2),('B7',2))
add('B4','Elio Foglioverde','Italy','1866–1931',None,('B8',2),('B9',2))
add('B5','Filipa Rioverso','Portugal','1870–1949',None,('B10',2),('B11',1))
add('B6','Emrys Bramblecote','Wales','1868–1940',None,('B12',2),('B13',2))
add('B7','Tegwen Wexlethorn','Wales','1872–1951',None,('B14',2),('B15',1))
left=[('A23','Iceland','Torvald Skogfinch'),('A24','Iceland','Siv Isbramble'),('A25','Iceland','Odd Fjellwhistle'),('A26','Iceland','Tilda Skogfinch'),('B8','Italy','Renzo Foglioverde'),('B9','Italy','Nerina Montelisco'),
      ('B10','Portugal','Vasco Rioverso'),('B11','Portugal','Leonor Sombravento'),('B12','Wales','Idris Bramblecote'),('B13','Isle of Man','Sorcha Marrowby'),('B14','Wales','Gwilym Wexlethorn'),('B15','Wales','Mair Bramblecote')]
for k,c,n in left:add(k,n,c,f'c. {R.randint(1822,1843)}')
nodes={}
def level(e):return e[1]
for k,p in P.items():nodes[k]=dict(c=p['c'],p=[p[r][0] for r in 'fm' if r in p])
for k,p in P.items():
    for r in 'fm':
        if r in p:nodes[p[r][0]]['l']=p[r][1]
# Further back the picture needs only a country and a level. No names are drawn.
stop=dict(**{'Isle of Man':5},Iceland=9,Italy=8,Portugal=10,Wales=7); n=0
def back(k,d):
    global n
    c,l=nodes[k]['c'],nodes[k].get('l',2)
    if d>=stop.get(c,5) or R.random()<.07*(d-3):return
    for _ in range(2 if R.random()<.86 else 1):
        n+=1;q=f'X{n}'
        nodes[q]=dict(c=c if R.random()<.93 else R.choice(['Isle of Man','Wales','Portugal','Iceland']),p=[],l=min(l,2 if d<5 and R.random()<.7 else 1 if R.random()<.78 else 0))
        nodes[k]['p'].append(q);back(q,d+1)
def far(k,d=0):
    if k.startswith('X'):return
    for q in list(nodes[k]['p']):far(q,d+1)
    if not nodes[k]['p'] and k not in('A5','A6'):back(k,d)
far('T')
line=dict(title='The Quillfeather line',lede='Five generations from Bally Sample. The records hold back to a wedding in 1849, and the father’s side of Barnaby is blank.',
  stops=[dict(who='A6',l=1,next=1,when='Alive in 1849',t='Cormac is as far back as the line goes. He is one word in the marriage register, the groom’s father. Nobody has found where he lived, whom he married or when he died.'),
         dict(who='A4',l=2,next=2,when='Married 11 February 1849',t='Fergus married Nuala Ottergale at Bally Sample. Hob Marrowby stood witness, and two years later he was sponsor to their daughter.'),
         dict(who='A3',l=2,next=1,when='Baptized 9 March 1851',t='Orla’s baptism names both her parents. She is the only child of theirs found so far, though an index hints at a brother in 1853.'),
         dict(who='A2',l=2,next=2,when='1880 to 1951',t='Barnaby had his mother’s surname. The family says his mother was Orla, and no record of his birth has turned up to confirm it.'),
         dict(who='A1',l=2,next=2,when='Living',t='Tansy is where the line reaches the family’s own memory.')],
  asks=[dict(at='A6',q='Who was Cormac’s wife?',why='Her name would give the line another generation. The 1826 baptisms were read in full and have no Quillfeather.',next='read the baptisms for 1820 to 1825'),
        dict(at='A3',q='Did Orla have a brother?',why='An 1853 index lists a son of Fergus and Nuala without a name.',next='read the baptisms from 1849 to 1870'),
        dict(at='A2',q='Who was Barnaby’s father?',why='Nobody has searched for this yet. It leaves half of his side empty.',next='order his 1880 birth certificate')],
  waiting=['The civil marriage of Fergus and Nuala, from the Sample County Clerk. Drafted 4 January 2026, $10, not sent.'])
stories=[
 dict(id='double',l=1,title='Two brothers married two sisters',why='Two siblings on each side of two marriages',
  lede='Elio and Ettore Foglioverde left Italy together. In Brazil they married Filipa and Marta Rioverso.',
  fig=dict(type='pairs',alt='Two Foglioverde brothers joined by marriage to two Rioverso sisters',top=dict(n='Renzo and Nerina Foglioverde',c='Italy'),bottom=dict(n='Vasco and Leonor Rioverso',c='Portugal'),
           left=dict(a='Elio Foglioverde',b='Filipa Rioverso',la=2,lb=2),right=dict(a='Ettore Foglioverde',b='Marta Rioverso',la=2,lb=1)),
  body=[dict(l=2,r=[1],t='The brothers are on one page of the passenger list, Elio at 22 and Ettore at 19, both from Esempio sul Mare. The clerk wrote “together” beside their names.'),
        dict(l=2,r=[2,3],t='Elio married Filipa at Vila Amostra in 1891. Fourteen months later Ettore married Marta in the same church, with Elio as his witness.'),
        dict(l=2,r=[4],t='The two couples lived next door to each other and had nine children between them. Ordinary first cousins share two grandparents. These nine shared all four.')],
  open='That Filipa and Marta were sisters. They have the same father on their marriage entries, but Marta’s names her mother as Graça and not Leonor. Marta’s baptism would settle it. If they were half sisters, the cousins shared three grandparents.',
  sources=['Passenger list, Porto Exemplo, 1888, page 4','Marriages, Vila Amostra, 1891, entry 17','Marriages, Vila Amostra, 1892, entry 31','Census, Vila Amostra, 1910, houses 8 and 9']),
 dict(id='scattered',l=0,title='Three sisters leave Eksempelvik',why='Siblings recorded in three countries',
  lede='Three Isbramble sisters left the same farm in four years. One went to Wales, one to Brazil, and one is not seen again.',
  fig=dict(type='scatter',alt='Three sisters leaving one town for Wales, Brazil and Australia',**{'from':dict(n='Eksempelvik',c='Iceland')},
           who=[dict(n='Siv',to='Wales, 1879',c='Wales',l=2),dict(n='Runa',to='Brazil, 1881',c='Brazil',l=1),dict(n='Tilda',to='Bound for Australia, 1883',c='Australia',l=0)]),
  body=[dict(l=2,r=[1],t='The 1875 census has all three at home, aged 19, 17 and 14, with a widowed mother and one cow.'),
        dict(l=2,r=[2,3],t='Siv left first. The parish wrote her out for Wales in 1879, and she is in service at Llan Sampl two years later.'),
        dict(l=1,r=[2,4],t='Runa was written out for Brazil in 1881. A Runa of the right age married at Vila Amostra in 1886. The entry gives Iceland and no town, so she may be someone else.'),
        dict(l=0,r=[2],t='Tilda signed out for Australia in the spring of 1883. After that there is no arrival, no marriage and no letter.')],
  open='That the bride in Brazil is Runa, and that Tilda ever sailed. The departure book says where people meant to go. The arrivals at Sample Creek for 1883 have not been read.',
  sources=['Census, Eksempelvik, 1875, farm 12','Parish departures, Eksempelvik, 1879 to 1883','Census, Llan Sampl, 1881, page 9','Marriages, Vila Amostra, 1886, entry 5']),
 dict(id='witness',l=2,title='The man at every Quillfeather event',why='Hob Marrowby is a witness in 1849 and a sponsor in 1851'),
 dict(id='repeat',l=1,title='One couple, two branches',why='The same great-great-grandparents on both of Hallmar’s sides'),
 dict(id='name',l=1,title='A son with his mother’s surname',why='Barnaby has no father on any record')]
# The repeated couple the fourth story mentions.
nodes['A24']['p']=nodes['A23']['p'][:1]+nodes['A24']['p'][1:]
seen=set()
def reach(k):
    if k in seen:return
    seen.add(k)
    for q in nodes[k]['p']:reach(q)
reach('T')
print(json.dumps(dict(title='One family tree',tree='T',picture=dict(root='T',nodes={k:v for k,v in nodes.items() if k in seen}),people=P,line=line,
  found='kin found five patterns worth a look. Two are written.',stories=stories),ensure_ascii=False))
