"""Shared drawing helpers for the appendix figures (cards, chains, stack frames)."""
import sys, os, unicodedata
from xml.sax.saxutils import escape as esc

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
LANG = sys.argv[1] if len(sys.argv) > 1 else 'jp'
assert LANG in ('jp', 'en'), 'language must be jp or en'
OUT = os.path.join(ROOT, 'docs', 'images', 'diagrams', LANG)


def t(ja, en):
    return ja if LANG == 'jp' else en


FONT = "'Hiragino Sans','Hiragino Kaku Gothic ProN','Noto Sans JP','Yu Gothic',Meiryo,sans-serif"
MONO = "SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
COL = {
    'lvar': ('#f3eefb', '#805ad5'),
    'strlit': ('#fff5f7', '#d53f8c'),
    'expr': ('#fff1dc', '#dd8a2a'),
    'tok': ('#fffbea', '#b7791f'),
    'stack': ('#ebf8ff', '#3182ce'),
    'type': ('#e6fffa', '#319795'),
    'stmt': ('#eef3fb', '#4a6fa5'),
    'leaf': ('#f4f6f8', '#718096'),
}
SLOT_VAR = ('#eef3fb', '#4a6fa5')
SLOT_SYS = ('#f4f6f8', '#718096')
HH, RH = 22, 20     # card header / row height
CW = 150            # card width
GAP = 44            # gap between cards in a chain
SLOT_H = 28         # height of one 8-byte stack slot
SLOT_W = 120
MARGIN = 20
PTR = object()      # field value: a pointer whose arrow is drawn separately


def text_w(s, size, mono=False):
    w = 0
    for ch in s:
        if unicodedata.east_asian_width(ch) in ('W', 'F'):
            w += size
        else:
            w += size * (0.61 if mono else 0.58)
    return w


class Card:
    def __init__(self, x, y, title, fields, cls, w=CW, faded=False):
        self.x, self.y, self.title, self.fields, self.cls = x, y, title, fields, cls
        self.w, self.h, self.faded = w, HH + RH * len(fields), faded

    def row(self, name):
        i = [f for f, _ in self.fields].index(name)
        return self.y + HH + RH * i + RH / 2

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def right(self):
        return self.x + self.w

    @property
    def bottom(self):
        return self.y + self.h


