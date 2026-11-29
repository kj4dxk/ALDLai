"""Observed averages by RPM and manifold pressure; these are not ECM tune tables."""
import bisect
import json
import math
import os
from pathlib import Path
import re
import tempfile
import threading
import time

RPM_BINS=tuple(range(0,5001,250))
MAP_BINS=tuple(range(0,111,10))
METRICS={'BLM':('block_learn','counts'),'INT':('integrator','counts'),
         'O2':('oxygen_voltage','V'),'Samples':(None,'samples')}


class ObservedMaps:
    def __init__(self,directory,standard):
        self.directory=Path(directory);self.standard=standard;self.context=None
        self.tables={};self.updated={};self.error='';self.load_errors=[]
        self.lock=threading.Lock();self.dirty=set();self.wake=threading.Event()
        self.stopping=threading.Event();self.done=threading.Event()
        try:
            self.directory.mkdir(parents=True,exist_ok=True)
            for path in sorted(self.directory.glob('map-*.json'),key=lambda p:p.stat().st_mtime):
                try:
                    data=json.loads(path.read_text(encoding='utf-8'))
                    self.validate(data)
                    key=(data['standard'],data['prom_id'],data['metric'])
                    self.tables[key]=data
                    if data['standard']==standard:self.context=key[:2]
                except (OSError,ValueError,KeyError,TypeError) as exc:
                    self.load_errors.append(f'{path.name}: {exc}')
                    # Keep damaged originals for recovery; never silently overwrite.
                    try:path.rename(path.with_suffix(f'.corrupt-{time.time_ns()}'))
                    except OSError:pass
        except OSError as exc:self.error=str(exc)
        self.thread=threading.Thread(target=self._writer,daemon=True,name='ALDLai-map-writer')
        self.thread.start()

    @staticmethod
    def validate(data):
        if data['version']!=1 or data['metric'] not in METRICS:raise ValueError('Unknown map format')
        if not re.fullmatch(r'[a-z0-9_]+',data['standard']) or type(data['prom_id']) is not int:raise ValueError('Invalid map identity')
        if data['rpm_bins']!=list(RPM_BINS) or data['map_bins']!=list(MAP_BINS):raise ValueError('Unsupported map axes')
        for cell,value in data['cells'].items():
            r,c=map(int,cell.split(','))
            if not (0<=r<len(RPM_BINS)-1 and 0<=c<len(MAP_BINS)-1):raise ValueError('Invalid cell')
            if type(value['count']) is not int or value['count']<1 or not math.isfinite(value['sum']):raise ValueError('Invalid value')

    def observe(self,snapshot,received):
        rpm=snapshot.rpm;pressure=snapshot.map_kpa
        if rpm is None or pressure is None or not math.isfinite(rpm) or not math.isfinite(pressure):return
        if not (0<rpm<RPM_BINS[-1] and 0<=pressure<MAP_BINS[-1]):return
        context=(snapshot.data_standard,int(snapshot.prom_id or 0))
        cell=f'{bisect.bisect_right(RPM_BINS,rpm)-1},{bisect.bisect_right(MAP_BINS,pressure)-1}'
        with self.lock:
            self.context=context;self.standard=snapshot.data_standard
            for metric,(attribute,unit) in METRICS.items():
                value=1 if attribute is None else getattr(snapshot,attribute,None)
                if value is None or not math.isfinite(value):continue
                key=(*context,metric)
                data=self.tables.setdefault(key,dict(version=1,standard=context[0],prom_id=context[1],metric=metric,
                    unit=unit,rpm_bins=list(RPM_BINS),map_bins=list(MAP_BINS),cells={}))
                entry=data['cells'].setdefault(cell,dict(sum=0,count=0))
                entry['sum']+=value;entry['count']+=1
                self.updated[(key,cell)]=received;self.dirty.add(key)
        self.wake.set()

    def view(self,metric):
        with self.lock:
            key=(*(self.context or (self.standard,0)),metric)
            data=self.tables.get(key,{})
            cells={cell:dict(value) for cell,value in data.get('cells',{}).items()}
            flashes={cell:t for (k,cell),t in self.updated.items() if k==key}
            return key,cells,flashes

    def _save(self):
        with self.lock:
            pending={key:json.dumps(self.tables[key],allow_nan=False,indent=2) for key in self.dirty}
            self.dirty.clear()
        errors=[]
        for key,content in pending.items():
            temporary=None
            try:
                self.directory.mkdir(parents=True,exist_ok=True)
                fd,temporary=tempfile.mkstemp(prefix='.aldlai-map-',dir=self.directory)
                with os.fdopen(fd,'w',encoding='utf-8') as stream:
                    stream.write(content);stream.flush();os.fsync(stream.fileno())
                os.replace(temporary,self.directory/f'map-{key[0]}-{key[1]}-{key[2].lower()}.json')
            except OSError as exc:
                errors.append('Map save failed: '+str(exc))
                with self.lock:self.dirty.add(key)
            finally:
                if temporary and Path(temporary).exists():
                    try:Path(temporary).unlink()
                    except OSError:pass
        if pending:self.error='; '.join(errors)

    def _writer(self):
        try:
            while not self.stopping.is_set():
                self.wake.wait(2);self.wake.clear()
                self._save()
                self.stopping.wait(1)
            self._save()
        finally:self.done.set()

    def request_close(self):
        self.stopping.set();self.wake.set()
