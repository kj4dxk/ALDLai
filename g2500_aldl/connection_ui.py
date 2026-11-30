"""Touch connection choices with background, read-only hot-plug inventory."""
import queue,threading
from .connections import available_ports
from .ftdi import D2XXAPI

def inventory(stop,updates):
    while not stop.is_set():
        try:ports,error=available_ports(),''
        except Exception as exc:ports,error=(),f'Unable to list COM ports: {exc}'
        try:devices,usb_error=tuple(D2XXAPI().list_devices()),''
        except Exception as exc:devices,usb_error=(),f'Unable to list FT232R USB devices: {exc}'
        result=(ports,error,devices,usb_error)
        # Keep only the newest inventory, including while Config is hidden.
        try:updates.get_nowait()
        except queue.Empty:pass
        updates.put(result)
        stop.wait(1)

def build_connection(parent,saved):
    import tkinter as tk
    from tkinter import ttk
    from .touch_ui import pixels,touch_list
    frame=ttk.Frame(parent)
    backend=saved.get('backend','ft232r_d2xx')
    selected={key:value for key,value in saved.items() if key.startswith('com_')}
    usb_serial=saved.get('serial_number','auto')
    ports={};usb_devices={};updating=False;timer=None;port_error='';usb_error='';usb_identity_hidden=False
    controls=ttk.Frame(frame);controls.pack(fill='x')
    buttons={}
    def choose(value):
        nonlocal backend
        backend=value
        for key,button in buttons.items():button.configure(bg='#004080' if key==value else '#3b3b3b')
        tree.configure(selectmode='browse')
        tree.heading('port',text='COM port' if value=='com' else 'USB serial')
        tree.column('port',width=pixels(frame,100 if value=='com' else 150))
        status.configure(text=(usb_error or f'FT232R direct USB · selected: {usb_serial} · tap a cable to replace · automatic reconnect') if value!='com' else (port_error or 'Tap your COM adapter · list refreshes automatically · automatic reconnect'))
        render_tree()
    for key,label in [('ft232r_d2xx','FT232R direct USB'),('com','Windows COM port')]:
        button=tk.Button(controls,text=label,command=lambda key=key:choose(key),fg='#ffffff',
            activebackground='#004080',activeforeground='#ffffff',relief='flat',font=('Segoe UI',12),
            height=2,padx=12)
        button.pack(side='left',fill='x',expand=True,padx=(0,8));buttons[key]=button
    status=ttk.Label(frame,text='',font=('Segoe UI',10),wraplength=850);status.pack(fill='x',pady=4)
    area=ttk.Frame(frame);area.pack(fill='both',expand=True)
    tree=ttk.Treeview(area,columns=('port','description'),show='headings',height=2,selectmode='browse')
    tree.heading('port',text='COM port');tree.heading('description',text='Adapter / availability')
    tree.column('port',width=pixels(frame,100),stretch=False);tree.column('description',width=300)
    scroll=ttk.Scrollbar(area,command=tree.yview);scroll.pack(side='right',fill='y')
    tree.configure(yscrollcommand=scroll.set);tree.pack(fill='both',expand=True)
    touch_list(tree,pixels(frame,48),on_select=lambda:picked())
    def picked(event=None):
        nonlocal usb_serial
        if updating or not tree.selection():return
        item=tree.selection()[0]
        if backend=='com':
            if item in ports:selected.clear();selected.update(ports[item].settings())
        elif item in usb_devices:usb_serial=usb_devices[item].serial_number;choose(backend)
        elif item=='__auto__':usb_serial='auto';choose(backend)
    tree.bind('<KeyRelease>',picked)
    stop=threading.Event();updates=queue.Queue(maxsize=1)
    def render_tree():
        nonlocal updating
        updating=True
        try:
            items=tuple(ports.values())
            chosen=selected.get('com_port','')
            # Follow the saved physical USB adapter across a COM-number change.
            serial=selected.get('com_serial')
            if serial:
                matches=[p for p in items if p.serial==serial and p.vid==selected.get('com_vid') and p.pid==selected.get('com_pid') and (not selected.get('com_interface') or p.interface==selected['com_interface'])]
                if len(matches)==1:selected.update(matches[0].settings());chosen=matches[0].device
            desired={p.device:(p.device,p.description+' · '+(p.serial or 'available')) for p in items}
            if chosen in ports and serial and ports[chosen].serial!=serial:
                desired[chosen]=(chosen,'Different adapter · selected USB adapter disconnected; tap to replace')
            if chosen and chosen not in desired:desired[chosen]=(chosen,'Selected adapter disconnected · will reconnect when available')
            if not desired:desired['__empty__']=('—',port_error or 'No COM ports detected · plug in an adapter')
            if backend!='com':
                chosen='__auto__' if usb_serial=='auto' else 'usb:'+usb_serial
                desired={'__auto__':('Auto','Use exactly one FT232R; pin its identity for this run')}
                desired.update({key:(d.serial_number,d.description+(' · busy' if d.opened else ' · available')) for key,d in usb_devices.items()})
                if chosen not in desired:desired[chosen]=(usb_serial,'Identity hidden while FTDI is open · selected serial retained' if usb_identity_hidden else 'Selected cable missing · tap the plugged-in cable to replace')
            for key in tree.get_children():
                if key not in desired:tree.delete(key)
            for position,(key,values) in enumerate(desired.items()):
                if tree.exists(key):tree.item(key,values=values)
                else:tree.insert('','end',iid=key,values=values)
                tree.move(key,'',position)
            if chosen and tree.exists(chosen) and tree.selection()!=(chosen,):tree.selection_set(chosen)
        finally:updating=False
    def render(items,error='',devices=(),device_error=''):
        nonlocal ports,usb_devices,port_error,usb_error,usb_identity_hidden
        ports={p.device:p for p in items};port_error=error;usb_error=device_error
        usb_identity_hidden=any(d.opened and not d.serial_number for d in devices)
        usb_devices={'usb:'+d.serial_number:d for d in devices if d.device_type==5 and d.serial_number}
        choose(backend)
    def poll():
        nonlocal timer
        if stop.is_set():return
        try:render(*updates.get_nowait())
        except queue.Empty:pass
        timer=frame.after(250,poll)
    def destroy(event):
        if event.widget is frame:
            stop.set()
            if timer is not None:frame.after_cancel(timer)
    frame.bind('<Destroy>',destroy,add='+')
    def values():
        if backend=='com' and not selected.get('com_port'):raise ValueError('Tap an available COM port before saving')
        return dict(backend=backend,serial_number=usb_serial,**selected)
    frame.values=values;frame.port_list=tree;frame.backend_buttons=buttons;frame.render_inventory=render
    choose(backend);render(())
    threading.Thread(target=inventory,args=(stop,updates),daemon=True,name='COM inventory').start()
    poll()
    return frame
