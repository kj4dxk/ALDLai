"""ALDLai: display-only dashboard for Paul's G2500 and FT232R cable.
Run: python van_display.py (or pythonw van_display.py). Close window to stop.
"""
from collections import deque
from datetime import datetime
import queue
import threading
import time
import tkinter as tk
import tkinter.font as tkfont

from g2500_aldl import D2XXConfig, D2XXReader, decode_frame
from g2500_aldl.logging_io import WinALDLLogger

SERIAL = 'FTVMY5QN'
BACKGROUND = '#050909'
GREEN = '#39ff14'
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
    ('O2', 'Oxygen Sensor', 'oxygen_voltage', '.3f'),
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

# WinALDL flag registers/bits, with abbreviations expanded for this van.
FLAG_ROWS = (
    ('MW2',0,'MW2 VSS','Vehicle speed sensor pulse occurred'),
    ('MW2',1,'MW2 OL IDLE','Open-loop idle'),
    ('MW2',2,'MW2 DRP','Distributor reference pulse occurred'),
    ('MW2',3,'MW2 TEST','Factory test mode'),
    ('MW2',4,'MW2 DIAG','Diagnostic mode'),
    ('MW2',5,'MW2 ALDL','Assembly Line Diagnostic Link mode'),
    ('MW2',6,'MW2 FIRST IDLE','First-time idle (since engine start)'),
    ('MW2',7,'MW2 IDLE','Idle'),
    ('MWAF1',0,'MWAF1 FLOOD','Clear flood / not closed loop'),
    ('MWAF1',1,'MWAF1 BLM','Block Learn Multiplier enabled'),
    ('MWAF1',2,'MWAF1 LOW BAT','Low battery - idle control inhibited'),
    ('MWAF1',3,'MWAF1 AF PARK','Air/fuel cold park'),
    ('MWAF1',4,'MWAF1 ASYNC','Asynchronous fuel delivery'),
    ('MWAF1',5,'MWAF1 CL IDLE','Closed-loop idle'),
    ('MWAF1',6,'MWAF1 RICH','Rich mixture'),
    ('MWAF1',7,'MWAF1 CL','Closed-loop oxygen feedback active'),
    ('MCU2IO',0,'MCU2IO AIR','Air switch / fan 1 / idle-kicker light'),
    ('MCU2IO',1,'MCU2IO DIVERT','Air diversion / fan 2'),
    ('MCU2IO',2,'MCU2IO AC OFF','Air conditioning disabled'),
    ('MCU2IO',3,'MCU2IO TCC','Torque converter clutch locked'),
    ('MCU2IO',4,'MCU2IO PN','Park / neutral input'),
    ('MCU2IO',5,'MCU2IO NO HIGH','Not in high gear'),
    ('MCU2IO',6,'MCU2IO KICKER','Idle-kicker switch / heated windshield'),
    ('MCU2IO',7,'MCU2IO NO AC','No air-conditioning request'),
)

def display_values(snapshot, latest=False):
    values = []
    for (_, _, attribute, spec),unit in zip(SENSORS,SENSOR_UNITS):
        value = getattr(snapshot, attribute)
        text = str(value) if spec == 'int' else format(value, spec)
        values.append(text + (' '+unit if latest and unit else ''))
    values += [bool(snapshot.raw_fields[register] & (1 << bit))
               for register,bit,_,_ in FLAG_ROWS]
    values += [','.join(str(t.code) for t in snapshot.trouble_codes) or 'NONE']
    return values


