"""Factual application catalog from WinALDL's supported-ECM page.

Year/engine are filters, not proof of the installed ECM or calibration.
"""
import json
import re
from pathlib import Path
from dataclasses import dataclass
from .legacy import PROFILES

REFERENCE=json.loads(Path(__file__).with_name('applicability.json').read_text())

@dataclass(frozen=True)
class Application:
    year: str
    engine: str
    description: str
    standard: str
    ecu: str

def applications():
    result=[Application(r['year'],r['engine'],r['description'],f"legacy_{r['index']}",PROFILES[r['index']]['name'])
            for r in REFERENCE['applications']]
    # Existing, separately researched published definitions remain available.
    result += [Application('1992','5.7L','GMC G2500 Vandura TBI / 700R4 - A179','a179','16146299 / 16144288'),
               Application('1991','5.7L','GMC C1500 2WD TBI / 700R4 - A058','a058','1227747 (provisional)')]
    result += [Application(year,'N/A',
                'Holden Commodore VN / VP - confirm installed ECM' if p['index']==4 else 'Manual ECM selection - '+p['name'],
                f"legacy_{p['index']}",p['name']) for year in ('Manual','Not listed') for p in PROFILES]
    return tuple(result)

APPLICATIONS=applications()


def find_application(selection):
    """Accept older manual selections that stored engine as 'Not listed'."""
    engine=selection.get('engine')
    if selection.get('year') in ('Manual','Not listed') and engine=='Not listed':engine='N/A'
    return next((a for a in APPLICATIONS if a.year==selection.get('year') and a.engine==engine
                 and a.description==selection.get('application') and a.standard==selection.get('data_standard')),None)

def application_notes(application):
    if application.standard.startswith('legacy_'):
        index=application.standard.removeprefix('legacy_')
    else:index='13' if application.standard=='a179' else '0'
    notes=REFERENCE['notes'].get(index,'')
    stream=re.search(r'\bA\d+\b',application.description)
    if stream:
        lines=notes.splitlines()
        start=next((i for i,line in enumerate(lines) if line.startswith(stream[0])),None)
        if start is not None:
            end=next((i for i in range(start+1,len(lines)) if re.match(r'A\d+',lines[i]) and not re.match(r'A\d+',lines[i-1])),len(lines))
            selected='\n'.join(lines[start:end])
            return selected+'\n\nOther applications in this WinALDL ECU family:\n\n'+notes
    return notes
