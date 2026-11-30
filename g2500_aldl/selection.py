"""First-run and Config vehicle chooser; selections live only in config.toml."""
import json,os,re,tempfile
from pathlib import Path
from .configuration import default_config_path,ensure_user_configuration,read_toml
from .vehicle_catalog import APPLICATIONS,application_notes,find_application,application_label,application_engine_note

def selection_required(path=None):
    path=Path(path or default_config_path())
    if not path.exists():return True
    data=read_toml(path);s=data.get('selection',{})
    return s.get('location')!=str(path.resolve()) or find_application(s) is None

def save_selection(application,path=None,transport=None):
    if application not in APPLICATIONS:raise ValueError('Unknown vehicle application')
    path=ensure_user_configuration(path)
    original=path.read_text(encoding='utf-8')
    # Preserve unrelated sections, comments, transport serial, and MQTT credentials.
    original=re.sub(r'(?ms)^\[selection\]\s*\n.*?(?=^\[|\Z)','',original)
    # An explicit ECU choice must not be replaced by the old two-profile guess.
    original=re.sub(r'(?m)^(\s*auto_profile\s*=\s*)(?:true|false)',r'\g<1>false',original)
    if transport is not None:
        allowed={'backend','serial_number','com_port','com_serial','com_vid','com_pid','com_interface','com_hwid'}
        if set(transport)-allowed:raise ValueError('Unknown connection setting')
        def update(match):
            block=match[0].rstrip()+'\n'
            for key,value in transport.items():
                line=f'{key} = {json.dumps(value,ensure_ascii=False)}\n'
                pattern=rf'(?m)^{key}\s*=.*\n'
                block=re.sub(pattern,lambda m:line,block) if re.search(pattern,block) else block+line
            return block+'\n'
        original=re.sub(r'(?ms)^\[transport\]\s*\n.*?(?=^\[|\Z)',update,original)
    fields=dict(year=application.year,engine=application.engine,application=application.description,
                data_standard=application.standard,ecu=application.ecu,location=str(path.resolve()))
    text=original.rstrip()+'\n\n[selection]\n'+''.join(f'{k} = {json.dumps(v,ensure_ascii=False)}\n' for k,v in fields.items())
    # Parse before replacing; a failed save leaves the original file intact.
    from .configuration import tomllib
    tomllib.loads(text)
    fd,temp=tempfile.mkstemp(prefix='.config-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8',newline='\n') as stream:
            stream.write(text);stream.flush();os.fsync(stream.fileno())
        from .configuration import AppConfig
        AppConfig.load(temp) # Validate the entire candidate before replacing a working file.
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)
    return path

def application_notes_file(application,directory):
    """Export the former embedded notes beside the config, replacing atomically."""
    introduction=('WinALDL applicability reference: https://winaldl.joby.se/aldldata.htm\n\n'
        'The author says this is an incomplete list: different ECMs may share serial data, and one ECM can send different data in different applications. Confirm the installed ECM/PROM and application.\n\n'
        'TBI / PFI streams: ALDL pin E. Carburetor / CLCC streams: ALDL pin D. '
        'All entries here are the original 160-baud WinALDL families, using FT232R D2XX or a compatible COM sampling cable. '
        'Manual and Not listed provide the same ECU choices, with engine N/A.\n\n')
    text=('Selected application: '+application_label(application)+'\n'+application_engine_note(application)+'\nECM / WinALDL family: '+application.ecu+
          '\n\n'+application_notes(application)+'\n\n'+introduction)
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    path=directory/'WinALDL-Application-and-Bit-Notes.txt'
    if path.exists() and path.read_text(encoding='utf-8')==text:return path
    fd,temporary=tempfile.mkstemp(prefix='.winaldl-notes-',suffix='.tmp',dir=directory)
    try:
        with os.fdopen(fd,'w',encoding='utf-8',newline='\n') as stream:
            stream.write(text);stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,path)
    finally:
        if os.path.exists(temporary):os.unlink(temporary)
    return path


