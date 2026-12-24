"""Generate the struct Node figures for Appendix A (node cards with field arrows).

Usage: python3 tools/diagrams/gen_node_cards.py [jp|en]

Each node is drawn as a card: the kind on top, then only the fields it uses.
A dot on a pointer field is the start of the arrow to the child node.
A NodeList is drawn as a chain of [node|next] cells.
Writes fig-A-*.svg to docs/images/diagrams/<lang>/ (default: jp).
"""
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
LIST_FILL, LIST_STROKE = '#e3f4e8', '#38a169'   # NodeList cells
COL = {'stmt': ('#eef3fb', '#4a6fa5'), 'expr': ('#fff1dc', '#dd8a2a'), 'leaf': ('#f4f6f8', '#718096')}
HH, RH = 22, 20           # card header / row height
CELL_W, CELL_H = 84, 24   # NodeList cell
GAP_X, GAP_Y = 22, 44
MARGIN = 20


def text_w(s, size, mono=False):
    w = 0
    for ch in s:
        if unicodedata.east_asian_width(ch) in ('W', 'F'):
            w += size
        else:
            w += size * (0.61 if mono else 0.58)
    return w


# ---------------------------------------------------------------- tree spec
class N:
    """A node card. fields: list of (name, value).
    value: str (scalar), 'NULL', N (child node) or L (NodeList)."""
    def __init__(self, kind, cls, *fields):
        self.kind, self.cls, self.fields = 'NODE_' + kind, cls, list(fields)


class L:
    def __init__(self, *items):
        self.items = list(items)


def kids(n):
    return [v for _, v in n.fields if isinstance(v, (N, L))]


def card_w(n):
    w = text_w(n.kind, 12, True) + 24
    for f, v in n.fields:
        vs = v if isinstance(v, str) else ''
        w = max(w, text_w(f, 12, True) + text_w(vs, 12, True) + 36)
    return max(w, 112)


def card_h(n):
    return HH + RH * len(n.fields)


def measure(x):
    if isinstance(x, N):
        x.w, x.h = card_w(x), card_h(x)
        ks = kids(x)
        for k in ks:
            measure(k)
        span = sum(k.tw for k in ks) + GAP_X * (len(ks) - 1) if ks else 0
        x.tw = max(x.w, span)
    else:
        for it in x.items:
            measure(it)
        x.cols = [max(CELL_W, it.tw) for it in x.items]
        x.tw = sum(x.cols) + GAP_X * (len(x.cols) - 1)


def height(x):
    if isinstance(x, N):
        return x.h + max((GAP_Y + height(k) for k in kids(x)), default=0)
    return CELL_H + GAP_Y + max(height(it) for it in x.items)


def place(x, x0, y):
    if isinstance(x, N):
        ks = kids(x)
        span = sum(k.tw for k in ks) + GAP_X * (len(ks) - 1) if ks else 0
        x.cx, x.y = x0 + x.tw / 2, y
        cx = x0 + (x.tw - span) / 2
        for k in ks:
            place(k, cx, y + x.h + GAP_Y)
            cx += k.tw + GAP_X
    else:
        x.cells = []
        cx = x0
        for col, it in zip(x.cols, x.items):
            c = cx + col / 2
            x.cells.append(c - CELL_W / 2)
            place(it, c - it.tw / 2, y + CELL_H + GAP_Y)
            cx += col + GAP_X
        x.y = y
        x.cx = x.cells[0] + CELL_W / 2   # arrows into a list land on its first cell


