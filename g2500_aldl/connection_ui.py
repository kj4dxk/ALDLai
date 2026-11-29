"""Touch connection choices with background, read-only hot-plug inventory."""
import queue,threading
from .connections import available_ports

def inventory(stop,updates):
    while not stop.is_set():
        try:result=(available_ports(),'')
        except Exception as exc:result=((),f'Unable to list COM ports: {exc}')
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
    ports={};updating=False;timer=None
    controls=ttk.Frame(frame);controls.pack(fill='x')
    buttons={}
    def choose(value):
        nonlocal backend
        backend=value
        for key,button in buttons.items():button.configure(bg='#004080' if key==value else '#3b3b3b')
        tree.configure(selectmode='browse' if value=='com' else 'none')
        status.configure(text='FT232R direct USB · automatic reconnect · COM list shown below' if value!='com' else 'Tap your COM adapter · list refreshes automatically · automatic reconnect')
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
        if updating or backend!='com' or not tree.selection():return
        item=tree.selection()[0]
        if item in ports:selected.clear();selected.update(ports[item].settings())
    tree.bind('<KeyRelease>',picked)
    stop=threading.Event();updates=queue.Queue(maxsize=1)
    def render(items,error=''):
        nonlocal updating,ports
        updating=True
        try:
            ports={p.device:p for p in items}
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
            if not desired:desired['__empty__']=('—',error or 'No COM ports detected · plug in an adapter')
            for key in tree.get_children():
                if key not in desired:tree.delete(key)
            for position,(key,values) in enumerate(desired.items()):
                if tree.exists(key):tree.item(key,values=values)
                else:tree.insert('','end',iid=key,values=values)
                tree.move(key,'',position)
            if chosen and tree.exists(chosen) and tree.selection()!=(chosen,):tree.selection_set(chosen)
            if error:status.configure(text=error+' · retrying automatically')
            else:choose(backend)
        finally:updating=False
    def poll():
        nonlocal timer
        if stop.is_set():return
        try:items,error=updates.get_nowait();render(items,error)
        except queue.Empty:pass
        timer=frame.after(250,poll)
    def destroy(event):
        if event.widget is frame:
            stop.set()
            if timer is not None:frame.after_cancel(timer)
    frame.bind('<Destroy>',destroy,add='+')
    def values():
        if backend=='com' and not selected.get('com_port'):raise ValueError('Tap an available COM port before saving')
        return dict(backend=backend,**selected)
    frame.values=values;frame.port_list=tree;frame.backend_buttons=buttons;frame.render_inventory=render
    choose(backend);render(())
    threading.Thread(target=inventory,args=(stop,updates),daemon=True,name='COM inventory').start()
    poll()
    return frame
