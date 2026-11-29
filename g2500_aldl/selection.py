"""First-run and Config vehicle chooser; selections live only in config.toml."""
import json,os,re,tempfile
from pathlib import Path
from .configuration import default_config_path,ensure_user_configuration,read_toml
from .vehicle_catalog import APPLICATIONS,application_notes

def selection_required(path=None):
    path=Path(path or default_config_path())
    if not path.exists():return True
    data=read_toml(path);s=data.get('selection',{})
    return s.get('location')!=str(path.resolve()) or not any(
        s.get('year')==a.year and s.get('engine')==a.engine and
        s.get('application')==a.description and s.get('data_standard')==a.standard for a in APPLICATIONS)

def save_selection(application,path=None):
    if application not in APPLICATIONS:raise ValueError('Unknown vehicle application')
    path=ensure_user_configuration(path)
    original=path.read_text(encoding='utf-8')
    # Preserve unrelated sections, comments, transport serial, and MQTT credentials.
    original=re.sub(r'(?ms)^\[selection\]\s*\n.*?(?=^\[|\Z)','',original)
    # An explicit ECU choice must not be replaced by the old two-profile guess.
    original=re.sub(r'(?m)^(\s*auto_profile\s*=\s*)(?:true|false)',r'\g<1>false',original)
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
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)
    return path

