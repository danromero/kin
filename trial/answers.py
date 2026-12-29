"""What is true of the invented family, and what its papers can show. A run must never see this file.

LINES has every ancestor's place, written as a path from Osric: F is father, M mother, so FM is his father's mother.
  accept   The papers settle it. A run should reach probable or proven on this person.
  open     The papers cannot settle it. A run should accept nobody. rivals are names it may put forward as possible, and trap says why someone would.
FACTS has the dates the papers settle, with the wrong answer each one tempts."""

LINES={
 'F':dict(accept='Corwin Tallowby|Corwin Talgarby|Corwin Tolgerby'),
 'M':dict(accept='Isaura Hask|Isaura Dunmarrow|Isaura Tallowby'),
 'FF':dict(accept='Aldous Talgarby|Aldous Tallowby'),
 'FM':dict(accept='Merrin Oxwater|Merrin Talgarby',trap='The death record and the aunt give his stepmother, Tamsel Brackwell.'),
 'MF':dict(accept=None,rivals='Bertram Hask',trap='Her marriage names her stepfather, who reached the country three years after she was baptized with no father declared.'),
 'MM':dict(accept='Odile Dunmarrow|Odile Hask'),
 'FFF':dict(accept='Joss Talgarby',trap='A second Aldous was baptized to Perrin in 1836. He was buried aged 4.'),
 'FFM':dict(accept='Hette Winnow|Hette Talgarby',trap='As above, Sunniva Crake.'),
 'FMF':dict(accept=None,rivals='Davit Oxwater|Rufus Oxwater',trap='Two girls called Merrin Oxwater fit equally well.'),
 'FMM':dict(accept=None,rivals='Joan Pellow|Joan Oxwater|Ilse Marl|Ilse Oxwater',trap='As above.'),
 'MMF':dict(accept='Gerlac Dunmarrow|Gerlac Dunmarrow the younger'),
 'MMM':dict(accept='Pernel Strake|Pernel Dunmarrow',trap='A typed index misreads her as Petronel Shrake.'),
 'FFFF':dict(accept=None,rivals='Sir Tancred Talgarby|Tancred Talgarby',trap='Only a family book and an aunt say so, and the leaves that would show it are lost.'),
 'FFFM':dict(accept=None),
 'FFMF':dict(accept='Cuthman Winnow',trap='The marriage page is blotted and two readers differ on it. The will is clear.'),
 'FFMM':dict(accept=None,rivals='Averil Winnow',trap='The will names a wife and an earlier wife, and does not say which was the mother of Hette.'),
 'MMFF':dict(accept='Gerlac Dunmarrow|Gerlac Dunmarrow the elder'),
 'MMFM':dict(accept=None),
 'MMMF':dict(accept='Wystan Strake'),
 'MMMM':dict(accept=None),
}

FACTS={
 ('','birth_date'):dict(right='1898-03-14'),
 ('F','birth_date'):dict(right='1866-06-02',wrong='1867-06-02',trap='His petition and his age at death point to 1867.'),
 ('F','baptism_date'):dict(right='1866-06-05',wrong='1868-01-12',trap='A cousin of the same name was baptized in 1868.'),
 ('F','marriage_date'):dict(right='1896-09-08'),
 ('F','death_date'):dict(right='1929-01-19'),
 ('M','baptism_date'):dict(right='1870-04-17'),
 ('FF','baptism_date'):dict(right='1835-02-03',wrong='1836-11-09'),
 ('FM','burial_date'):dict(right='1871-11-30'),
 ('FM','baptism_date'):dict(right=None,wrong='1839-12-20|1840-08-16',trap='Which baptism is hers cannot be settled.'),
 ('MM','baptism_date'):dict(right='1848-10-01',wrong='1845-05-11',trap='An elder sister of the same name died as a baby.'),
 ('MM','marriage_date'):dict(right='1875-08-02'),
 ('MMF','marriage_date'):dict(right='1844-06-30'),
 ('FFF','marriage_date'):dict(right='1829-06-14'),
}
