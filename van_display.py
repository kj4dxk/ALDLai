"""ALDLai: display-only dashboard for the 1992 GMC G2500 Vandura 5.7L TBI / 700R4 and FT232R cable.
Run: python van_display.py (or pythonw van_display.py). Close window to stop.
"""
from collections import deque
from datetime import datetime, timedelta
import queue
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox

from g2500_aldl import D2XXConfig, D2XXReader, decode_frame, __version__
from g2500_aldl.ftdi import D2XXAPI, select_ftdi_device
from g2500_aldl.transport import KnownProfileDetector
from g2500_aldl.logging_io import WinALDLLogger, documents_directory
from g2500_aldl.history import newest_history
from g2500_aldl.mqtt import MQTTConfig, MQTTPublisher
from g2500_aldl.configuration import AppConfig

# Vehicle and cable selection come from Documents/ALDLai/config.toml.
BACKGROUND = '#050909'
GREEN = '#39ff14'
IRRELEVANT = '#cccccc'
O2_LEAN = '#0080ff'
O2_RICH = '#ff9900'
GRID = '#004080'  # 50% intensity of neon blue #0080ff.
SENSORS = (
    ('PROMID', 'Combined PROM / calibration ID', 'prom_id', 'int'),
    ('IAC', 'Idle Air Control', 'iac_steps', 'int'),
    ('CT', 'Coolant Temperature', 'coolant_f', '.1f'),
    ('MPH', 'Vehicle Speed', 'speed_mph', 'int'),
    ('MAP', 'Manifold Absolute Pressure', 'map_kpa', '.1f'),
    ('RPM', 'Engine Speed', 'rpm', 'int'),
    ('TPS', 'Throttle Position', 'tps_percent', '.1f'),
    ('INT', 'Integrator - short-term fuel trim', 'integrator', 'int'),
    ('O2', 'Oxygen Sensor - filtered voltage', 'oxygen_voltage', '.3f'),
    ('VOLT', 'Battery / System Voltage', 'battery_voltage', '.1f'),
    ('KNOCK_CNT', 'Knock Event Counter', 'knock_count', 'int'),
    ('BLM', 'Block Learn Multiplier - learned trim', 'block_learn', 'int'),
    ('O2_CNT', 'Oxygen Rich/Lean Cross Counter', 'oxygen_cross_count', 'int'),
    ('FP', 'Fuel Pump Switch Voltage', 'switch_voltage', '.1f'),
    ('IDLE_RPM', 'Idle Speed Target', 'idle_rpm', '.1f'),
    ('SCALED_TPS', 'ECM-scaled Throttle Position', 'scaled_tps_percent', '.1f'),
)

SENSOR_UNITS = ('','steps','\N{DEGREE SIGN}F','MPH','kPa','RPM','%','counts',
                'V','V','events','counts','counts','V','RPM','%')

# Values only; conditions and sources are in docs/Nominal-References.txt.
# Blank means no defensible single reference (calibration/counter/state dependent).
SENSOR_NOMINALS = ('', '5-30 steps', '196-222 °F', '0 MPH', '101.325 kPa',
                   '525 RPM', '0 %', '128 counts', '0.450 V', '13.8-14.2 V',
                   '', '128 counts', '', '', '525 RPM', '0 %')
FLAG_NOMINALS = ('0', '', '', '0', '0', '0', '', '1',
                 '0', '', '0', '', '', '', '1', '',
                 '', '', '', '0', '1', '', '', '1')

DTC_NAMES = {
    12: 'Engine not running', 13: 'Oxygen sensor circuit',
    14: 'Coolant temperature high', 15: 'Coolant temperature low',
    21: 'Throttle position high', 22: 'Throttle position low',
    23: 'Not used', 24: 'Vehicle speed sensor',
    25: 'Not used', 31: 'Not used',
    32: 'Exhaust gas recirculation', 33: 'Manifold absolute pressure high',
    34: 'Manifold absolute pressure low', 35: 'Not used', 41: 'Not used',
    42: 'Electronic spark timing', 43: 'Electronic spark control / knock',
    44: 'Oxygen sensor lean', 45: 'Oxygen sensor rich', 51: 'PROM error',
    52: 'Calibration pack missing', 53: 'Not used', 54: 'Fuel pump relay failure',
    55: 'ADU error',
}


