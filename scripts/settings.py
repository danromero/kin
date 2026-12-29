"""What differs from one family to the next. It is read from kin.json in the family folder, never from this code."""
import json, re
from pathlib import Path

NAME='kin.json'
READERS=dict(claude='anthropic',codex='openai',chatgpt='openai',gemini='google',me='me')
# Other files hold on to these three, so load changes them in place.
ROOTS=['A:1','B:1']
COMPANIES=dict(READERS)
REST={}
DEFAULTS=dict(owner='you',child='',downloads='',reports=True,export='out/cleared.json',countries={},settlers={},lines={})

def possessive():return 'your' if REST['owner']=='you' else REST['owner']+'’s'

def reset():
    ROOTS[:]=['A:1','B:1']
    COMPANIES.clear()
    COMPANIES.update(READERS)
    REST.clear()
    REST.update(DEFAULTS)

def load(home):
    """Settings for this folder. Returns what is wrong with them, or nothing."""
    reset()
    path=Path(home)/NAME
    if not path.is_file():return None
    try:given=json.loads(path.read_text())
    except ValueError as e:return f'{path} cannot be read: {e}'
    if not isinstance(given,dict):return f'{path} needs an object'
    unknown=set(given)-set(DEFAULTS)-{'sides','readers'}
    if unknown:return f"{path} has an unknown setting, {', '.join(sorted(unknown))}"
    sides=given.get('sides',ROOTS)
    if not isinstance(sides,list) or not sides or not all(isinstance(x,str) and re.fullmatch(r'[A-Z]:[A-Za-z0-9]+',x) for x in sides):
        return f'{path}: sides lists the person each side starts from, such as ["A:1","B:1"]'
    if len({x[0] for x in sides})<len(sides) or len(sides)>2:return f'{path}: sides takes one or two people, each with a letter of their own'
    readers=given.get('readers',{})
    if not isinstance(readers,dict) or not all(re.fullmatch('[a-z]+',a) and isinstance(b,str) and b for a,b in readers.items()):
        return f'{path}: readers pairs a name in small letters with its company, such as {{"ann":"ann"}}'
    for k,v in DEFAULTS.items():
        if k in given and type(given[k]) is not type(v):return f"{path}: {k} should be {'true or false' if v is True else 'text' if isinstance(v,str) else 'an object'}"
    for k,example,ok in (('countries','{"Sampleshire":"Sampleland"}',lambda v:isinstance(v,str) and v),
                         ('settlers','{"Newland":["Oldland",1700]}',lambda v:isinstance(v,list) and len(v)==2 and isinstance(v[0],str) and type(v[1]) is int),
                         ('lines','{"The Sample line":"A:41"}',lambda v:isinstance(v,str) and re.fullmatch(r'[A-Z]:[A-Za-z0-9]+',v))):
        if not all(map(ok,given.get(k,{}).values())):return f'{path}: {k} should look like {example}'
    ROOTS[:]=sides
    COMPANIES.update(readers)
    REST.update({k:given[k] for k in DEFAULTS if k in given})
    return None

def sides():return [x[0] for x in ROOTS]

reset()