# ---------------------------------------------------------------- drawing
class SVG:
    def __init__(self):
        self.body, self.links = [], []

    def dot(self, x, y):
        self.body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#4a5568"/>')

    def curve(self, x1, y1, ex, x2, y2):
        self.links.append(f'<path d="M{x1:.1f},{y1:.1f} C{ex:.1f},{y1:.1f} {x2:.1f},{y2-36:.1f} {x2:.1f},{y2-1:.1f}" class="ln" marker-end="url(#a)"/>')

    def straight(self, x1, y1, x2, y2):
        self.links.append(f'<path d="M{x1:.1f},{y1:.1f} L{x2-1:.1f},{y2:.1f}" class="ln" marker-end="url(#a)"/>')

    def node(self, n):
        fill, stroke = COL[n.cls]
        x, y, w = n.cx - n.w / 2, n.y, n.w
        b = self.body
        b.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{n.h}" rx="4" fill="#fff" stroke="{stroke}" stroke-width="1.5"/>')
        b.append(f'<path d="M{x:.1f},{y+HH} V{y+4} a4,4 0 0 1 4,-4 H{x+w-4:.1f} a4,4 0 0 1 4,4 V{y+HH} Z" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
        b.append(f'<text class="code b" x="{n.cx:.1f}" y="{y+15}" text-anchor="middle">{esc(n.kind)}</text>')
        for i, (f, v) in enumerate(n.fields):
            ry = y + HH + RH * i
            mid = ry + RH / 2
            if i:
                b.append(f'<line x1="{x:.1f}" y1="{ry}" x2="{x+w:.1f}" y2="{ry}" stroke="#e2e8f0"/>')
            b.append(f'<text class="code" x="{x+8:.1f}" y="{ry+14}">{esc(f)}</text>')
            if isinstance(v, (N, L)):
                tx = v.cx
                if v.cx < n.cx + 8:
                    px, ex = x, x - 30
                    if v.cx > n.cx - 8:            # child right below: land near its left end
                        tx = v.cx - v.w / 2 + 18 if isinstance(v, N) else v.cells[0] + 12
                else:
                    px, ex = x + w, x + w + 30
                self.dot(px, mid)
                self.curve(px, mid, ex, tx, v.y)
                self.draw(v)
            elif v == 'NULL':
                b.append(f'<text class="code dim" x="{x+w-8:.1f}" y="{ry+14}" text-anchor="end">NULL</text>')
            else:
                b.append(f'<text class="code val" x="{x+w-8:.1f}" y="{ry+14}" text-anchor="end">{esc(v)}</text>')

    def nlist(self, l):
        b = self.body
        y = l.y
        for i, (x, it) in enumerate(zip(l.cells, l.items)):
            last = i == len(l.items) - 1
            b.append(f'<rect x="{x:.1f}" y="{y}" width="{CELL_W}" height="{CELL_H}" fill="{LIST_FILL}" stroke="{LIST_STROKE}" stroke-width="1.2"/>')
            b.append(f'<line x1="{x+42:.1f}" y1="{y}" x2="{x+42:.1f}" y2="{y+CELL_H}" stroke="{LIST_STROKE}" stroke-width="1.2"/>')
            b.append(f'<text class="code sm" x="{x+5:.1f}" y="{y+16}">node</text>')
            b.append(f'<text class="code sm" x="{x+47:.1f}" y="{y+16}">next</text>')
            self.dot(x + 34, y + 12)
            self.curve(x + 34, y + 12, x + 34, it.cx, it.y)
            if last:
                b.append(f'<line x1="{x+72:.1f}" y1="{y+20}" x2="{x+82:.1f}" y2="{y+4}" stroke="#a0aec0" stroke-width="1.2"/>')
            else:
                self.dot(x + 76, y + 12)
                self.straight(x + 76, y + 12, l.cells[i + 1], y + 12)
            self.draw(it)

    def draw(self, x):
        (self.node if isinstance(x, N) else self.nlist)(x)


def figure(name, panels):
    """panels: list of (code_lines, root). Laid out left to right."""
    s = SVG()
    x0, hmax = MARGIN, 0
    for i, (code, root) in enumerate(panels):
        measure(root)
        cw = max(text_w(c, 13, True) for c in code)
        pw = max(cw, root.tw)
        if i:
            s.body.append(f'<line x1="{x0 - 20:.1f}" y1="{MARGIN}" x2="{x0 - 20:.1f}" y2="@H@" stroke="#e2e8f0" stroke-width="1"/>')
        for j, c in enumerate(code):
            s.body.append(f'<text class="code src" x="{x0 + (pw - cw) / 2:.1f}" y="{MARGIN + 14 + 18 * j}" xml:space="preserve">{esc(c)}</text>')
        ty = MARGIN + 18 * len(code) + 18
        place(root, x0 + (pw - root.tw) / 2, ty)
        s.draw(root)
        hmax = max(hmax, ty + height(root))
        x0 += pw + 40
    W, H = x0 - 40 + MARGIN, hmax + MARGIN
    write_svg(name, s, W, H)


def write_svg(name, s, W, H):
    body = '\n'.join('  ' + l for l in s.body + s.links).replace('@H@', f'{H - MARGIN}')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" width="{W:.0f}" height="{H:.0f}" font-family="{FONT}" font-size="13" fill="#1a202c">
  <style>
    .code {{ font-family: {MONO}; font-size: 12px; }}
    .b {{ font-weight: bold; }}
    .sm {{ font-size: 10px; fill: #4a5568; }}
    .src {{ font-size: 13px; }}
    .val {{ fill: #b86b14; }}
    .dim {{ fill: #a0aec0; }}
    .cap {{ font-size: 12px; fill: #2d3748; }}
    .note {{ font-size: 11px; fill: #718096; }}
    .ln {{ stroke: #4a5568; stroke-width: 1.3; fill: none; }}
  </style>
  <defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#4a5568"/></marker></defs>
  <rect width="{W:.0f}" height="{H:.0f}" fill="#ffffff"/>
{body}
</svg>
'''
    with open(os.path.join(OUT, name), 'w', encoding='utf-8') as f:
        f.write(svg)


def legend(name):
    """Colour key: the three kinds of node card, and one NodeList cell."""
    s = SVG()
    items = [N('IF', 'stmt'), N('BINARY', 'expr'), N('IDENT', 'leaf')]
    caps = [[t('文・関数', 'statement / function')],
            [t('子を持つ式', 'expression with children')],
            [t('葉（子を持たない）', 'leaf (no children)')]]
    x, y = MARGIN, MARGIN
    for n, cap in zip(items, caps):
        n.w, n.h = 150, HH
        n.cx, n.y = x + 75, y
        s.node(n)
        for j, c in enumerate(cap):
            s.body.append(f'<text class="cap" x="{x + 75}" y="{y + HH + 22 + 17 * j}" text-anchor="middle">{esc(c)}</text>')
        x += 150 + 30
    l = L()
    l.cells, l.items, l.y = [x + 60], [], y - 1
    cx = x + 60
    b = s.body
    b.append(f'<rect x="{cx}" y="{l.y}" width="{CELL_W}" height="{CELL_H}" fill="{LIST_FILL}" stroke="{LIST_STROKE}" stroke-width="1.2"/>')
    b.append(f'<line x1="{cx+42}" y1="{l.y}" x2="{cx+42}" y2="{l.y+CELL_H}" stroke="{LIST_STROKE}" stroke-width="1.2"/>')
    b.append(f'<text class="code sm" x="{cx+5}" y="{l.y+16}">node</text>')
    b.append(f'<text class="code sm" x="{cx+47}" y="{l.y+16}">next</text>')
    s.dot(cx + 34, l.y + 12)
    s.dot(cx + 76, l.y + 12)
    for j, c in enumerate([t('NodeList（Node ではない）', 'NodeList (not a Node)'),
                           t('node → ノード、next → 次の NodeList', 'node → a node, next → the next NodeList'),
                           t('next の斜線は NULL', 'a slash in next is NULL')]):
        cls = 'cap' if j == 0 else 'note'
        b.append(f'<text class="{cls}" x="{cx + 42}" y="{y + HH + 22 + 17 * j}" text-anchor="middle">{esc(c)}</text>')
    W = cx + 42 + 130 + MARGIN
    H = y + HH + 22 + 17 * 2 + MARGIN + 8
    write_svg(name, s, W, H)


_fig_no = 0


def next_name():
    global _fig_no
    _fig_no += 1
    return f'fig-A-{_fig_no}.svg'


legend(next_name())


# ---------------------------------------------------------------- helpers for the figures
def INT(v):   return N('INT_LIT', 'leaf', ('int_val', str(v)))
def ID(s):    return N('IDENT', 'leaf', ('name', f'"{s}"'))
def BIN(op, l, r): return N('BINARY', 'expr', ('op', f"'{op}'"), ('lhs', l), ('rhs', r))
def ASSIGN(l, r):  return N('ASSIGN', 'expr', ('lhs', l), ('rhs', r))
def EXPR(e):  return N('EXPR_STMT', 'stmt', ('expr', e))
def RET(e):   return N('RETURN', 'stmt', ('expr', e))
def BLOCK(*ss): return N('BLOCK', 'stmt', ('stmts', L(*ss)))


# ---------------------------------------------------------------- A.2 expressions
figure(next_name(), [
    (['42'], INT(42)),
    (['x'], ID('x')),
])
figure(next_name(), [
    (["'a'"], N('CHAR_LIT', 'leaf', ('int_val', '97'))),
    (['"hi"'], N('STRING_LIT', 'leaf', ('str_val', '"hi"'), ('str_len', '3'))),
])
figure(next_name(), [
    (['1 + 2'], BIN('+', INT(1), INT(2))),
])
figure(next_name(), [
    (['1 + 2 * 3'], BIN('+', INT(1), BIN('*', INT(2), INT(3)))),
    (['(1 + 2) * 3'], BIN('*', BIN('+', INT(1), INT(2)), INT(3))),
])
figure(next_name(), [
    (['-x'], N('UNARY', 'expr', ('op', "'-'"), ('operand', ID('x')))),
    (['&x'], N('UNARY', 'expr', ('op', "'&'"), ('operand', ID('x')))),
    (['*p'], N('UNARY', 'expr', ('op', "'*'"), ('operand', ID('p')))),
])
figure(next_name(), [
    (['x = 1'], ASSIGN(ID('x'), INT(1))),
    (['a[i]'], N('INDEX', 'expr', ('lhs', ID('a')), ('rhs', ID('i')))),
])
figure(next_name(), [
    (['f(1, x)'], N('CALL', 'expr', ('name', '"f"'), ('args', L(INT(1), ID('x'))))),
    (['f()'], N('CALL', 'expr', ('name', '"f"'), ('args', 'NULL'))),
])

# ---------------------------------------------------------------- A.3 statements
figure(next_name(), [
    (['x = 1;'], EXPR(ASSIGN(ID('x'), INT(1)))),
    (['return 42;'], RET(INT(42))),
    (['return;'], N('RETURN', 'stmt', ('expr', 'NULL'))),
])
figure(next_name(), [
    (['int x = 1;'], N('VAR_DECL', 'stmt', ('name', '"x"'), ('type', 'int'), ('expr', INT(1)))),
    (['int a[5];'], N('VAR_DECL', 'stmt', ('name', '"a"'), ('type', 'int[5]'), ('expr', 'NULL'))),
])
figure(next_name(), [
    (['{ x = 1; return x; }'], BLOCK(EXPR(ASSIGN(ID('x'), INT(1))), RET(ID('x')))),
    (['{ }'], N('BLOCK', 'stmt', ('stmts', 'NULL'))),
])
figure(next_name(), [
    (['if (x) return 1;'],
     N('IF', 'stmt', ('cond', ID('x')), ('then_body', RET(INT(1))), ('else_body', 'NULL'))),
    (['if (x) return 1;', 'else return 2;'],
     N('IF', 'stmt', ('cond', ID('x')), ('then_body', RET(INT(1))), ('else_body', RET(INT(2))))),
])
figure(next_name(), [
    (['while (n) n = n - 1;'],
     N('WHILE', 'stmt', ('cond', ID('n')), ('body', EXPR(ASSIGN(ID('n'), BIN('-', ID('n'), INT(1))))))),
])

# ---------------------------------------------------------------- A.4 functions and the program
figure(next_name(), [
    (['int f(int a, char *s) {', '    return a;', '}'],
     N('FUNC_DEF', 'stmt', ('name', '"f"'),
       ('params', L(N('IDENT', 'leaf', ('name', '"a"'), ('type', 'int')),
                    N('IDENT', 'leaf', ('name', '"s"'), ('type', 'char *')))),
       ('body', BLOCK(RET(ID('a')))))),
])
figure(next_name(), [
    (['int g;', 'int main() { return g; }'],
     N('PROGRAM', 'stmt',
       ('stmts', L(N('GLOBAL_VAR_DECL', 'stmt', ('name', '"g"'), ('type', 'int')),
                   N('FUNC_DEF', 'stmt', ('name', '"main"'), ('params', 'NULL'),
                     ('body', BLOCK(RET(ID('g'))))))))),
])

# ---------------------------------------------------------------- A.5 putting it together
figure(next_name(), [
    (['x = a[i] + *p;'],
     EXPR(ASSIGN(ID('x'), BIN('+', N('INDEX', 'expr', ('lhs', ID('a')), ('rhs', ID('i'))),
                                N('UNARY', 'expr', ('op', "'*'"), ('operand', ID('p'))))))),
])
figure(next_name(), [
    (['int fact(int n) {', '    if (n < 2) return 1;', '    return n * fact(n - 1);', '}'],
     N('FUNC_DEF', 'stmt', ('name', '"fact"'),
       ('params', L(N('IDENT', 'leaf', ('name', '"n"'), ('type', 'int')))),
       ('body', BLOCK(
           N('IF', 'stmt', ('cond', BIN('<', ID('n'), INT(2))), ('then_body', RET(INT(1))), ('else_body', 'NULL')),
           RET(BIN('*', ID('n'), N('CALL', 'expr', ('name', '"fact"'),
                                   ('args', L(BIN('-', ID('n'), INT(1))))))))))),
])
print(f'wrote fig-A-1..{_fig_no} to', OUT)