def dtc_text(snapshot):
    return ';  '.join(f'{t.code}: {DTC_NAMES.get(t.code, t.label) if snapshot.profile!="1227747" else t.label}'
                      for t in sorted(snapshot.trouble_codes, key=lambda t: t.code)) or 'NONE'


# WinALDL flag registers/bits, with abbreviations expanded for this van.
FLAG_ROWS = (
    ('MW2',0,'MW2 VSS','Road speed pulse occurred (6.25 ms check)'),
    ('MW2',1,'MW2 OL IDLE','Open-loop idle for AIR switch engagement'),
    ('MW2',2,'MW2 DRP','Reference pulse occurred (6.25 ms check)'),
    ('MW2',3,'MW2 TEST','Factory test mode'),
    ('MW2',4,'MW2 DIAG','Diagnostic mode'),
    ('MW2',5,'MW2 ALDL','Assembly Line Diagnostic Link mode'),
    ('MW2',6,'MW2 REG IDLE','Regular idle (⭕ first time; 🟢 regular)'),
    ('MW2',7,'MW2 IDLE','Idle'),
    ('MWAF1',0,'MWAF1 FLOOD','Cranked in clear-flood mode'),
    ('MWAF1',1,'MWAF1 BLM','Learn storage enabled'),
    ('MWAF1',2,'MWAF1 LOW BAT','Low battery'),
    ('MWAF1',3,'MWAF1 AF PARK','Cold Park-to-Drive air/fuel decay complete'),
    ('MWAF1',4,'MWAF1 ASYNC','Asynchronous fuel delivery'),
    ('MWAF1',5,'MWAF1 CL IDLE','Closed loop for open-loop-idle condition'),
    ('MWAF1',7,'MWAF1 CL','Closed-loop oxygen feedback active'),
    ('MWAF1',6,'MWAF1 RICH','Rich mixture'),
    ('MCU2IO',0,'MCU2IO AIR','AIR switch solenoid engaged'),
    ('MCU2IO',1,'MCU2IO DIVERT','AIR divert solenoid engaged'),
    ('MCU2IO',2,'MCU2IO OF3','Governor overspeed light'),
    ('MCU2IO',3,'MCU2IO TCC','Torque converter clutch locked'),
    ('MCU2IO',4,'MCU2IO PN','Park / neutral input'),
    ('MCU2IO',5,'MCU2IO NO HIGH','High-gear switch (0=high gear active)'),
    ('MCU2IO',6,'MCU2IO FRTH','Not used'),
    ('MCU2IO',7,'MCU2IO NO AC','No air-conditioning request'),
)

class ReferencePulseAverage:
    """Sample-count percentage over an elapsed-time window, not a pulse rate."""
    def __init__(self):
        self.samples=deque()

    def add(self, received, is_set):
        self.samples.append((received,bool(is_set)))
        while self.samples and received-self.samples[0][0]>60:
            self.samples.popleft()
        return 100.0*sum(value for _,value in self.samples)/len(self.samples)


def flag_relevance(snapshot):
    """Display-only applicability; never modify/log a different bit value.

    Idle-only labels follow the ECM idle indication, not an RPM guess.
    Unexpected asserted TCC/A-C-disable states remain visible.
    """
    running=snapshot.rpm > 0
    idle=running and bool(snapshot.raw_fields['MW2'] & 0x80)
    park_neutral=bool(snapshot.raw_fields['MCU2IO'] & 0x10)
    relevance=[]
    for register,bit,_,_ in FLAG_ROWS:
        asserted=bool(snapshot.raw_fields[register] & (1 << bit))
        applies=True
        if snapshot.profile=='1227747' and (register,bit) in (('MW2',1),('MWAF1',5)):
            applies=True
        elif snapshot.profile=='1227747' and (register,bit)==('MWAF1',0):
            applies=False  # Published A058 explicitly says this indication is unreliable.
        elif (register,bit) in (('MW2',1),('MWAF1',5)):
            applies=idle
        elif (register,bit)==('MCU2IO',3):
            applies=asserted or (running and not park_neutral and snapshot.speed_mph > 0)
        elif (register,bit)==('MCU2IO',6):
            applies=False  # A179 explicitly reserves FRTH.
        elif (register,bit)==('MWAF1',6):
            applies=running  # Rich/lean remains useful in open loop too.
        relevance.append(applies)
    return relevance


