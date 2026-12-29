"""Requests to archives, clerks, libraries and parishes: what was asked, where it stands and which question it would help. kin sends nothing."""
from datetime import date
from settings import possessive

STEPS=dict(drafted='Written and not sent. Each needs {who} yes first',
           sent='Sent, and nothing has come back',
           waiting='They wrote back without an answer yet, such as a receipt or a delay',
           answered='Answered',
           withdrawn='Withdrawn')
AFTER=dict(drafted=('sent','withdrawn'),sent=('waiting','answered','withdrawn'),waiting=('waiting','answered','sent','withdrawn'),answered=('sent',),withdrawn=())
PENDING=('drafted','sent','waiting')

def now(x):return x['events'][-1]

def step_fault(x,event,today):
    """Why this step cannot follow the last one, or nothing."""
    last=now(x)
    if event['step'] not in AFTER[last['step']]:
        return f"{x['id']} is {last['step']}, so it cannot become {event['step']}. "+(f"It can be {' or '.join(AFTER[last['step']])}" if AFTER[last['step']] else 'Add a new request instead')
    if event['date']>today:return f"{event['date']} has not come yet"
    if event['date']<last['date']:return f"{x['id']} was {last['step']} on {last['date']}, so this cannot be earlier"

def about(q,data):
    """The live requests that would help a question, oldest first."""
    return [x for _,x in sorted(data.get('requests',{}).items()) if q in x['questions'] and now(x)['step']!='withdrawn']

def short(x):
    e=now(x)
    return f"{x['id']} {e['step']} {e['date']}, to {x['to']}"

def line(x,today):
    """How long it has stood there, and when to look again."""
    e=now(x)
    days=(date.fromisoformat(today)-date.fromisoformat(e['date'])).days
    out=f"{e['step']} {e['date']}"+(f", {days} day{'s' if days!=1 else ''} ago" if days else ', today')
    if e['step'] in ('sent','waiting') and 'again' in e:out+=f". Look again on {e['again']}"+(', which has come' if e['again']<=today else '')
    return out

def full(x,data,today):
    out=[f"{x['id']}  {x['title']}",f"  to: {x['to']}",f"  asks: {x['asks']}"]
    out+=[f"  helps {q} {data['questions'][q]['title']} [{data['questions'][q]['status']}]" for q in x['questions']]
    out+=[f"  {k}: {x[k]}" for k in ('cost','text') if k in x]
    for e in x['events']:
        out.append(f"\n  {e['date']} {e['step']}, entered by {e['by']}: {e['note']}"+(f" [{', '.join(e['records'])}]" if 'records' in e else '')+(f"\n      {e['link']}" if 'link' in e else ''))
        if 'again' in e:out.append(f"      look again on {e['again']}")
    return '\n'.join(out)

def report(data,today,q=None,everything=False):
    rows=[x for _,x in sorted(data.get('requests',{}).items()) if not q or q in x['questions']]
    if not rows:return 'No requests'+(f' for {q}' if q else '')+' yet. Add one with kin request'
    n={s:[x for x in rows if now(x)['step']==s] for s in STEPS}
    out=[', '.join(f'{len(v)} {s}' for s,v in n.items() if v)]
    for s,title in STEPS.items():
        if not n[s] or not (everything or s in PENDING):continue
        out+=['',f'{title.format(who=possessive())}: {len(n[s])}']
        due=lambda x:(now(x).get('again','9999')>today,now(x)['date'],x['id'])
        for x in sorted(n[s],key=due):
            out+=[f"  {x['id']}  {x['title']}",f"      to {x['to']}"+(f". Cost: {x['cost']}" if 'cost' in x else ''),
                  f"      {line(x,today)}. {now(x)['note']}"]
            out+=[f"      helps {i} {data['questions'][i]['title']}" for i in x['questions']]
            if s=='drafted' and 'text' in x:out.append(f"      text: {x['text']}")
    if not everything and (n['answered'] or n['withdrawn']):out+=['','See the finished ones with kin requests --all']
    return '\n'.join(out)
