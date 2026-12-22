"""Rebuild the three tiny original thread-combat Foley cues (Python stdlib)."""
import array
import math
import random
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "assets" / "audio" / "thread"
RATE = 24000
TAU = math.tau


def make(name, length, peak, mode):
    rng = random.Random(103 + mode)
    data = []
    previous = 0.0
    for i in range(round(length * RATE)):
        t = i / RATE
        raw = rng.uniform(-1.0, 1.0)
        grain = raw - previous
        previous += 0.26 * (raw - previous)
        if mode == 0:  # single plucked wire, short soft attack
            v = 0.40 * math.sin(TAU * (820*t + 10*(1-math.exp(-34*t)))) * math.exp(-64*t)
            v += 0.28 * math.sin(TAU * 1385 * t) * math.exp(-112*t) + 0.23*grain*math.exp(-175*t)
        elif mode == 1:  # a wooden loom beater with a warmer thread overtone
            v = 0.72*math.sin(TAU*(108*t + 1.5*(1-math.exp(-44*t))))*math.exp(-29*t)
            v += (0.32*grain + 0.24*math.sin(TAU*638*t))*math.exp(-58*t)
        else:  # three short snaps, a pitched descending spool; not a louder hit
            v = 0.38 * math.sin(TAU*(290*t + 5*(1-math.exp(-33*t))))*math.exp(-20*t)
            for j, onset in enumerate((0.012, 0.047, 0.087)):
                s = t-onset
                if s >= 0:
                    v += (0.29*grain + 0.32*math.sin(TAU*(1300-j*210)*s))*math.exp(-70*s)*min(1,s*1400)
        v *= min(1,t/.0015) * min(1,(length-t)/.010)
        data.append(v)
    gain = peak / max(map(abs,data))
    samples = array.array("h",(round(max(-1,min(1,x*gain))*32767) for x in data))
    import sys
    if sys.byteorder != "little":
        samples.byteswap()
    with wave.open(str(ROOT / name), "wb") as out:
        out.setparams((1,2,RATE,0,"NONE","not compressed"))
        out.writeframes(samples.tobytes())


if __name__ == "__main__":
    make("hit_stitch.wav", .12, .53, 0)
    make("hit_weft.wav", .20, .66, 1)
    make("hit_unravel.wav", .28, .68, 2)