def receive(stop, messages, logger):
    """Own the FTDI handle on one worker thread; always close on exit/retry."""
    while not stop.is_set():
        try:
            messages.put(('status', f'Connecting FT232R {SERIAL} / D2XX / 4800 baud'))
            with D2XXReader(D2XXConfig(SERIAL)) as reader:
                messages.put(('status', f'CONNECTED  |  FT232R {SERIAL}  |  D2XX 4800  |  waiting for van data'))
                while not stop.is_set():
                    for event in reader.read_events():
                        if stop.is_set():
                            break
                        if event.valid:
                            snapshot = decode_frame(event.payload)
                            received=time.monotonic()
                            logger.submit(snapshot,received)
                            messages.put(('frame', (datetime.now().strftime('%H:%M:%S'), snapshot, received)))
                        else:
                            messages.put(('status', f'Waiting for sync: {event.error}'))
        except Exception as exc:
            if not stop.is_set():
                messages.put(('status', f'DISCONNECTED / retrying: {exc}'))
                stop.wait(2)
    messages.put(('stopped', None))


class VanDisplay:
    def __init__(self, root):
        self.root = root
        self.root.title('ALDLai - 1992 GMC G2500 5.7L - FT232R')
        self.root.configure(bg=BACKGROUND)
        # Use the primary monitor's usable area, keeping the taskbar accessible.
        x, y, width, height = self.work_area()
        self.root.geometry(f'{width//2}x{height-32}+{x+width//2}+{y}')
        self.fonts = {}
        self.root.after(100, self.place_window)
        self.canvas = tk.Canvas(root, bg=BACKGROUND, highlightthickness=0)
        self.canvas.pack(fill='both', expand=True)
        self.history = deque(maxlen=60)
        self.stop = threading.Event()
        self.messages = queue.Queue()
        self.status = 'Starting FT232R direct USB connection...'
        self.last_frame = None
        self.frame_count = 0
        self.closing = False
        self.logger=WinALDLLogger()
        self.worker = threading.Thread(target=receive, args=(self.stop,self.messages,self.logger), daemon=True)
        self.worker.start()
        self.canvas.bind('<Configure>', lambda event: self.paint())
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.after(100,self.poll)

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
        rows=[('section','DECODED SENSOR DATA')]
        rows += [('data',name.replace('_',' '),full.replace('_',' ')) for name,full,_,_ in SENSORS]
        rows += [('section','STATUS FLAGS - filled green = 1; red ring = 0')]
        rows += [('flag',short,full) for _,_,short,full in FLAG_ROWS]
        rows += [('section','DIAGNOSTIC STATUS')]
        rows += [('data','DTC','Set Diagnostic Trouble Codes')]
        return rows

    def paint(self):
        c=self.canvas
        w,h=c.winfo_width(),c.winfo_height()
        if w<100 or h<100:return
        c.delete('all')
        rows=self.rows()
        top,bottom=77,25
        row_height=(h-top-bottom)/(len(rows)+1)
        size=max(8,min(22,int(row_height*0.78)))
        font=('Consolas',-size)
        bold=('Consolas',-size,'bold')
        name_font=('Consolas',-max(6,round(size*0.75)))
        title=('Consolas',-max(12,min(24,size+3)),'bold')
        c.create_text(10,14,text='1992 GMC G2500  |  5.7L TBI  |  ALDLai',anchor='w',fill='#ffffff',font=title)
        status=self.status
        age=''
        if self.last_frame is not None:
            elapsed=time.monotonic()-self.last_frame
            age=f'  |  last frame {elapsed:.1f}s ago'
            if elapsed>4:status='NO FRESH DATA - showing last received values'
        self.text(10,39,status+age,w-20,('Consolas',-max(8,size-1)))
        c.create_text(10,61,text='Newest at left; older readings march to the right.  Close window to disconnect.',anchor='w',fill=GREEN,font=('Consolas',-max(8,size-2)))
        measure=tkfont.Font(font=font)
        acronym_width=max(measure.measure(row[1]) for row in rows if row[0] in ('data','flag'))+14
        name_measure=tkfont.Font(font=name_font)
        name_width=max(name_measure.measure(row[2]) for row in rows if row[0] in ('data','flag'))+14
        start=acronym_width+name_width
        value_width=max(80,measure.measure('255 counts')+14)
        columns=max(1,int((w-start)/value_width))
        value_width=(w-start)/columns
        boundaries=[0,acronym_width,start]+[start+value_width*i for i in range(1,columns+1)]
        header_y=top+row_height/2
        self.text(5,header_y,'ACRONYM',acronym_width-10,bold,color='#ffffff')
        self.text(acronym_width+5,header_y,'FULL NAME',name_width-10,bold,color='#ffffff')
        for i in range(columns):
            label=self.history[i][0] if i<len(self.history) else ('LATEST' if i==0 else f'-{i}')
            self.text(start+i*value_width+4,header_y,label,value_width-8,bold,color='#ffffff')
        value_row=0
        for i,row in enumerate(rows,1):
            yy=top+i*row_height
            if row[0]=='section':
                c.create_rectangle(0,yy,w,yy+row_height,fill='#071b12',outline='')
                self.text(5,yy+row_height/2,row[1],w-10,bold,color='#ffffff')
            else:
                if value_row%2==0:c.create_rectangle(0,yy,w,yy+row_height,fill='#07100c',outline='')
                self.text(5,yy+row_height/2,row[1],acronym_width-10,font)
                self.text(acronym_width+5,yy+row_height/2,row[2],name_width-10,name_font)
                for j in range(min(columns,len(self.history))):
                    value=self.history[j][2 if j==0 else 1][value_row]
                    if row[0]=='flag':
                        radius=min(8,row_height*0.28)
                        cx=start+(j+0.5)*value_width
                        cy=yy+row_height/2
                        c.create_oval(cx-radius,cy-radius,cx+radius,cy+radius,
                                      fill=GREEN if value else '#000000',
                                      outline=GREEN if value else '#ff3030',width=2)
                    else:
                        self.text(start+j*value_width+4,yy+row_height/2,value,value_width-8,bold if j==0 else font)
                value_row+=1
        end=top+(len(rows)+1)*row_height
        for xx in boundaries:c.create_line(xx,top,xx,end,fill=GRID)
        for i in range(len(rows)+2):c.create_line(0,top+i*row_height,w,top+i*row_height,fill=GRID)
        log=self.logger.status()
        log_text=(log['error'] if log['error'] else f"LOGGING: {log['written']} saved / {log['pending']} queued  |  {log['path']}")
        if log['dropped']:log_text+=f"  |  UNSAVED: {log['dropped']}"
        self.text(8,h-12,log_text,w-16,('Consolas',-max(8,size-2)))

    def text(self,x,y,text,width,font,color=GREEN):
        if font not in self.fonts:self.fonts[font]=tkfont.Font(font=font)
        f=self.fonts[font]
        text=str(text)
        if f.measure(text)>width:
            while text and f.measure(text+'...')>width:text=text[:-1]
            text+='...'
        self.canvas.create_text(x,y,text=text,anchor='w',fill=color,font=font)

    def poll(self):
        if self.closing:return
        while True:
            try:kind,value=self.messages.get_nowait()
            except queue.Empty:break
            if kind=='status':self.status=value
            elif kind=='frame':
                timestamp,snapshot,received=value
                self.history.appendleft((timestamp,display_values(snapshot),display_values(snapshot,latest=True)))
                self.last_frame=received;self.frame_count+=1
                self.status=f'LIVE  |  D2XX 4800  |  PROM {snapshot.prom_id}  |  {snapshot.rpm} RPM'
        self.paint()
        self.root.after(250,self.poll)

    def close(self):
        if self.closing:return
        self.closing=True;self.stop.set();self.status='Disconnecting FT232R...';self.paint()
        self.await_close()

    def await_close(self):
        if self.worker.is_alive():self.root.after(50,self.await_close)
        else:
            self.logger.request_close()
            if self.logger.done.is_set():
                self.root.destroy()
            else:
                self.status='Saving and closing log file...'
                self.paint()
                self.root.after(50,self.await_close)


def main():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError,OSError):
        pass
    root=tk.Tk()
    VanDisplay(root)
    root.mainloop()

if __name__=='__main__':main()