def display_values(snapshot, latest=False):
    values = []
    for (_, _, attribute, spec),unit in zip(SENSORS,SENSOR_UNITS):
        value = getattr(snapshot, attribute)
        if value is None:
            values.append('\u2014');continue
        text = str(value) if spec == 'int' else format(value, spec)
        if latest and attribute == 'oxygen_voltage':
            mixture = 'lean' if value < 0.45 else 'rich' if value > 0.45 else 'reference'
            text = f'{value:.2f} V {mixture}'
            values.append(text)
        else:
            values.append(text + (' '+unit if latest and unit else ''))
    values += [bool(snapshot.raw_fields[register] & (1 << bit))
               for register,bit,_,_ in FLAG_ROWS]
    values += [dtc_text(snapshot)]
    return values


def receive(stop, messages, logger, mqtt=None, settings=None):
    """Own the FTDI handle on one worker thread; always close on exit/retry."""
    settings = settings or AppConfig.load()
    serial = settings.serial_number
    baud = settings.baudrate
    while not stop.is_set():
        try:
            messages.put(('status', f'Connecting FT232R {serial} / D2XX / {baud} baud'))
            selected_serial=select_ftdi_device(D2XXAPI().list_devices()).serial_number if serial=='auto' else serial
            with D2XXReader(D2XXConfig(selected_serial,baudrate=baud,frame_length=None if settings.auto_profile else settings.decoder.frame_length)) as reader:
                detector=KnownProfileDetector()
                messages.put(('status', f'CONNECTED  |  FT232R {selected_serial}  |  D2XX {baud}  |  waiting for van data'))
                while not stop.is_set():
                    for event in reader.read_events():
                        if stop.is_set():
                            break
                        received=time.monotonic()
                        if settings.auto_profile:
                            accepted=detector.feed(event,received)
                            if not accepted:
                                messages.put(('status','Detecting known profile: waiting for 3 matching 20/23-byte frames' if event.valid else f'Waiting for sync: {event.error}'))
                                continue
                        else:
                            accepted=[(event.payload,received)] if event.valid else []
                        if not accepted:
                            messages.put(('status', f'Waiting for sync: {event.error}'))
                            continue
                        selected=settings.for_frame_length(len(accepted[0][0])) if settings.auto_profile else settings
                        if selected.decoder!=settings.decoder:
                            logger.request_close()
                            if mqtt is not None:mqtt.request_close()
                            while not logger.done.is_set() or (mqtt is not None and not mqtt.done.is_set()):
                                if stop.wait(.05):return
                            change={'settings':selected,'ready':threading.Event(),'received':accepted[0][1],
                                    'previous_log_error':logger.status()['error']}
                            messages.put(('profile',change))
                            while not change['ready'].wait(.05):
                                if stop.is_set():return
                            if 'error' in change:
                                messages.put(('status','Profile setup failed: '+change['error']))
                                stop.set();return
                            settings=selected;logger=change['logger'];mqtt=change['mqtt']
                        for payload,received in accepted:
                            if stop.is_set():break
                            snapshot=decode_frame(payload,settings.decoder)
                            logger.submit(snapshot,received)
                            if mqtt is not None:mqtt.submit(snapshot,received)
                            timestamp=(datetime.now()-timedelta(seconds=max(0,time.monotonic()-received))).strftime('%H:%M:%S')
                            messages.put(('frame',(timestamp,snapshot,received)))
        except Exception as exc:
            if not stop.is_set():
                messages.put(('status', f'DISCONNECTED / retrying: {exc}'))
                stop.wait(2)
    messages.put(('stopped', None))


