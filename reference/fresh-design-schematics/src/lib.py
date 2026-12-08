"""Tiny helpers: place everything at explicit coordinates so the drawing reads like a hand-drawn schematic."""
import schemdraw, schemdraw.elements as elm

schemdraw.config(fontsize=10.5, unit=2.0, lw=1.4)

NET_COLOR = '#1f5fa8'
NOTE_COLOR = '#8a4b00'


class Sheet:
    def __init__(self, title):
        self.d = schemdraw.Drawing(show=False)
        self.title = title

    def add(self, e):
        return self.d.add(e)

    # wires -------------------------------------------------------------
    def wire(self, *pts):
        for a, b in zip(pts, pts[1:]):
            self.add(elm.Line().at(a).to(b))

    def dot(self, p):
        self.add(elm.Dot().at(p))

    def gnd(self, p, down=0.0):
        if down:
            self.wire(p, (p[0], p[1] - down))
            p = (p[0], p[1] - down)
        self.add(elm.Ground().at(p))

    def port(self, p, text, side='right'):
        """Off-sheet connector: open circle plus text."""
        self.add(elm.Dot(open=True).at(p))
        self.add(elm.Label().at(p).label(text, loc=side, color=NET_COLOR, ofst=0.15))

    def net(self, p, text, loc='top', ofst=0.12):
        self.add(elm.Label().at(p).label(text, loc=loc, color=NET_COLOR, ofst=ofst))

    def note(self, p, text, halign='left'):
        self.add(elm.Label().at(p).label(text, color=NOTE_COLOR, fontsize=9.5, halign=halign, valign='top'))

    # two-terminal parts --------------------------------------------------
    def _two(self, cls, a, b, label, loc, **kw):
        e = cls(**kw).at(a).to(b)
        if label:
            e.label(label, loc=loc)
        return self.add(e)

    def R(self, a, b, label, loc='top'):
        return self._two(elm.Resistor, a, b, label, loc)

    def C(self, a, b, label, loc='top'):
        return self._two(elm.Capacitor, a, b, label, loc)

    def L(self, a, b, label, loc='top'):
        return self._two(elm.Inductor2, a, b, label, loc)

    def F(self, a, b, label, loc='top'):
        return self._two(elm.Fuse, a, b, label, loc)

    def D(self, a, b, label, loc='top'):
        """Anode at a, cathode at b."""
        return self._two(elm.Diode, a, b, label, loc)

    def Z(self, a, b, label, loc='top'):
        return self._two(elm.Zener, a, b, label, loc)

    def LED(self, a, b, label, loc='top'):
        return self._two(elm.LED, a, b, label, loc)

    # FETs: give the point of one terminal; returns element with source/drain/gate ------------
    def pfet_h(self, src, drain_left, label, gate_down=True):
        """Horizontal P-FET. drain_left: drain on the left of source."""
        if drain_left:
            e = elm.PFet(bulk=True).theta(-90).at(src)
            if not gate_down:
                e.reverse()
        else:
            e = elm.PFet(bulk=True).theta(90).at(src)
            if gate_down:
                e.reverse()
        e.label(label, loc='top', ofst=(0, 0.35))
        return self.add(e)

    def nfet_v(self, drain, label, gate_left=True):
        e = elm.NFet(bulk=True).theta(0).at(drain)
        if gate_left:
            e.reverse()
        e.label(label, loc='bottom' if gate_left else 'top', ofst=0.2)
        return self.add(e)

    def ic(self, pins, size, label, at, anchor, lab_loc='bottom', ps=0.7):
        e = elm.Ic(pins=[elm.IcPin(name=n, pin=str(p), side=s, slot=sl) for n, p, s, sl in pins],
                   size=size, pinspacing=ps, edgepadW=0.4)
        if label:
            e.label(label, loc=lab_loc, ofst=0.5)
        e.theta(0).anchor(anchor).at(at)
        return self.add(e)

    def text(self, p, txt, halign='center', size=10.5):
        self.add(elm.Label().at(p).label(txt, fontsize=size, halign=halign))

    def save(self, path):
        self.add(elm.Label().at(self.title_at).label(self.title, fontsize=14, halign='left'))
        self.d.save(path)


def box(s, x0, y0, w, h, title, pins, stub=1.0):
    """Hand-placed IC box. (x0, y0) = top-left. pins: name -> (side, offset_from_top_or_left, pin_no).
    Returns dict name -> stub end point."""
    x1, y1 = x0 + w, y0 - h
    s.wire((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))
    s.add(elm.Label().at((x0 + w / 2, y0 - h / 2)).label(title, fontsize=11))
    out = {}
    for name, (side, off, no) in pins.items():
        if side == 'left':
            p, e, ha, tp, np_ = (x0, y0 - off), (x0 - stub, y0 - off), 'left', (x0 + 0.15, y0 - off), (x0 - 0.45, y0 - off + 0.25)
        elif side == 'right':
            p, e, ha, tp, np_ = (x1, y0 - off), (x1 + stub, y0 - off), 'right', (x1 - 0.15, y0 - off), (x1 + 0.45, y0 - off + 0.25)
        elif side == 'top':
            p, e, ha, tp, np_ = (x0 + off, y0), (x0 + off, y0 + stub), 'center', (x0 + off, y0 - 0.35), (x0 + off + 0.3, y0 + 0.45)
        else:
            p, e, ha, tp, np_ = (x0 + off, y1), (x0 + off, y1 - stub), 'center', (x0 + off, y1 + 0.35), (x0 + off + 0.3, y1 - 0.45)
        s.wire(p, e)
        s.add(elm.Label().at(tp).label(name, fontsize=9.5, halign=ha))
        s.add(elm.Label().at(np_).label(str(no), fontsize=8, color='#777'))
        out[name] = e
    return out