def build_chooser(parent,path=None,on_save=None):
    from tkinter import ttk,messagebox
    from .touch_ui import pixels,touch_list,SaveButtonPulse
    path=Path(path or default_config_path())
    current=read_toml(path).get('selection',{}) if path.exists() else {}
    window=parent
    style=ttk.Style(window);style.theme_use('clam')
    style.configure('TFrame',background='#202020')
    style.configure('TLabel',background='#202020',foreground='#ffffff')
    target=pixels(window,48)
    style.configure('TButton',background='#3b3b3b',foreground='#ffffff',font=('Segoe UI',12),padding=(pixels(window,12),pixels(window,16)))
    style.configure('Treeview',background='#2b2b2b',fieldbackground='#2b2b2b',foreground='#ffffff',rowheight=target,font=('Segoe UI',12))
    style.configure('Treeview.Heading',background='#333333',foreground='#ffffff',font=('Segoe UI',12,'bold'),padding=(8,pixels(window,12)))
    style.map('Treeview',background=[('selected','#004080')],foreground=[('selected','#ffffff')])
    frame=ttk.Frame(window,padding=24);frame.pack(fill='both',expand=True)
    frame.columnconfigure(0,weight=1)
    frame.rowconfigure(2,weight=1,minsize=target*2)
    ttk.Label(frame,text='Choose vehicle and data stream',font=('Segoe UI',15,'bold')).grid(row=0,column=0,sticky='w')
    ttk.Label(frame,text='Tap a year, engine, and application. Swipe or scroll any list. Confirm the installed ECM/PROM.',wraplength=1100,font=('Segoe UI',12)).grid(row=1,column=0,sticky='ew',pady=(4,12))
    controls=ttk.Frame(frame);controls.grid(row=2,column=0,sticky='nsew',pady=12)
    controls.rowconfigure(0,weight=1)
    controls.columnconfigure(0,weight=0,minsize=pixels(window,112))
    controls.columnconfigure(1,weight=0,minsize=pixels(window,112))
    controls.columnconfigure(2,weight=1)
    year=current.get('year','1992');engine=current.get('engine','5.7L')
    def choices(column,title):
        view=ttk.Treeview(controls,columns=('value',),show='headings',selectmode='browse',height=5)
        view.heading('value',text=title);view.column('value',width=pixels(window,110),minwidth=80,anchor='center',stretch=True)
        view.grid(row=0,column=column,sticky='nsew',padx=(0,8))
        touch_list(view,target)
        return view
    year_list=choices(0,'Year');engine_list=choices(1,'Engine')
    for value in sorted({a.year for a in APPLICATIONS}):year_list.insert('','end',iid=value,values=(value,))
    year_list.selection_set(year);year_list.see(year)
    table_frame=ttk.Frame(controls);table_frame.grid(row=0,column=2,sticky='nsew')
    table=ttk.Treeview(table_frame,columns=('application',),show='headings',selectmode='browse',height=5)
    table.heading('application',text='Application / ECU')
    table.column('application',width=pixels(window,360),minwidth=100,stretch=True)
    table.pack(fill='both',expand=True);touch_list(table,target)
    from .connection_ui import build_connection
    connection=build_connection(frame,read_toml(path).get('transport',{}) if path.exists() else {})
    connection.grid(row=3,column=0,sticky='ew',pady=(0,8))
    style.configure('Vertical.TScrollbar',width=pixels(window,48),arrowsize=pixels(window,48))
    visible=[]
    def label_choices(*_):
        import tkinter.font as tkfont
        font=tkfont.Font(window,font=('Segoe UI',12))
        width=max(100,table.winfo_width()-20)
        def fit(text):
            if font.measure(text)<=width:return text
            while text and font.measure(text+'…')>width:text=text[:-1]
            return text+'…'
        for i,a in enumerate(visible):
            if table.exists(str(i)):
                interpretation='WinALDL 1.10a' if a.standard.startswith('legacy_') else a.standard.upper()
                table.item(str(i),values=(fit(application_label(a))+'\n'+fit(a.ecu+' · '+interpretation),))
    engine_note=ttk.Label(frame,text='',wraplength=1000,font=('Segoe UI',11))
    engine_note.grid(row=4,column=0,sticky='ew',pady=(0,8))
    engine_note.bind('<Configure>',lambda event:engine_note.configure(wraplength=max(100,event.width)))
    def show_engine_note(*_):
        if table.selection():
            a=visible[int(table.selection()[0])]
            engine_note.configure(text=application_label(a)+'\n'+application_engine_note(a))
            from .wiring import connection_notice
            baud=read_toml(path).get('transport',{}).get('baudrate',4800) if path.exists() else 4800
            connection.set_wiring_notice(connection_notice(a,baud))
    table.bind('<<TreeviewSelect>>',show_engine_note)
    def open_notes():
        if not table.selection():return
        try:os.startfile(str(application_notes_file(visible[int(table.selection()[0])],path.parent)))
        except (OSError,UnicodeError) as exc:messagebox.showerror('Unable to open notes',str(exc),parent=window)
    notes_button=ttk.Button(frame,text='Open WinALDL application and bit notes',command=open_notes)
    notes_button.grid(row=5,column=0,sticky='w',pady=(4,8))
    def refresh(*_):
        nonlocal engine
        engines=sorted({a.engine for a in APPLICATIONS if a.year==year})
        if engine not in engines:engine=engines[0]
        if tuple(engine_list.get_children())!=tuple(engines):
            engine_list.delete(*engine_list.get_children())
            for value in engines:engine_list.insert('','end',iid=value,values=(value,))
        engine_list.selection_set(engine);engine_list.see(engine)
        visible[:]=[a for a in APPLICATIONS if a.year==year and a.engine==engine]
        table.delete(*table.get_children())
        for i,a in enumerate(visible):table.insert('', 'end',iid=str(i))
        label_choices()
        preferred=next((i for i,a in enumerate(visible) if a.description==current.get('application')),None)
        if preferred is None:preferred=next((i for i,a in enumerate(visible) if 'G2500' in a.description),0)
        if visible:table.selection_set(str(preferred));table.see(str(preferred))
        show_engine_note()
    def save():
        if not table.selection():return
        selected=visible[int(table.selection()[0])]
        try:
            save_selection(selected,path,transport=connection.values())
            if on_save:on_save(selected)
        except (OSError,ValueError) as exc:
            messagebox.showerror('Unable to apply configuration',str(exc),parent=window);return
        pulse.stop()
    buttons=ttk.Frame(frame);buttons.grid(row=6,column=0,sticky='ew',pady=(8,0))
    save_button=ttk.Button(buttons,text='Save and connect',command=save)
    save_button.pack(side='right',pady=4)
    pulse=SaveButtonPulse(save_button)
    def selected(view,kind):
        nonlocal year,engine
        if not view.selection():return
        value=view.selection()[0]
        if kind=='year' and value!=year:year=value;refresh()
        elif kind=='engine' and value!=engine:engine=value;refresh()
    year_list.bind('<<TreeviewSelect>>',lambda event:selected(year_list,'year'))
    engine_list.bind('<<TreeviewSelect>>',lambda event:selected(engine_list,'engine'))
    table.bind('<Configure>',label_choices)
    refresh()
    frame.year_list=year_list;frame.engine_list=engine_list;frame.ecu_list=table
    frame.save_button=save_button;frame.save_pulse=pulse
    frame.notes_button=notes_button
    frame.connection=connection
    return frame

def choose_vehicle(parent,path=None):
    import tkinter as tk
    window=tk.Toplevel(parent);window.title('ALDLai Config - vehicle and ECU')
    window.geometry('900x760');window.minsize(760,600)
    result=[]
    def selected(application):result.append(application);window.destroy()
    build_chooser(window,path,on_save=selected)
    if parent.winfo_viewable():window.transient(parent)
    window.grab_set();parent.wait_window(window)
    return result[0] if result else None