class VanDisplay:
    def __init__(self, root, settings=None, offline=False, log_directory=None):
        self.root = root
        self.offline=offline
        self.log_directory=log_directory
        self.settings = settings or AppConfig.load()
        self.root.title(self.settings.title+' - FT232R - '+__version__)
        self.root.configure(bg=BACKGROUND)
        # Use the primary monitor's usable area, keeping the taskbar accessible.
        x, y, width, height = self.work_area()
        self.root.geometry(f'{width//2}x{height-32}+{x+width//2}+{y}')
        self.fonts = {}
        self.root.after(100, self.place_window)
        # Give the footer its own measured layout space instead of painting it
        # against the canvas edge, where DPI/font descenders can be clipped.
        self.footer=tk.Label(root,bg=BACKGROUND,fg=GREEN,anchor='w',justify='left',
                             font=('Consolas',-14),padx=8,pady=6)
        self.footer.pack(side='bottom',fill='x')
        self.footer.configure(cursor='hand2')
        self.footer.bind('<Button-1>',self.open_log_folder)
        self.canvas = tk.Canvas(root, bg=BACKGROUND, highlightthickness=0)
        self.canvas.pack(fill='both', expand=True)
        self.button_bar=tk.Frame(root,bg=BACKGROUND)
        self.button_bar.place(relx=1.0,x=-10,y=4,anchor='ne')
        self.clear_button=tk.Button(self.button_bar,text='Clear Faults',command=self.clear_faults,
                                    bg='#808080',fg=GREEN,activebackground='#808080',
                                    activeforeground=GREEN,relief='solid',borderwidth=1,
                                    font=('Consolas',-14,'bold'),takefocus=True)
        self.clear_button.pack(side='right',padx=(5,0))
        self.specification_button=tk.Button(self.button_bar,text='Specification',
                                    command=self.open_specification,
                                    bg='#808080',fg=GREEN,activebackground='#808080',
                                    activeforeground=GREEN,relief='solid',borderwidth=1,
                                    font=('Consolas',-14,'bold'),takefocus=True)
        self.specification_button.pack(side='right')
        self.history = deque(maxlen=60)
        self.stop = threading.Event()
        self.messages = queue.Queue()
        self.status = 'Starting FT232R direct USB connection...'
        self.recorded_history = None
        self.last_frame = None
        self.drp_average = ReferencePulseAverage()
        self.frame_times = deque(maxlen=6)  # Six arrivals give five intervals.
        self.frame_count = 0
        self.latest_o2_voltage = None
        self.closing = False
        self.previous_log_errors=[]
        self.logger=WinALDLLogger(directory=log_directory,decoder_config=self.settings.decoder)
        self.start_mqtt()
        def restore_history():
            try:
                saved=newest_history(log_directory or documents_directory()/'WinALDL',self.settings.decoder)
                self.messages.put(('recorded',saved))
            except (OSError,ValueError):
                self.messages.put(('recorded',None))
        threading.Thread(target=restore_history,daemon=True).start()
        self.worker = threading.Thread(target=self.stop.wait,daemon=True) if offline else threading.Thread(target=receive, args=(self.stop,self.messages,self.logger,self.mqtt,self.settings), daemon=True)
        self.worker.start()
        self.canvas.bind('<Configure>', lambda event: self.paint())
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.after(100,self.poll)

    def start_mqtt(self):
        self.mqtt=None
        self.mqtt_error=''
        if not self.offline:
            from g2500_aldl.configuration import read_toml, default_config_path
            try:
                if 'mqtt' in read_toml(default_config_path()):
                    self.mqtt=MQTTPublisher(MQTTConfig.load(),on_close=lambda: self.messages.put(('close',None)),decoder_config=self.settings.decoder)
                else:self.mqtt_error='MQTT disabled'
            except (ImportError, ValueError, OSError):
                self.mqtt_error='MQTT unavailable: check Documents/ALDLai/config.toml'
        else:self.mqtt_error='Offline package verification'

    def activate_profile(self,change):
        try:
            if change.get('previous_log_error'):self.previous_log_errors.append(change['previous_log_error'])
            self.settings=change['settings']
            self.root.title(self.settings.title+' - FT232R - '+__version__)
            self.history.clear();self.recorded_history=None
            self.frame_times.clear();self.drp_average=ReferencePulseAverage()
            self.last_frame=None;self.frame_count=0;self.latest_o2_voltage=None
            self.logger=WinALDLLogger(directory=self.log_directory,decoder_config=self.settings.decoder,
                                     started=change['received'])
            self.start_mqtt()
            change.update(logger=self.logger,mqtt=self.mqtt)
        except Exception as exc:
            change['error']=str(exc)
        finally:
            change['ready'].set()

    def work_area(self):
        try:
            import ctypes
            from ctypes import wintypes
            rect=wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(48,0,ctypes.byref(rect),0):
                return rect.left,rect.top,rect.right-rect.left,rect.bottom-rect.top
        except (ImportError,AttributeError,OSError):
            pass
        return 0,0,self.root.winfo_screenwidth(),self.root.winfo_screenheight()

    def place_window(self):
        # Exact outer-window bounds: right half, full usable monitor height.
        try:
            import ctypes
            x,y,width,height=self.work_area()
            handle=ctypes.windll.user32.GetParent(self.root.winfo_id())
            ctypes.windll.user32.MoveWindow(handle,x+width//2,y,width-width//2,height,True)
        except (AttributeError,OSError):
            pass

    def rows(self):
        rows=[('section','FAULT CODES'), ('dtc','DTC',''),
              ('section','DECODED SENSOR DATA')]
        # Keep source indices explicit so display ordering never changes decoding
        # or associates a history/nominal value with the wrong row.
        rich_index=next(i for i,r in enumerate(FLAG_ROWS) if r[:2]==('MWAF1',6))
        rich=FLAG_ROWS[rich_index]
        c1500=self.settings.decoder.profile=='1227747'
        for i,(name,full,_,_) in enumerate(SENSORS):
            if c1500 and i>=13:continue
            rows.append(('data',name.replace('_',' '),full.replace('_',' '),i))
            if name=='O2':
                rows.append(('flag',rich[2],rich[3],len(SENSORS)+rich_index))
        rows += [('section','STATUS FLAGS - green=1; red ring=0; gray=N/A')]
        for i,(register,bit,short,full) in enumerate(FLAG_ROWS):
            if i==rich_index:continue
            if c1500:
                full=self.settings.decoder.definitions[0][register][bit].replace('_',' ')
                short={('MW2',1):'MW2 ESC PE',('MWAF1',0):'MWAF1 FLOOD',
                       ('MWAF1',3):'MWAF1 4-3',('MWAF1',5):'MWAF1 OLD HIGH',
                       ('MCU2IO',2):'MCU2IO AC DIS',('MCU2IO',5):'MCU2IO HG SW'}.get((register,bit),short)
            rows.append(('flag',short,full,len(SENSORS)+i))
            if short=='MW2 DRP':
                rows.append(('derived','DRP 60S','Reference pulse set - last 60 seconds',-1))
        return rows

    def paint(self):
        c=self.canvas
        w,h=c.winfo_width(),c.winfo_height()
        if w<100 or h<100:return
        c.delete('all')
        rows=self.rows()
        top,bottom=77,12
        dtc = self.history[0][2][-1] if self.history else 'Waiting for data'
        # Reserve enough height for every fault description, including a full bitmap.
        dtc_units = max(2, (len(dtc)+59)//60)
        row_height=(h-top-bottom)/(len(rows)+dtc_units)
        size=max(8,min(22,int(row_height*0.78)))
        font=('Consolas',-size)
        bold=('Consolas',-size,'bold')
        name_font=('Consolas',-max(6,round(size*0.75)))
        title=('Consolas',-max(12,min(24,size+3)),'bold')
        c.create_text(10,14,text=self.settings.title,anchor='w',fill='#ffffff',font=title)
        status=self.status
        if self.recorded_history is not None:
            saved=self.recorded_history
            status=f'RECORDED {saved.timestamp(saved.rows[-1])} | {saved.path.name} | waiting for live data'
        age=''
        if self.last_frame is not None:
            elapsed=time.monotonic()-self.last_frame
            age=f'  |  last frame {elapsed:.1f}s ago'
            if len(self.frame_times)>1:
                span=self.frame_times[-1]-self.frame_times[0]
                hz=(len(self.frame_times)-1)/span if span>0 else 0.0
                age+=f'  |  {hz:.2f} Hz'
            else:
                age+='  |  -- Hz'
            if elapsed>4:status='NO FRESH DATA - showing last received values'
        self.text(10,39,status+age,w-20,('Consolas',-max(8,size-1)))
        self.text(10,61,'Newest at left; older at right.  |  '+(self.recorded_history.warning if self.recorded_history and self.recorded_history.warning else (self.mqtt.status() if self.mqtt else self.mqtt_error)),w-20,('Consolas',-max(8,size-2)))
        measure=tkfont.Font(font=font)
        acronym_width=max(measure.measure(row[1]) for row in rows if row[0] in ('data','flag','derived'))+14
        name_measure=tkfont.Font(font=name_font)
        name_width=max(name_measure.measure(row[2]) for row in rows if row[0] in ('data','flag','derived'))+14
        nominal_width=max(measure.measure('NOMINAL'),
                          max(measure.measure(v) for v in SENSOR_NOMINALS))+14
        nominal_start=acronym_width+name_width
        start=nominal_start+nominal_width
        value_width=max(80,measure.measure('0.97 V rich')+14,measure.measure('255 counts')+14)
        columns=max(1,int((w-start)/value_width))
        value_width=(w-start)/columns
        boundaries=[0,acronym_width,nominal_start,start]+[start+value_width*i for i in range(1,columns+1)]
        header_y=top+row_height/2
        self.text(5,header_y,'ACRONYM',acronym_width-10,bold,color='#ffffff')
        self.text(acronym_width+5,header_y,'FULL NAME',name_width-10,bold,color='#ffffff')
        self.text(nominal_start+5,header_y,'NOMINAL',nominal_width-10,bold,color='#ffffff')
        for i in range(columns):
            label=self.history[i][0] if i<len(self.history) else ('LATEST' if i==0 else f'-{i}')
            self.text(start+i*value_width+4,header_y,label,value_width-8,bold,color='#ffffff')
        value_row=0
        yy=top+row_height
        horizontal=[top,yy]
        for row in rows:
            if row[0]=='section':
                c.create_rectangle(0,yy,w,yy+row_height,fill='#071b12',outline='')
                self.text(5,yy+row_height/2,row[1],w-10,bold,color='#ffffff')
            elif row[0]=='dtc':
                dtc_y=yy
                dtc_end=yy+dtc_units*row_height
                self.text(5,yy+row_height/2,'DTC',acronym_width-10,font)
                # One merged cell replaces full name, nominal and all timestamps.
                # Canvas wrapping preserves the complete descriptions; no ellipsis.
                c.create_text(acronym_width+5,yy+4,text=dtc,anchor='nw',
                              width=w-acronym_width-12,fill=GREEN,font=name_font)
            else:
                value_row=row[3]
                if value_row%2==0:c.create_rectangle(0,yy,w,yy+row_height,fill='#07100c',outline='')
                self.text(5,yy+row_height/2,row[1],acronym_width-10,font)
                self.text(acronym_width+5,yy+row_height/2,row[2],name_width-10,name_font)
                nominal=('' if self.settings.decoder.profile=='1227747' else '46.7-100 %') if row[0]=='derived' else (SENSOR_NOMINALS+FLAG_NOMINALS)[value_row]
                if row[0]=='flag' and row[1]=='MW2 DRP':
                    # Either sampled state is expected for the brief reference check.
                    radius=min(8,row_height*0.28)
                    cy=yy+row_height/2
                    for fraction,on in ((0.35,True),(0.65,False)):
                        cx=nominal_start+nominal_width*fraction
                        c.create_text(cx,cy,text='🟢' if on else '⭕',
                                      font=('Segoe UI Emoji',-max(8,int(row_height*0.65))),fill=GREEN if on else '#ff0000')
                elif row[0]=='flag' and nominal in ('0','1'):
                    radius=min(8,row_height*0.28)
                    cx=nominal_start+nominal_width/2
                    cy=yy+row_height/2
                    on=nominal=='1'
                    c.create_text(cx,cy,text='🟢' if on else '⭕',
                                  font=('Segoe UI Emoji',-max(8,int(row_height*0.65))),fill=GREEN if on else '#ff0000')
                else:
                    self.text(nominal_start+5,yy+row_height/2,nominal,nominal_width-10,font)
                for j in range(min(columns,len(self.history))):
                    value=(f'{self.history[j][4]:.1f}'+(' %' if j==0 else '')) if row[0]=='derived' else self.history[j][2 if j==0 else 1][value_row]
                    if row[0]=='flag':
                        radius=min(8,row_height*0.28)
                        cx=start+(j+0.5)*value_width
                        cy=yy+row_height/2
                        relevant=self.history[j][3][value_row-len(SENSORS)]
                        fill=(O2_RICH if row[1]=='MWAF1 RICH' else GREEN) if value else '#000000'
                        outline=(O2_RICH if value else O2_LEAN) if row[1]=='MWAF1 RICH' else (GREEN if value else '#ff3030')
                        if not relevant: fill=outline=IRRELEVANT
                        if relevant and row[1]!='MWAF1 RICH':
                            c.create_text(cx,cy,text='🟢' if value else '⭕',
                                          font=('Segoe UI Emoji',-max(8,int(row_height*0.65))),fill=GREEN if value else '#ff0000')
                        else:
                            c.create_oval(cx-radius,cy-radius,cx+radius,cy+radius,
                                          fill=fill,outline=outline,width=2)
                    else:
                        color=GREEN
                        if row[1]=='O2':
                            # Each history cell carries its own voltage; never use
                            # the newest sample to color older measurements.
                            voltage=float(self.history[j][1][value_row])
                            if voltage < 0.45: color=O2_LEAN
                            elif voltage > 0.45: color=O2_RICH
                        self.text(start+j*value_width+4,yy+row_height/2,value,value_width-8,
                                  bold if j==0 else font,color=color)
                value_row+=1
            yy += row_height*(dtc_units if row[0]=='dtc' else 1)
            horizontal.append(yy)
        end=h-bottom
        for xx in boundaries:
            if xx in (0,acronym_width,w):
                c.create_line(xx,top,xx,end,fill=GRID)
            else:
                c.create_line(xx,top,xx,dtc_y,fill=GRID)
                c.create_line(xx,dtc_end,xx,end,fill=GRID)
        for yline in horizontal:
            c.create_line(0,yline,w,yline,fill=GRID)
        c.create_line(0,end,w,end,fill=GRID)
        log=self.logger.status()
        log_text=(log['error'] if log['error'] else f"LOGGING: {log['written']} saved / {log['pending']} queued  |  {log['path']}")
        if self.previous_log_errors:log_text+='  |  EARLIER LOG: '+self.previous_log_errors[-1]
        if log['dropped']:log_text+=f"  |  UNSAVED: {log['dropped']}"
        self.footer.configure(text=log_text,wraplength=max(100,w-16),
                              font=('Consolas',-max(8,size-2)))

    def text(self,x,y,text,width,font,color=GREEN):
        if font not in self.fonts:self.fonts[font]=tkfont.Font(font=font)
        f=self.fonts[font]
        text=str(text)
        if f.measure(text)>width:
            while text and f.measure(text+'...')>width:text=text[:-1]
            text+='...'
        if '⭕' in text or '🟢' in text:
            for character in text:
                self.canvas.create_text(x,y,text=character,anchor='w',
                                        fill='#ff0000' if character=='⭕' else color,font=font)
                x+=f.measure(character)
        else:
            self.canvas.create_text(x,y,text=text,anchor='w',fill=color,font=font)

    def poll(self):
        if self.closing:return
        while True:
            try:kind,value=self.messages.get_nowait()
            except queue.Empty:break
            if kind=='close':
                self.close()
                return
            if kind=='profile':
                self.activate_profile(value)
            elif kind=='recorded':
                self.restore_recorded(value)
            elif kind=='status':self.status=value
            elif kind=='frame':
                timestamp,snapshot,received=value
                if self.recorded_history is not None:
                    self.history.clear();self.drp_average=ReferencePulseAverage()
                    self.recorded_history=None
                self.latest_o2_voltage=snapshot.oxygen_voltage
                self.history.appendleft((timestamp,display_values(snapshot),display_values(snapshot,latest=True),
                                         flag_relevance(snapshot),
                                         self.drp_average.add(received,bool(snapshot.raw_fields['MW2'] & 4))))
                # Do not average across a disconnected/stale reception gap.
                if self.last_frame is not None and received-self.last_frame>4:
                    self.frame_times.clear()
                self.frame_times.append(received)
                self.last_frame=received;self.frame_count+=1
                self.status=f'LIVE  |  {"AUTO " if self.settings.auto_profile else ""}{self.settings.decoder.data_standard.upper()} / {len(snapshot.raw)} bytes  |  PROM {snapshot.prom_id}  |  {snapshot.rpm} RPM'
        self.paint()
        self.root.after(250,self.poll)

    def restore_recorded(self,saved):
        # A slow disk read must never replace live data already received.
        if saved is None or self.last_frame is not None:return
        if hasattr(self,'settings') and saved.rows[-1].snapshot.profile!=self.settings.decoder.profile:return
        self.recorded_history=saved
        self.history.clear()
        average=ReferencePulseAverage()
        for row in saved.rows:
            snapshot=row.snapshot
            self.history.appendleft((saved.timestamp(row).split(' ')[1],
                                     display_values(snapshot),display_values(snapshot,latest=True),
                                     flag_relevance(snapshot),
                                     average.add(row.time_seconds,bool(snapshot.raw_fields['MW2'] & 4))))
        self.latest_o2_voltage=saved.rows[-1].snapshot.oxygen_voltage

    def open_specification(self):
        from pathlib import Path
        import subprocess
        path=Path(__file__).resolve().parent/'research'/('A058.DS' if self.settings.decoder.profile=='1227747' else 'A179.DS')
        try:
            if not path.is_file():raise FileNotFoundError(f'Specification not found: {path}')
            # .DS may have no Windows association; open this text specification
            # explicitly in Notepad instead of relying on a file association.
            subprocess.Popen(['notepad.exe',str(path)])
        except OSError as exc:
            messagebox.showerror('Specification',str(exc),parent=self.root)

    def open_log_folder(self, event=None):
        import os
        from pathlib import Path
        path=self.logger.status().get('path')
        if not path:return
        try:
            os.startfile(str(Path(path).parent))
        except OSError as exc:
            messagebox.showerror('Open log folder',str(exc),parent=self.root)

    def clear_faults(self):
        if self.settings.decoder.profile=='1227747':
            messagebox.showinfo('Clear Faults','This read-only connection cannot clear ECM codes electronically. Use the factory procedure for your installed C1500 ECM; the G2500 fuse instructions do not apply automatically.',parent=self.root)
            return
        # No verified electronic erase operation on this van's 160-baud path.
        # Keep the actual ECM-reported bits visible; never clear them locally.
        messagebox.showinfo('Clear Faults - manual ECM reset required',
            'This FT232R / 160-baud connection has no supported electronic '
            'clear-code command. This button does not erase ECM memory.\n\n'
            '1. Stop the engine and turn the ignition OFF.\n'
            '2. Remove the 10 A ECM B fuse (constant battery / memory power) '
            'for at least 30 seconds. The 10 A ECM I fuse is ignition power; '
            'removing ECM I alone does not disconnect the memory feed. '
            'GM labels these ECM B and ECM I, not ECM A.\n'
            '3. Reinstall the fuse, restart, and watch the DTC row for codes '
            'that return. Allow a normal warm-up and appropriate operating conditions.\n\n'
            'GM explicitly describes stored codes remaining after the light goes out '
            'when an intermittent fault disappears.\n\n'
            'Resetting ECM memory also resets learned fuel corrections. '
            'The dashboard continues logging and only updates codes from received data.',
            parent=self.root)

    def close(self):
        if self.closing:return
        self.closing=True;self.stop.set();self.status='Disconnecting FT232R...';self.paint()
        if self.mqtt is not None: self.mqtt.request_close()
        self.await_close()

    def await_close(self):
        if self.worker.is_alive():self.root.after(50,self.await_close)
        else:
            self.logger.request_close()
            if self.logger.done.is_set() and (self.mqtt is None or self.mqtt.done.is_set()):
                self.root.destroy()
            else:
                self.status='Saving and closing log file...'
                self.paint()
                self.root.after(50,self.await_close)


def main():
    import sys
    if len(sys.argv)>1 and sys.argv[1]=='--smoke-test':
        from g2500_aldl.portable import smoke_test
        smoke_test(sys.argv[2])
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError,OSError):
        pass
    root=tk.Tk()
    try:
        VanDisplay(root)
        root.mainloop()
    except Exception as exc:
        messagebox.showerror('ALDLai startup',f'Unable to open ALDLai:\n{exc}\n\nCheck Documents/ALDLai/config.toml and folder permissions.',parent=root)
        root.destroy()

if __name__=='__main__':main()
