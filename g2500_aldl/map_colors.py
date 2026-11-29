"""Weather-map palette copied from the Lovelace ALDL gauge segments."""
import math

PALETTE=('#2c7bb6','#00bcd4','#4caf50','#ffeb3b','#ff9800','#f44336','#9c27b0')
# Fixed display scales, not diagnostic limits; never change with incoming data.
SCALES={'BLM':(-25,25,'%'),'INT':(-25,25,'%'),'O2':(0,1,'V'),'Samples':(0,100,'samples')}


def contrast_text(background):
    channels=[int(background[i:i+2],16)/255 for i in (1,3,5)]
    linear=[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in channels]
    luminance=sum(c*w for c,w in zip(linear,(.2126,.7152,.0722)))
    return '#000000' if (luminance+.05)/.05 >= 1.05/(luminance+.05) else '#ffffff'


def cell_colors(metric,value,updating=False):
    if value is None or not math.isfinite(value):return '#050909','#39ff14'
    low,high,_=SCALES[metric]
    index=max(0,min(len(PALETTE)-1,int((value-low)/(high-low)*len(PALETTE))))
    background=PALETTE[index];foreground=contrast_text(background)
    return (foreground,background) if updating else (background,foreground)