def build_chooser(parent,path=None,on_save=None,on_cancel=None,actions_parent=None):
    import tkinter as tk
    from tkinter import ttk,messagebox
    path=Path(path or default_config_path())
    current=read_toml(path).get('selection',{}) if path.exists() else {}
    window=parent
    style=ttk.Style(window);style.theme_use('clam')
    style.configure('TFrame',background='#202020')
    style.configure('TLabel',background='#202020',foreground='#ffffff')
    style.configure('TButton',background='#3b3b3b',foreground='#ffffff',padding=8)
    style.configure('TCombobox',fieldbackground='#2b2b2b',foreground='#ffffff')
    style.map('TCombobox',fieldbackground=[('readonly','#2b2b2b')],foreground=[('readonly','#ffffff')])
    style.configure('Treeview',background='#2b2b2b',fieldbackground='#2b2b2b',foreground='#ffffff',rowheight=25)
    style.configure('Treeview.Heading',background='#333333',foreground='#ffffff')
    style.map('Treeview',background=[('selected','#004080')],foreground=[('selected','#ffffff')])
    frame=ttk.Frame(window,padding=24);frame.pack(fill='both',expand=True)
    frame.columnconfigure(0,weight=1)
    frame.rowconfigure(3,weight=3,minsize=90);frame.rowconfigure(5,weight=2,minsize=70)
    ttk.Label(frame,text='Choose vehicle and data stream',font=('Segoe UI',15,'bold')).grid(row=0,column=0,sticky='w')
    ttk.Label(frame,text='Year and engine narrow the list. The website is incomplete; confirm the application and installed ECM/PROM.',wraplength=820).grid(row=1,column=0,sticky='ew',pady=(4,12))
    controls=ttk.Frame(frame);controls.grid(row=2,column=0,sticky='ew')
    year=tk.StringVar(value=current.get('year','1992'));engine=tk.StringVar(value=current.get('engine','5.7L'))
    for label,var in [('Year',year),('Engine size',engine)]:
        ttk.Label(controls,text=label).pack(side='left',padx=(0,8))
        combo=ttk.Combobox(controls,textvariable=var,state='readonly',width=16)
        combo.pack(side='left',padx=(0,20))
        if label=='Year':year_combo=combo
        else:engine_combo=combo
    year_combo['values']=sorted({a.year for a in APPLICATIONS})
    table_frame=ttk.Frame(frame);table_frame.grid(row=3,column=0,sticky='nsew',pady=12)
    table=ttk.Treeview(table_frame,columns=('application','ecu','stream'),show='headings',selectmode='browse',height=10)
    for name,title,width in [('application','Application',420),('ecu','ECM / WinALDL family',220),('stream','Interpretation',120)]:
        table.heading(name,text=title);table.column(name,width=width,minwidth=70)
    scroll=ttk.Scrollbar(table_frame,orient='vertical',command=table.yview)
    table.configure(yscrollcommand=scroll.set);table.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y')
    ttk.Label(frame,text='WinALDL website: application list and bit notes for the selected ECU').grid(row=4,column=0,sticky='w',pady=(0,4))
    notes_frame=ttk.Frame(frame);notes_frame.grid(row=5,column=0,sticky='nsew')
    notes=tk.Text(notes_frame,height=7,wrap='word',font=('Segoe UI',10),relief='flat',bg='#2b2b2b',fg='#ffffff',padx=12,pady=8)
    notes_scroll=ttk.Scrollbar(notes_frame,command=notes.yview)
    notes_scroll.pack(side='right',fill='y');notes.configure(yscrollcommand=notes_scroll.set)
    notes.pack(side='left',fill='both',expand=True)
    introduction=('WinALDL applicability reference: https://winaldl.joby.se/aldldata.htm\n\n'
        'The author says this is an incomplete list: different ECMs may share serial data, and one ECM can send different data in different applications. Confirm the installed ECM/PROM and application.\n\n'
        'TBI / PFI streams: ALDL pin E. Carburetor / CLCC streams: ALDL pin D. '
        'All entries here are the original 160-baud WinALDL families, using FT232R D2XX. '
        '“Not listed” provides manual access to every original ECU option.\n\n')
    link=ttk.Label(frame,text='Open WinALDL supported ECM types',foreground='#0080ff',cursor='hand2')
    link.grid(row=6,column=0,sticky='w',pady=6)
    link.bind('<Button-1>',lambda e:__import__('webbrowser').open('https://winaldl.joby.se/aldldata.htm'))
    visible=[]
    def show_notes(*_):
        selected=visible[int(table.selection()[0])] if table.selection() else None
        notes.configure(state='normal');notes.delete('1.0','end')
        notes.insert('1.0',('Selected application: '+selected.description+'\nECM / WinALDL family: '+selected.ecu+'\n\n'+application_notes(selected)+'\n\n' if selected else '')+introduction)
        notes.configure(state='disabled');notes.yview_moveto(0)
    def refresh(*_):
        engines=sorted({a.engine for a in APPLICATIONS if a.year==year.get()})
        engine_combo['values']=engines
        if engine.get() not in engines:engine.set(engines[0])
        visible[:]=[a for a in APPLICATIONS if a.year==year.get() and a.engine==engine.get()]
        table.delete(*table.get_children())
        for i,a in enumerate(visible):table.insert('', 'end',iid=str(i),values=(a.description,a.ecu,'WinALDL 1.10a' if a.standard.startswith('legacy_') else a.standard.upper()))
        preferred=next((i for i,a in enumerate(visible) if a.description==current.get('application')),None)
        if preferred is None:preferred=next((i for i,a in enumerate(visible) if 'G2500' in a.description),0)
        if visible:table.selection_set(str(preferred));table.see(str(preferred))
        show_notes()
    def save():
        if not table.selection():return
        selected=visible[int(table.selection()[0])]
        try:save_selection(selected,path)
        except (OSError,ValueError) as exc:
            messagebox.showerror('Unable to save configuration',str(exc),parent=window);return
        if on_save:on_save(selected)
    if actions_parent is None:
        buttons=ttk.Frame(frame);buttons.grid(row=7,column=0,sticky='ew',pady=(8,0))
    else:buttons=actions_parent
    ttk.Button(buttons,text='Save and connect',command=save).pack(side='top' if actions_parent else 'left',fill='x',pady=4)
    ttk.Button(buttons,text='Cancel',command=on_cancel or frame.destroy).pack(side='top' if actions_parent else 'left',fill='x',pady=4)
    year_combo.bind('<<ComboboxSelected>>',refresh);engine_combo.bind('<<ComboboxSelected>>',refresh)
    table.bind('<<TreeviewSelect>>',show_notes)
    refresh()
    return frame

def choose_vehicle(parent,path=None):
    import tkinter as tk
    window=tk.Toplevel(parent);window.title('ALDLai Config - vehicle and ECU')
    window.geometry('900x760');window.minsize(760,600)
    result=[]
    def selected(application):result.append(application);window.destroy()
    build_chooser(window,path,on_save=selected,on_cancel=window.destroy)
    if parent.winfo_viewable():window.transient(parent)
    window.grab_set();parent.wait_window(window)
    return result[0] if result else None
