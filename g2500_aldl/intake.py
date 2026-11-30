"""Declared 5.7L reference model and conservative intake-map admission.

Model equations/assumptions: docs/Intake-Maps.md. No factory fault threshold.
The tracker needs its own stable engine-off reference after every session reset.
"""
import math
from collections import deque
from statistics import median

MODEL_VERSION='g2500-intake-v1'
MODEL=dict(displacement_l=5.7,volumetric_efficiency=.8,bores=2,bore_mm=43,
           discharge_coefficient=.6,closed_angle_deg=8,full_tps_v=4.6,
           bypass_mm2=40,upstream_K=300,manifold_K=300)
METRICS=('Intake_Depression','Intake_Residual')


def throttle_fraction(voltage,closed):
    return max(0,min(1,(voltage-closed)/(MODEL['full_tps_v']-closed)))


def reference_kpa(rpm,voltage,atmosphere,closed):
    if not all(math.isfinite(v) for v in (rpm,voltage,atmosphere,closed)) or rpm<=0 or not 80<=atmosphere<=110 or not .2<=closed<=1.2:
        raise ValueError('Invalid intake-model inputs')
    fraction=throttle_fraction(voltage,closed)
    angle=math.radians(8+82*fraction)
    effective=.6*(2*math.pi*.043**2/4)*(1-math.cos(angle)/math.cos(math.radians(8)))+40e-6
    pa=atmosphere*1000;low=0.;high=pa;gamma=1.4;gas=287.05
    critical=(2/(gamma+1))**(gamma/(gamma-1))
    choked=math.sqrt(gamma)*(2/(gamma+1))**((gamma+1)/(2*(gamma-1)))
    for _ in range(35):
        pressure=(low+high)/2;x=max(1e-8,pressure/pa)
        factor=choked if x<=critical else math.sqrt(max(0,2*gamma/(gamma-1)*(x**(2/gamma)-x**((gamma+1)/gamma))))
        incoming=effective*pa/math.sqrt(gas*300)*factor
        outgoing=.8*.0057*rpm/120*pressure/(gas*300)
        if incoming>outgoing:low=pressure
        else:high=pressure
    return (low+high)/2000


class IntakeTracker:
    def __init__(self,source='live'):
        self.source=source;self.previous=None;self.context=None;self.zero=deque(maxlen=3)
        self.reference=None;self.quiet_since=None;self.high_since=None
        self.reason='Waiting for 3 stable, noncranking engine-off frames';self.accepted=0

    def feed(self,s,t):
        context=(s.data_standard,int(s.prom_id or 0))
        if context!=self.context:
            source=self.source;self.__init__(source);self.context=context
        if context!=('a179',5861):
            self.reason='Intake model available only for G2500 A179 / PROM 5861';return None
        values=tuple(getattr(s,name,None) for name in ('rpm','map_kpa','tps_voltage','battery_voltage','coolant_f'))
        if not all(isinstance(v,(int,float)) and math.isfinite(v) for v in values):
            self.reason='Invalid intake sample';self.previous=None;self.zero.clear();return None
        dt=t-self.previous[0] if self.previous is not None else None
        cadence=dt is not None and 0<dt<=3
        if not cadence:self.zero.clear();self.quiet_since=t;self.high_since=None
        previous=self.previous;self.previous=(t,s.rpm,s.tps_voltage)
        valid_power=10.5<=s.battery_voltage<=16
        if s.rpm==0:
            self.quiet_since=t;self.high_since=None
            if valid_power and 80<=s.map_kpa<=110 and .2<=s.tps_voltage<=1.2:
                self.zero.append((t,s.map_kpa,s.tps_voltage))
                if len(self.zero)==3 and self.zero[-1][0]-self.zero[0][0]>=2.4 and max(v[1] for v in self.zero)-min(v[1] for v in self.zero)<=.74 and max(v[2] for v in self.zero)-min(v[2] for v in self.zero)<=.03:
                    self.reference=dict(kpa=median(v[1] for v in self.zero),closed_tps_v=median(v[2] for v in self.zero),time=t)
                    self.reason='Engine-off pressure reference captured'
                else:self.reason='Waiting for stable engine-off reference'
            else:self.zero.clear();self.reason='Cranking / invalid engine-off sample excluded'
            return None
        self.zero.clear()
        if self.reference is None:
            self.reason='No engine-off reference in this session; intake cells stay blank';return None
        age=t-self.reference['time']
        if not 0<=age<=1800:
            self.reason='Engine-off reference older than 30 min; renew reference';return None
        quiet=bool(cadence and valid_power and 1000<s.rpm<5000 and s.coolant_f>=150 and
            abs(s.rpm-previous[1])/dt<=400 and abs(s.tps_voltage-previous[2])/dt<=.15)
        if not quiet:self.quiet_since=t
        fraction=throttle_fraction(s.tps_voltage,self.reference['closed_tps_v'])
        if fraction>=.85:
            if self.high_since is None:self.high_since=t
        else:self.high_since=None
        if not quiet or self.quiet_since is None or t-self.quiet_since<2.6 or fraction<.2:
            self.reason='Settling: need >=2.6 s quiet input, RPM>1000, TPS>=20%, coolant>=150°F';return None
        if fraction>=.85 and t-self.high_since<2.6:
            self.reason='Settling: need >=2.6 s near-full throttle';return None
        predicted=reference_kpa(s.rpm,s.tps_voltage,self.reference['kpa'],self.reference['closed_tps_v'])
        self.accepted+=1;self.reason='Qualified intake samples flowing (partial-throttle vacuum is intentional)'
        return dict(rpm=s.rpm,tps=min(fraction*100,math.nextafter(100,0)),
            Intake_Depression=s.map_kpa-self.reference['kpa'],Intake_Residual=s.map_kpa-predicted,
            reference=dict(model_version=MODEL_VERSION,source=self.source,baro_kpa=self.reference['kpa'],
                closed_tps_v=self.reference['closed_tps_v'],reference_age_s=age,predicted_kpa=predicted,
                near_full_throttle=fraction>=.85))
