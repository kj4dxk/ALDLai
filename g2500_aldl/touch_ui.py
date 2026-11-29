"""DPI-aware touch targets and direct-tap, drag-to-scroll choice lists."""
def pixels(widget,value):
    return round(value*max(1.0,float(widget.winfo_fpixels('1i'))/96))

def touch_list(tree,row_height):
    """Select on release; swiping scrolls without changing the selection."""
    state={}
    def press(event):
        if tree.identify_region(event.x,event.y) in ('heading','separator'):return
        state.update(y=event.y,view=tree.yview()[0],drag=False)
        return 'break'
    def move(event):
        if not state:return
        delta=state['y']-event.y
        if abs(delta)>pixels(tree,8):state['drag']=True
        if state['drag']:
            count=max(1,len(tree.get_children()))
            tree.yview_moveto(state['view']+delta/(count*row_height))
        return 'break'
    def release(event):
        if not state:return
        if not state['drag']:
            item=tree.identify_row(event.y)
            if item:tree.selection_set(item);tree.focus(item)
        state.clear()
        return 'break'
    tree.bind('<ButtonPress-1>',press)
    tree.bind('<B1-Motion>',move)
    tree.bind('<ButtonRelease-1>',release)

def touch_text(text):
    """Read-only text can be panned by a finger without selecting text."""
    state={}
    def press(event):
        state.update(x=event.x,y=event.y)
        text.scan_mark(event.x,event.y)
        return 'break'
    def move(event):
        if state:
            # Tk scan multiplies motion by ten; compensate for finger panning.
            text.scan_dragto(state['x'],state['y']+(event.y-state['y'])//10)
        return 'break'
    text.bind('<ButtonPress-1>',press)
    text.bind('<B1-Motion>',move)
