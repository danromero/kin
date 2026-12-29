"""What must never be in an export."""
import re

def safe(text,protected):
    """False if the text names someone protected, or holds an email address, an identity number, a key or a path on this computer."""
    if any(s.casefold() in text.casefold() for s in protected):return False
    return not re.search(r'(?i)(?:[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b\d{3}-\d{2}-\d{4}\b|(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{16,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|/Users/|/home/\w|file://)',text)

def private_names(data):
    """Everyone who is or may be living. A name passes when someone cleared as historical has the same one."""
    shared={p['name'].casefold() for p in data['people'].values() if p.get('cleared') and not (p.get('recent') or p.get('living'))}
    return [p['name'] for p in data['people'].values() if len(p['name'])>=6 and (p.get('living') or p.get('recent')) and p['name'].casefold() not in shared]
