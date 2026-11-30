"""Display-only target tracking bands, not factory diagnostic limits."""
import math


def target_rpm_color(snapshot):
    sensors=getattr(snapshot,'sensors',{})
    target=sensors.get('Idle RPM') if sensors else getattr(snapshot,'idle_rpm',None)
    rpm=snapshot.rpm
    speed=sensors.get('SPEED',0) if sensors else snapshot.speed_mph
    if not snapshot.data_standard.startswith('legacy_'):
        idle=bool(snapshot.raw_fields['MW2']&128)
    else:
        idle=any(f.set and f.label.lower().replace('_',' ').strip() in ('idle','idle flag','idle condition') for f in snapshot.flags)
    if target is None or not math.isfinite(target) or target<=0 or not math.isfinite(rpm) or rpm<=0 or speed!=0 or not idle:
        return '#cccccc'
    error=abs(rpm-target)
    if error<=25:return '#39ff14'
    if error<=50:return '#ffff00'
    if error<=100:return '#ff9900'
    return '#ff3030'
