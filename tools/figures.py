# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
"""Rebuild the animated README figures and their static alternatives from the public data."""
from functools import lru_cache
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from hemisphere import canonicalize
from physics import model

OUT = ROOT / "media"
W, H = 960, 440
PAPER, INK, SOFT, RULE = "#fbf7ee", "#192f37", "#47616a", "#ccd7d0"
TEAL, RUST, PALE, WHITE = "#006c68", "#a24826", "#e4ece4", "#ffffff"
DARK, MINT, HAZE = "#102b36", "#91e2c6", "#afc8ca"


def receipt(name):
    return json.loads((ROOT / "evidence" / f"{name}.json").read_text(encoding="utf-8-sig"))


@lru_cache(maxsize=None)
def font(size, style="body"):
    options = {
        "body": ("DejaVuSans.ttf", "C:/Windows/Fonts/segoeui.ttf"),
        "bold": ("DejaVuSans-Bold.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
        "title": ("DejaVuSerif.ttf", "C:/Windows/Fonts/georgia.ttf"),
        "mono": ("DejaVuSansMono.ttf", "C:/Windows/Fonts/consola.ttf"),
    }
    for candidate in options[style]:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def label(d, xy, s, size=17, color=INK, style="body", anchor=None):
    d.text(xy, str(s), font=font(size, style), fill=color, anchor=anchor)


def page(section, title, caption):
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    label(d, (38, 17), section.upper(), 14, TEAL, "bold")
    label(d, (37, 45), title, 34, INK, "title")
    label(d, (39, 99), caption, 17, SOFT)
    d.line((38, 138, W - 38, 138), fill=RULE, width=2)
    d.line((38, 384, W - 38, 384), fill=RULE, width=2)
    label(d, (38, 402), "Francisco Angulo de Lafuente  ·  ORCID 0009-0001-1634-7063", 14, SOFT)
    label(d, (W - 38, 410), "FRAN QUANTUM LAB", 13, TEAL, "bold", anchor="rm")
    return im, d


def ring(d, p, radius, fill, edge=None):
    x, y = p
    d.ellipse((x-radius, y-radius, x+radius, y+radius), fill=fill, outline=edge)


def lattice(d, coords, edges, population, center, scale, dark=False):
    projected = [(center[0]+scale*(x-.77*y), center[1]+scale*(.40*x+.43*y-1.10*z))
                 for x, y, z in (np.asarray(coords, dtype=float)-1)]
    for a, b in edges:
        d.line((projected[a], projected[b]), fill="#497179" if dark else "#a5bbb6", width=2)
    for i in np.argsort([x-y+z for x,y,z in coords]):
        v = float(population[i])
        r = 3 + 17 * math.sqrt(max(0, v))
        ring(d, projected[i], r, (MINT if dark else RUST) if v > .015 else ("#90aaa9" if dark else TEAL))


class Plates:
    def __init__(self):
        self.shared, self.gauge = receipt("shared"), receipt("hemisphere")
        self.graph = receipt("dqi-canvas")
        self.words = np.load(ROOT / "data/angle_words.npz")["angle_words"].astype(np.uint64)
        tree = json.loads((ROOT / "data/tree-edges.json").read_text())
        self.folded, _ = canonicalize(self.words, tree)
        _, self.walk = model()
        self.p = np.asarray(self.walk["probabilities"])

    def cover(self, t):
        im = Image.new("RGB", (W, H), DARK)
        d = ImageDraw.Draw(im)
        label(d, (45, 37), "VERIFIABLE QUANTUM CIRCUIT COMPILATION", 16, MINT, "bold")
        label(d, (42, 105), "Fran Quantum Lab", 52, WHITE, "title")
        label(d, (46, 206), "Reversible chemistry and DQI circuits", 23, WHITE)
        label(d, (46, 247), "Blender  /  NeuroChip Twin V2", 18, HAZE)
        lattice(d, self.walk["coordinates"], self.walk["edges"], self.p[round(120*t)], (744, 182), 69, True)
        label(d, (744, 344), "27-site numerical quantum walk", 16, HAZE, anchor="mm")
        d.line((45, 372, 915, 372), fill="#45636b", width=2)
        label(d, (45, 391), "Francisco Angulo de Lafuente  ·  ORCID 0009-0001-1634-7063", 15, HAZE)
        return im

    def xor(self, t):
        im, d = page("Reversible chemistry", "What an angle loader must preserve",
                     "One seven-bit lane from a five-word group. Each frame uses an actual table entry.")
        address = (0, 76, 222, 700, 1218)[min(4, int(t*5))]
        col = 5
        delta = int(self.words[address, col] ^ self.words[address, 0])
        target = 85
        label(d, (45, 159), f"Address {address:,}   ·   loader 1   ·   lane 0", 18, TEAL, "bold")
        for i, (name, value) in enumerate((("Incoming target", target), ("Lookup difference", delta), ("Returned target", target ^ delta))):
            x = 45 + i * 307
            label(d, (x, 218), name, 18)
            for b in range(7):
                active = (value >> (6-b)) & 1
                left = x + b*34
                d.rounded_rectangle((left, 260, left+28, 301), radius=4, fill=TEAL if active else PALE)
                label(d, (left+14, 280), active, 18, WHITE if active else INK, "mono", "mm")
        label(d, (46, 335), "Output = incoming target XOR lookup difference. The address and phase are preserved.", 17, SOFT)
        return im

    def twin(self, t):
        im, d = page("NeuroChip Twin V2", "Which layout should the compiler measure next?",
                     "Confirmation loader 13. Only the four queried layouts are revealed to the policy.")
        row = self.shared["rows"][13]
        probes = row["probes"]
        end = min(4, 1 + int(t*4))
        for k, idx in enumerate(probes):
            x = 46 + k*224
            d.rounded_rectangle((x, 186, x+196, 294), 10, fill=PALE if k < end else PAPER, outline=RULE, width=2)
            label(d, (x+13, 201), f"Query {k+1}", 15, SOFT)
            if k < end:
                label(d, (x+13, 229), f"Layout {idx}", 21, INK, "bold")
                label(d, (x+13, 263), f"{self.shared['matrix'][13][idx]} Toffoli", 17, TEAL)
        label(d, (46, 332), f"Best measured so far   {min(self.shared['matrix'][13][i] for i in probes[:end])} Toffoli", 21, RUST, "bold")
        return im

    def dqi(self, t):
        im, d = page("DQI / Blender Boolean node graph", "A four-product inverse inside the phase circuit",
                     "The three-bit field uses x³ + x + 1. The selector enables the inverse, with zero mapped to zero.")
        entry = min(15, int(t*16))
        state = entry
        label(d, (46, 166), f"Input {entry & 7}     Selector {entry >> 3}", 22, TEAL, "bold")
        for j, (left, right) in enumerate(self.graph["gates"]):
            a, b = (left & state).bit_count()%2, (right & state).bit_count()%2
            value = a & b
            state |= value << (4+j)
            x = 46 + j*172
            d.rounded_rectangle((x, 223, x+146, 282), radius=8, fill=TEAL if value else PALE)
            label(d, (x+73, 253), f"{a} AND {b} = {value}", 17, WHITE if value else INK, "mono", "mm")
        label(d, (747, 232), f"Result  {self.graph['truth'][entry]}", 24, RUST, "bold")
        label(d, (46, 333), "Native field-point operation   98 → 89 → 78 Toffoli equivalents across three designs", 18, SOFT)
        return im

    def walk_plot(self, t):
        im, d = page("QBOX / numerical physics", "One excitation crosses a cubic lattice",
                     "Edge hopping strength J is uniform. Node size follows the square root of the local occupation.")
        k = round(120*t)
        lattice(d, self.walk["coordinates"], self.walk["edges"], self.p[k], (200, 262), 52)
        x0, x1, y0, y1 = 410, 897, 321, 187
        d.line((x0, y1, x0, y0, x1, y0), fill=SOFT, width=2)
        for site, color in [(0, TEAL), (-1, RUST)]:
            line = [(x0+(x1-x0)*j/120, y0+(y1-y0)*self.p[j,site]) for j in range(121)]
            d.line(line, fill=color, width=3)
            ring(d, line[k], 6, color)
        label(d, (406, 157), "Launch corner", 15, TEAL, "bold")
        label(d, (575, 157), "Opposite corner", 15, RUST, "bold")
        label(d, (390, y1), "1", 14, SOFT, anchor="mm")
        label(d, (390, y0), "0", 14, SOFT, anchor="mm")
        for j, value in enumerate((0, math.pi / math.sqrt(2), math.pi * math.sqrt(2))):
            x = x0 + j * (x1-x0)/2
            d.line((x,y0,x,y0+4), fill=SOFT)
            label(d,(x,y0+16),f"{value:.2f}",13,SOFT,anchor="mm")
        label(d, (650, 364), "Dimensionless time  Jt / hbar", 15, SOFT, anchor="mm")
        return im

    def optics(self, t):
        im, d = page("Optical models and readout", "A phase command redistributes output power",
                     "Ideal lossless Mach–Zehnder response. Neuro3D was checked on all 128 phase commands.")
        k = min(127, round(127*t))
        phi = 2*np.pi*k/128
        vals = [math.sin(phi/2)**2, math.cos(phi/2)**2]
        for points in [[(52,258),(130,258),(221,189),(345,258)],[(130,258),(221,327),(345,258)],[(345,258),(425,204)],[(345,258),(425,312)]]:
            d.line(points, fill=TEAL, width=4)
        for x in [130,345]:
            ring(d, (x,258), 9, RUST)
        label(d, (72, 352), f"Phase command  {k} / 128 turn", 16, SOFT)
        for j,(name,color) in enumerate([("Port A",TEAL),("Port B",RUST)]):
            y=191+94*j
            label(d,(490,y),f"{name}   {vals[j]:.3f}",17,INK,"bold")
            d.rounded_rectangle((490,y+34,875,y+52),8,fill=PALE)
            width=int(385*vals[j])
            if width>1:
                d.rounded_rectangle((490,y+34,490+width,y+52),min(8,width//2),fill=color)
        return im

    def gauge_plot(self, t):
        im, d = page("Givens-tree experiment", "Clearing a sign bit can raise the gate count",
                     "A backward pass moves signs along tree edges. Each orbital projector is preserved.")
        address = (0,76,222,700,1218)[min(4,int(t*5))]
        label(d,(45,165),f"Orbital row {address:,}  ·  first five rotation words",19,TEAL,"bold")
        for j,(title,words) in enumerate([("Original",self.words),("Canonical",self.folded)]):
            y=228+j*64
            label(d,(47,y),title,19,INK,"bold")
            for i,n in enumerate(words[address,:5]):
                label(d,(205+142*i,y),format(int(n),"07b"),20,TEAL if j else SOFT,"mono")
        label(d,(45,346),f"Same Twin compiler    {self.shared['mixed_twin']:,} → {self.gauge['mixed_twin']:,} Toffoli per pass",19,RUST,"bold")
        return im

    def validation(self, t):
        im,d=page("Paired evaluation","Where the chemistry improvement stops",
                  "All bars use the organizer’s chemistry cost. Lower values are better. Scale begins at zero.")
        items=[("Incumbent chemistry","incumbent-chemistry",TEAL),("Natural-basis lab control","control-metric",SOFT),
               ("Twin shared-basis","twin-metric",RUST)]
        for j,(name,key,color) in enumerate(items):
            v=receipt(key)["cost"]/1e6
            y=179+j*58
            label(d,(44,y),name,17,INK)
            d.rectangle((287,y+4,287+475,y+21),fill=PALE)
            if j <= min(2, int(3*t)):
                d.rectangle((287,y+4,287+int(v/400*475),y+21),fill=color)
                label(d,(781,y),f"{v:.2f} M",18,color,"bold")
        label(d,(44,347),"Official public portfolio score   33.63194     ·     Research target   50",19,TEAL,"bold")
        return im


if __name__ == "__main__":
    dataset=Plates()
    figures=[("cover",dataset.cover),("angle-xor",dataset.xor),("twin-search",dataset.twin),
             ("dqi-canvas",dataset.dqi),("quantum-walk",dataset.walk_plot),("optics",dataset.optics),
             ("sign-gauge",dataset.gauge_plot),("evaluation",dataset.validation)]
    for name, make in figures:
        frames=[make(i/31) for i in range(32)]
        still=31 if name in ("evaluation","twin-search") else 16
        frames[still].save(OUT / f"{name}.png", optimize=True)
        frames[0].save(OUT/f"{name}.gif",save_all=True,append_images=frames[1:],loop=0,
                       duration=[145]*31+[850],disposal=1,optimize=True)