class Fig:
    def __init__(self):
        self.body, self.links = [], []
        self.maxx = self.maxy = 0

    def grow(self, x, y):
        self.maxx, self.maxy = max(self.maxx, x), max(self.maxy, y)

    # ---- primitives
    def text(self, x, y, s, cls='cap', anchor='start', code=False):
        c = cls + (' code' if code else '')
        self.body.append(f'<text class="{c}" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" xml:space="preserve">{esc(s)}</text>')
        w = text_w(s, 12, code)
        self.grow(x + (w if anchor == 'start' else w / 2 if anchor == 'middle' else 0), y + 6)

    def dot(self, x, y, faded=False):
        op = ' opacity="0.35"' if faded else ''
        self.body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#4a5568"{op}/>')

    def path(self, d, faded=False, cls='ln'):
        op = ' opacity="0.35"' if faded else ''
        self.links.append(f'<path d="{d}" class="{cls}" marker-end="url(#a)"{op}/>')

    def arrow(self, x1, y1, x2, y2, faded=False):
        self.path(f'M{x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f}', faded)

    def card(self, c):
        fill, stroke = COL[c.cls]
        x, y, w = c.x, c.y, c.w
        b = self.body
        g = ' opacity="0.35"' if c.faded else ''
        b.append(f'<g{g}>')
        b.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{c.h}" rx="4" fill="#fff" stroke="{stroke}" stroke-width="1.5"/>')
        b.append(f'<path d="M{x:.1f},{y+HH} V{y+4} a4,4 0 0 1 4,-4 H{x+w-4:.1f} a4,4 0 0 1 4,4 V{y+HH} Z" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
        b.append(f'<text class="code b" x="{c.cx:.1f}" y="{y+15}" text-anchor="middle">{esc(c.title)}</text>')
        for i, (f, v) in enumerate(c.fields):
            ry = y + HH + RH * i
            if i:
                b.append(f'<line x1="{x:.1f}" y1="{ry}" x2="{x+w:.1f}" y2="{ry}" stroke="#e2e8f0"/>')
            b.append(f'<text class="code" x="{x+8:.1f}" y="{ry+14}">{esc(f)}</text>')
            if v is PTR:
                pass
            elif v == 'NULL':
                b.append(f'<text class="code dim" x="{x+w-8:.1f}" y="{ry+14}" text-anchor="end">NULL</text>')
            else:
                b.append(f'<text class="code val" x="{x+w-8:.1f}" y="{ry+14}" text-anchor="end">{esc(v)}</text>')
        b.append('</g>')
        self.grow(x + w, y + c.h)

    def label(self, x, y, name):
        """A static variable such as `locals`: a small box with a dot on its right."""
        w = text_w(name, 12, True) + 26
        self.body.append(f'<rect x="{x:.1f}" y="{y-11:.1f}" width="{w:.1f}" height="22" rx="3" fill="#fff" stroke="#a0aec0" stroke-width="1.2"/>')
        self.body.append(f'<text class="code" x="{x+7:.1f}" y="{y+4:.1f}">{esc(name)}</text>')
        self.dot(x + w - 8, y)
        self.grow(x + w, y + 11)
        return x + w - 8

    def frame(self, x, y, slots, rbp=True):
        """slots, top to bottom: (text, n8, kind, offset_label, note).
        kind: 'sys', 'var', 'free'. Returns the slot rectangles."""
        rects = []
        cy = y
        for text, n8, kind, off, note in slots:
            h = SLOT_H * n8
            if kind == 'free':
                self.body.append(f'<rect x="{x}" y="{cy}" width="{SLOT_W}" height="{h}" fill="#fff" stroke="#cbd5e0" stroke-width="1.5" stroke-dasharray="5 4"/>')
            else:
                fill, stroke = SLOT_VAR if kind == 'var' else SLOT_SYS
                self.body.append(f'<rect x="{x}" y="{cy}" width="{SLOT_W}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
            if text:
                self.text(x + SLOT_W / 2, cy + h / 2 + 4, text, 'cap', 'middle', code=kind != 'sys')
            if off:
                # the offset names the lowest address of the slot (its bottom 8 bytes)
                self.text(x - 8, cy + h - SLOT_H / 2 + 4, off, 'off', 'end', code=True)
            if note:
                self.text(x + SLOT_W + 10, cy + h / 2 + 4, note, 'note')
            rects.append((cy, h))
            cy += h
        if rbp:
            ry = y + SLOT_H / 2
            self.links.append(f'<path d="M{x+SLOT_W+44},{ry} L{x+SLOT_W+4},{ry}" class="ptr" marker-end="url(#o)"/>')
            self.text(x + SLOT_W + 48, ry + 4, '%rbp', 'ptrt', code=True)
        self.grow(x + SLOT_W, cy)
        return rects

    def code(self, x, y, lines):
        for j, c in enumerate(lines):
            self.text(x, y + 18 * j, c, 'src', code=True)
        return y + 18 * len(lines)

    def asm(self, x, y, lines, w=None):
        """A box of assembly text."""
        w = w or max(text_w(l, 12, True) for l in lines) + 24
        h = 18 * len(lines) + 12
        self.body.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="4" fill="#f7fafc" stroke="#a0aec0" stroke-width="1.2"/>')
        for j, l in enumerate(lines):
            self.text(x + 12, y + 20 + 18 * j, l, 'cap', code=True)
        self.grow(x + w, y + h)
        return w, h

    def listcell(self, x, y, last=True):
        """One NodeList cell [node|next]. Returns the node dot position."""
        b = self.body
        b.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="84" height="24" fill="#e3f4e8" stroke="#38a169" stroke-width="1.2"/>')
        b.append(f'<line x1="{x+42:.1f}" y1="{y:.1f}" x2="{x+42:.1f}" y2="{y+24:.1f}" stroke="#38a169" stroke-width="1.2"/>')
        b.append(f'<text class="code sm" x="{x+5:.1f}" y="{y+16:.1f}">node</text>')
        b.append(f'<text class="code sm" x="{x+47:.1f}" y="{y+16:.1f}">next</text>')
        if last:
            b.append(f'<line x1="{x+72:.1f}" y1="{y+20:.1f}" x2="{x+82:.1f}" y2="{y+4:.1f}" stroke="#a0aec0" stroke-width="1.2"/>')
        self.dot(x + 34, y + 12)
        self.grow(x + 84, y + 24)
        return x + 34, y + 12

    def strbox(self, x, y, s):
        """A string in memory: one small box per byte."""
        for i, ch in enumerate(s):
            self.body.append(f'<rect x="{x + 26 * i:.1f}" y="{y:.1f}" width="26" height="24" fill="#fff" stroke="#a0aec0" stroke-width="1.2"/>')
            self.text(x + 26 * i + 13, y + 16, ch, 'cap', 'middle', code=True)
        self.grow(x + 26 * len(s), y + 24)
        return x, y, 26 * len(s)

    # ---- composite
    def chain(self, x, y, head, items, faded=(), title='LVar', cls='lvar'):
        """Draw `head` -> LVar -> LVar -> ... -> NULL left to right.
        items: field lists without `next`. Returns the cards."""
        lx = x
        dot_x = self.label(lx, y + HH / 2, head)
        x0 = dot_x + 40
        cards = []
        for i, fields in enumerate(items):
            last = i == len(items) - 1
            fs = fields + [('next', 'NULL' if last else PTR)]
            c = Card(x0 + (CW + GAP) * i, y, title, fs, cls, faded=i in faded)
            cards.append(c)
        if cards:
            self.arrow(dot_x, y + HH / 2, cards[0].x - 1, y + HH / 2)
        else:
            self.text(dot_x + 10, y + HH / 2 + 4, 'NULL', 'dim', code=True)
        for i, c in enumerate(cards):
            self.card(c)
            if i < len(cards) - 1:
                ny = c.row('next')
                self.dot(c.right - 10, ny, c.faded)
                self.arrow(c.right - 10, ny, cards[i + 1].x - 1, ny, c.faded)
        return cards


def write_svg(name, s):
    W, H = s.maxx + MARGIN, s.maxy + MARGIN
    body = '\n'.join('  ' + l for l in s.body + s.links)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" width="{W:.0f}" height="{H:.0f}" font-family="{FONT}" font-size="13" fill="#1a202c">
  <style>
    .code {{ font-family: {MONO}; font-size: 12px; }}
    .b {{ font-weight: bold; }}
    .src {{ font-size: 13px; }}
    .val {{ fill: #b86b14; }}
    .dim {{ fill: #a0aec0; }}
    .cap {{ font-size: 12px; fill: #2d3748; }}
    .sm {{ font-size: 10px; fill: #4a5568; }}
    .note {{ font-size: 11px; fill: #718096; }}
    .off {{ font-size: 12px; fill: #4a6fa5; }}
    .ptrt {{ font-size: 12px; fill: #b86b14; font-weight: bold; }}
    .ln {{ stroke: #4a5568; stroke-width: 1.3; fill: none; }}
    .ptr {{ stroke: #dd8a2a; stroke-width: 1.5; fill: none; }}
    .dash {{ stroke: #dd8a2a; stroke-width: 1.3; fill: none; stroke-dasharray: 4 3; }}
  </style>
  <defs>
    <marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#4a5568"/></marker>
    <marker id="o" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#dd8a2a"/></marker>
  </defs>
  <rect width="{W:.0f}" height="{H:.0f}" fill="#ffffff"/>
{body}
</svg>
'''
    with open(os.path.join(OUT, name), 'w', encoding='utf-8') as f:
        f.write(svg)



class Numbering:
    """fig-<letter>-1.svg, fig-<letter>-2.svg, ... in order of appearance."""
    def __init__(self, letter):
        self.letter, self.n = letter, 0

    def __call__(self):
        self.n += 1
        return f'fig-{self.letter}-{self.n}.svg'
