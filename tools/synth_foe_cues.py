"""Build the original short dry monster cues. PCM only, no library samples."""
from pathlib import Path
import math, random, struct, wave
BASE = Path(__file__).resolve().parents[1] / 'assets' / 'audio' / 'thread'
SPECS = {
 'foe_chime': (.19, 685, 520, 'bell'), 'foe_draw': (.17, 156, 249, 'cord'),
 'foe_rush': (.21, 430, 104, 'air'), 'foe_vault': (.22, 226, 92, 'drum'),
 'foe_weight': (.30, 137, 49, 'drum'), 'foe_weave': (.31, 480, 214, 'bell'),
 'foe_ground': (.23, 195, 58, 'stone'), 'foe_arc': (.18, 369, 153, 'cord'),
}
def render(name, spec):
    duration, start, end, material = spec
    sr, rng = 22050, random.Random(name)
    count, phase, lp = round(sr * duration), 0.0, 0.0
    pcm = []
    for i in range(count):
        t, u = i/sr, i/count
        phase += math.tau * (end + (start-end)*(1-u)**2) / sr
        lp = 0.83*lp + 0.17*rng.uniform(-1,1)
        fall = (1-u)**(2.8 if material=='bell' else 1.8)
        env = min(1,t/.007) * min(1,(duration-t)/.017) * fall
        base = math.sin(phase)
        if material=='bell': val = .57*base + .26*math.sin(phase*2.72)*math.exp(-t*7) + .11*math.sin(phase*4.14)
        elif material=='cord': val = .49*base + .25*math.sin(phase*2.01) + lp*.41
        elif material=='stone': val = .58*base + lp*1.1 + .09*math.sin(phase*3.6)
        elif material=='air': val = lp*1.65 + .21*base
        else: val = .7*base + .17*math.sin(phase*1.63) + lp*.4
        pcm.append(round(18000*max(-1,min(1,val*env))))
    return sr,pcm
def write(path,sr,pcm):
    with wave.open(str(path),'wb') as w:
        w.setparams((1,2,sr,len(pcm),'NONE','not compressed'))
        w.writeframes(struct.pack('<%dh'%len(pcm), *pcm))
if __name__=='__main__':
    for name,s in SPECS.items(): write(BASE/(name+'.wav'),*render(name,s))
