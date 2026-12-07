import csv,io,zipfile,collections,hashlib,json
from contextlib import ExitStack
keycols=('Balancing Authority','UTC Time at End of Hour')
with ExitStack() as s:
    members=[]
    for z in ('oct','nov'):
        arc=s.enter_context(zipfile.ZipFile(z+'.zip'))
        member=next(x for x in arc.namelist() if x.endswith('-balance.csv'))
        raw=s.enter_context(arc.open(member))
        members.append(csv.DictReader(io.TextIOWrapper(raw,encoding='utf-8-sig',newline='')))
    a,b=members
    assert a.fieldnames==b.fieldnames
    def canonical(r):
        day,tod,ampm=r[keycols[1]].split()
        return (r[keycols[0]],day, int(tod.split(':')[0]) % 12 + 12*(ampm=='PM'),tod.split(':',1)[1])
    def signatures(rdr):
        out={}
        for row in rdr:
            k=canonical(row)
            assert k not in out
            out[k]=(hashlib.sha256(repr(tuple(row.values())).encode()).digest()[:12],row['Demand (MW)'])
        return out
    left=signatures(a);right=signatures(b)
    assert left.keys()==right.keys()
    assert all(left[k][1]==right[k][1] for k in left)
    changed={k for k in left if left[k][0]!=right[k][0]}
    print(len(left),sum(1 for h,d in left.values() if d),len(changed))
def get_changed(z):
    with zipfile.ZipFile(z+'.zip') as a:
        member=next(x for x in a.namelist() if x.endswith('-balance.csv'))
        with a.open(member) as raw:
            return {k:r for r in csv.DictReader(io.TextIOWrapper(raw,encoding='utf-8-sig',newline='')) if (k:=canonical(r)) in changed}
left=get_changed('oct');right=get_changed('nov')
fields=collections.Counter(f for k in changed for f,v in left[k].items() if v!=right[k][f])
print(json.dumps({'changed_balance_rows':len(changed),'field_changes':dict(fields.most_common()),'authorities':dict(collections.Counter(k[0] for k in changed).most_common())},indent=2))
