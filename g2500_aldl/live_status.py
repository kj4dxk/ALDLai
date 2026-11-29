"""Live transport/engine status, independent of recorded dashboard values."""

def live_status(connection, connected, last_frame, now, rpm=None, recorded=False):
    if not connected:
        text=connection
    elif last_frame is None or recorded:
        text='NO ECU DATA — serial connected; waiting for valid frames'
    elif now-last_frame>4:
        text=f'NO DATA FLOW — last frame {now-last_frame:.1f}s ago; engine state unknown'
    elif rpm is None:
        text='ECU DATA LIVE — engine state unavailable'
    elif rpm>0:
        text=f'ENGINE RUNNING — ECU data live | {rpm} RPM'
    else:
        text='ENGINE STOPPED — ECU still reporting data'
    if recorded:
        text+=' | showing recorded values'
    return text
