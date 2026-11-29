"""Live transport/engine status, independent of recorded dashboard values."""

def missing_ftdi_status():
    # D2XX does not need a COM port; inventory is informational, never a fallback.
    from .connections import available_ports
    try:
        ports=available_ports()
        detail='NO COM PORTS' if not ports else 'COM ports: '+', '.join(p.device for p in ports)
    except Exception:
        detail='COM inventory unavailable'
    return 'FT232R USB MISSING | '+detail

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
