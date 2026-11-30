"""Explicit, offline intake-only backfill. Never changes other map files.

python -m g2500_aldl.intake_import --file-list inputs.txt --output staging
The output must not already contain intake maps; copy validated results after
the live app closes. Captures and generated reports remain local.
"""
import argparse
import hashlib
import json
from pathlib import Path
from .maps import ObservedMaps,INTAKE_AXES
from .decoder import DecoderConfig
from .logs import read_winaldl_log


def backfill(paths,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    if list(output.glob('*-intake_*.json')):raise ValueError('Staging already has intake maps; use a fresh output directory')
    seen=set();files=[];store=ObservedMaps(output,'a179')
    try:
        for path in sorted(map(Path,paths),key=lambda p:(p.name,str(p))):
            entry=dict(path=str(path),frames=0,accepted=0,had_reference=False)
            try:
                digest=hashlib.sha256(path.read_bytes()).hexdigest();entry['sha256']=digest
                if digest in seen:entry['duplicate']=True;files.append(entry);continue
                seen.add(digest);store.reset_transients();store.begin_intake_session(path.name)
                for record in read_winaldl_log(path,DecoderConfig(data_standard='a179')):
                    entry['frames']+=1
                    if store.observe_intake(record.snapshot,record.time_seconds):entry['accepted']+=1
                    entry['had_reference']|=store.intake_status()['reference'] is not None
                entry['last_status']=store.intake_status()['reason']
            except (ValueError,OSError,UnicodeError) as exc:entry['error']=str(exc)
            files.append(entry)
    finally:
        store.request_close()
        if not store.done.wait(15):raise OSError('Map writer did not finish')
    if store.error:raise OSError(store.error)
    maps=[]
    for path in sorted(output.glob('*-intake_*.json')):
        data=json.loads(path.read_text());ObservedMaps.validate(data)
        maps.append(dict(file=path.name,cells=len(data['cells']),recent_samples=sum(c['count'] for c in data['cells'].values())))
    result=dict(files=files,total_frames=sum(e['frames'] for e in files),accepted=sum(e['accepted'] for e in files),
                recordings_with_reference=sum(e['had_reference'] for e in files),maps=maps)
    (output/'intake-backfill-report.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--file-list',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();report=backfill(args.file_list.read_text(encoding='utf-8-sig').splitlines(),args.output)
    print(json.dumps({k:v for k,v in report.items() if k!='files'},indent=2))
