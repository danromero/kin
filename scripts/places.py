"""The country a place is in, read from how the place ends. What differs from family to family is in kin.json."""
import re
import settings

STATES=set('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC'.split())
CA_CODES=set('AB BC MB NB NL NS NT NU ON PE QC SK YT'.split())

def country(text):
    """The last part of a place, unless kin.json or a postal code says better. A move, written with an arrow, counts from where it began."""
    text=re.split(r'→|/',re.sub(r'\([^)]*\)','',text or ''))[0]
    parts=[x.strip() for x in text.split(',') if x.strip()]
    if not parts:return None
    known={k.casefold():v for k,v in settings.REST['countries'].items()}
    for x in reversed(parts):
        if x.casefold() in known:return known[x.casefold()]
    if parts[-1] in STATES:return 'United States'
    if parts[-1] in CA_CODES:return 'Canada'
    return parts[-1]

def year(v):
    m=re.search(r'\d{4}|\d{3}(?=X)',str(v or ''))
    return int(m[0].ljust(4,'0')) if m else None

def born_in(people,order,below):
    """Everyone's country of birth, and who was guessed. order runs from the start of the tree up, and below gives each one's child.

    Without a birthplace, the guess is where they married, lived or died, and then where their child was born. settlers in kin.json
    moves that guess back across the sea for the people who came first: {"Newland":["Oldland",1700]}."""
    out,guessed={},set()
    for k in order:
        p=people[k]
        c=country(p.get('birth_place')) or country(p.get('baptism_place'))
        if not c:
            guessed.add(k)
            child=below.get(k)
            c=country(p.get('marriage_place')) or next((country(x['what']) for x in p.get('residence',[])),None) or country(p.get('death_place')) or out.get(child)
            came=settings.REST['settlers'].get(c)
            if came:
                kid=people.get(child,{})
                when=year(p.get('birth_date') or p.get('birth_date_approx'))
                wed=year(p.get('marriage_date') or p.get('marriage_date_approx'))
                kids=year(kid.get('birth_date') or kid.get('birth_date_approx') or kid.get('baptism_date'))
                kidwed=year(kid.get('marriage_date') or kid.get('marriage_date_approx'))
                if (when or (wed and wed-25) or (kids and kids-30) or (kidwed and kidwed-50) or 9999)<came[1]:c=came[0]
            if child in guessed and out.get(child) and out[child] in [v[0] for v in settings.REST['settlers'].values()]:c=out[child]
        out[k]=c
    return out,guessed
