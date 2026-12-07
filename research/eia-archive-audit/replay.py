import csv, io, zipfile, hashlib, collections, json
from decimal import Decimal
from datetime import datetime, timezone
from pathlib import Path

EXPECTED = {'oct': '28c7300f00ef404cf5257214778e05d5', 'nov': '7b2decf95bb1cc90038f8e27209c6ba3'}
def load(tag):
    with Path(tag+'.zip').open('rb') as f:
        assert hashlib.file_digest(f,'md5').hexdigest() == EXPECTED[tag]
    with zipfile.ZipFile(tag+'.zip') as z:
        assert z.testzip() is None
        metadata = {x.filename: {'crc': f'{x.CRC:08x}', 'bytes': x.file_size} for x in z.infolist()}
        names = [x for x in metadata if 'balance' in x.lower() and x.lower().endswith('.csv')]
        assert len(names) == 1, metadata
        with z.open(names[0]) as raw:
            rows = csv.DictReader(io.TextIOWrapper(raw,encoding='utf-8-sig',newline=''))
            headers=rows.fieldnames
            timecol=next(x for x in headers if 'utc time' in x.lower())
            bacol=next(x for x in headers if x.lower() in ('balancing authority','balancing authority code','ba code'))
            demandcol=next(x for x in headers if x.lower() in ('demand','demand (mw)','demand (mwh)'))
            out={}
            for row in rows:
                key=(row[bacol],datetime.strptime(row[timecol].strip(),'%m/%d/%Y %I:%M:%S %p').replace(tzinfo=timezone.utc))
                assert key not in out, key
                val=row[demandcol].strip()
                out[key]=Decimal(val) if val not in ('','NA','N/A') else None
    return metadata,out,headers

def compare(a,b,ba=None):
    keys={k for k in a.keys()|b.keys() if ba is None or k[0]==ba}
    counts=collections.Counter()
    deltas=[]
    for k in keys:
        if k not in a: counts['added']+=1
        elif k not in b: counts['removed']+=1
        elif a[k] is None and b[k] is None: counts['both_missing']+=1
        elif a[k] is None: counts['filled']+=1
        elif b[k] is None: counts['became_missing']+=1
        elif a[k]==b[k]: counts['unchanged_numeric']+=1
        else: counts['changed_numeric']+=1; deltas.append(abs(b[k]-a[k]))
    assert sum(counts.values())==len(keys)
    return {'keys':len(keys),'counts':dict(sorted(counts.items())),'max_abs_revision':str(max(deltas)) if deltas else None}

if __name__=='__main__':
    am,a,ah=load('oct')
    bm,b,bh=load('nov')
    print(json.dumps({'archive_members':{'oct':am,'nov':bm},'headers':{'oct':ah,'nov':bh},'MISO':compare(a,b,'MISO'),'all':compare(a,b)},indent=2))
