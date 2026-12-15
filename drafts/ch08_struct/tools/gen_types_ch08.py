"""Type-box figure for section 8.2.4: what expr_type returns for p, *p and
(*p).val once type_base keeps st, compared with chapter 7.

Usage: python3 drafts/ch08_struct/tools/gen_types_ch08.py
Writes drafts/ch08_struct/images/fig-8-15.svg.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'images', 'fig-8-15.svg')

W, H = 840, 490
FONT = "'Hiragino Sans','Hiragino Kaku Gothic ProN','Noto Sans JP','Yu Gothic',Meiryo,sans-serif"
o = []
a = o.append
a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{FONT}" font-size="14" fill="#1a202c">')
a('''  <style>
    .type { fill: #eef3fb; stroke: #4a6fa5; stroke-width: 1.5; }
    .typeng { fill: #fdf2f2; stroke: #c53030; stroke-width: 1.5; stroke-dasharray: 5 4; }
    .st   { fill: #fff1dc; stroke: #dd8a2a; stroke-width: 1.5; }
    .head { font-weight: bold; }
    .row  { stroke: #cbd5e0; stroke-width: 1; }
    .code { font-family: SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace; font-size: 13px; }
    .val  { font-family: SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace; font-size: 13px; text-anchor: end; }
    .hot  { font-family: SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace; font-size: 13px; text-anchor: end; fill: #b86b14; font-weight: bold; }
    .dim  { font-family: SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace; font-size: 13px; text-anchor: end; fill: #a0aec0; }
    .bad  { font-family: SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace; font-size: 13px; text-anchor: end; fill: #c53030; font-weight: bold; }
    .note { font-size: 12px; fill: #4a5568; }
    .ngt  { font-size: 12px; fill: #c53030; }
    .fn   { font-family: SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace; font-size: 12px; fill: #2d3748; font-weight: bold; }
    .link { stroke: #dd8a2a; stroke-width: 1.5; fill: none; }
    .dot  { fill: #dd8a2a; }
    .flow { stroke: #4a5568; stroke-width: 1.8; fill: none; }
    .panel { fill: #fafbfc; stroke: #e2e8f0; stroke-width: 1; }
  </style>
  <defs>
    <marker id="o" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
      <path d="M0,0 L10,5 L0,10 z" fill="#dd8a2a"/>
    </marker>
    <marker id="g" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
      <path d="M0,0 L10,5 L0,10 z" fill="#4a5568"/>
    </marker>
  </defs>''')
a(f'  <rect width="{W}" height="{H}" fill="#ffffff"/>')

BW, RH = 180, 22


def type_box(x, y, title, rows, cls='type'):
    """rows: list of (field, value, style). style 'dot' draws the st pointer dot.
    Returns dict of field -> (x, y) of the value position (for arrows)."""
    h = RH * (len(rows) + 1) + 4
    a(f'  <rect class="{cls}" x="{x}" y="{y}" width="{BW}" height="{h}"/>')
    a(f'  <text class="head" x="{x + 10}" y="{y + 17}">{title}</text>')
    pos = {}
    for i, (field, value, style) in enumerate(rows):
        ry = y + RH * (i + 1)
        a(f'  <line class="row" x1="{x}" y1="{ry + 2}" x2="{x + BW}" y2="{ry + 2}"/>')
        a(f'  <text class="code" x="{x + 10}" y="{ry + 18}">{field}</text>')
        if style == 'dot':
            a(f'  <circle class="dot" cx="{x + BW - 16}" cy="{ry + 13}" r="4"/>')
            pos[field] = (x + BW - 16, ry + 13)
        else:
            a(f'  <text class="{style}" x="{x + BW - 10}" y="{ry + 18}">{value}</text>')
    return pos, h


a('  <text class="head" x="20" y="26">struct Node *p; のとき、expr_type が返す型</text>')
a('  <text class="code" x="20" y="46">struct Node { int val; struct Node *next_node; };</text>')

# ---- chapter 8 row
a('  <rect class="panel" x="10" y="58" width="820" height="262" rx="6"/>')
a('  <text class="head" x="24" y="80">第8章: type_base が st を引き継ぐ</text>')
y0 = 96
x1, x2, x3 = 30, 330, 630
p1, h = type_box(x1, y0, 'p の型', [('is_pointer', '1', 'val'), ('base_size', '0', 'dim'), ('st', '', 'dot')])
p2, _ = type_box(x2, y0, '*p の型', [('is_pointer', '0', 'hot'), ('base_size', '0', 'dim'), ('st', '', 'dot')])
p3, _ = type_box(x3, y0, '(*p).val の型', [('is_pointer', '0', 'val'), ('base_size', '4', 'hot'), ('st', 'NULL', 'dim')])

# flow arrows between the type boxes
fy = y0 + 40
for xa, xb, fn, what in ((x1 + BW, x2, 'type_base', '* で 1 段外す'), (x2 + BW, x3, 'member_of', 'val を引く')):
    a(f'  <path class="flow" d="M{xa + 8},{fy} L{xb - 8},{fy}" marker-end="url(#g)"/>')
    a(f'  <text class="fn" x="{(xa + xb) / 2}" y="{fy - 8}" text-anchor="middle">{fn}</text>')
    a(f'  <text class="note" x="{(xa + xb) / 2}" y="{fy + 18}" text-anchor="middle">{what}</text>')

# Struct Node box
sx, sy = 310, 224
a(f'  <rect class="st" x="{sx}" y="{sy}" width="220" height="80"/>')
a(f'  <text class="head" x="{sx + 10}" y="{sy + 17}">struct Node（Struct）</text>')
a(f'  <line class="row" x1="{sx}" y1="{sy + 24}" x2="{sx + 220}" y2="{sy + 24}"/>')
a(f'  <text class="code" x="{sx + 10}" y="{sy + 40}">members</text><text class="val" x="{sx + 210}" y="{sy + 40}">val, next_node</text>')
a(f'  <line class="row" x1="{sx}" y1="{sy + 46}" x2="{sx + 220}" y2="{sy + 46}"/>')
a(f'  <text class="code" x="{sx + 10}" y="{sy + 62}">val の型</text><text class="val" x="{sx + 210}" y="{sy + 62}">int（base_size 4）</text>')

# st pointers into the Struct box
(dx1, dy1), (dx2, dy2) = p1['st'], p2['st']
a(f'  <path class="link" d="M{dx1 + 4},{dy1} L{dx1 + 30},{dy1} L{dx1 + 30},{sy + 40} L{sx - 2},{sy + 40}" marker-end="url(#o)"/>')
a(f'  <path class="link" d="M{dx2},{dy2 + 4} L{dx2},{sy - 2}" marker-end="url(#o)"/>')
a(f'  <text class="note" x="{dx2 + 8}" y="{dy2 + 40}">同じ Struct を指す</text>')
# member lookup: val's type comes back as (*p).val's type
a(f'  <path class="flow" d="M{sx + 222},{sy + 58} L{x3 + BW / 2},{sy + 58} L{x3 + BW / 2},{y0 + h + 4}" marker-end="url(#g)" stroke-dasharray="4 3"/>')
a(f'  <text class="note" x="{x3 + BW / 2 + 8}" y="{sy + 30}">val の型を返す</text>')

# ---- chapter 7 row
cy = 336
a(f'  <rect class="panel" x="10" y="{cy}" width="820" height="140" rx="6"/>')
a(f'  <text class="head" x="24" y="{cy + 22}">第7章まで: サイズだけを写して作り直す</text>')
q, _ = type_box(x2, cy + 32, '*p の型（第7章）', [('is_pointer', '0', 'val'), ('base_size', '0', 'dim'), ('st', 'NULL', 'bad')], cls='typeng')
a(f'  <text class="note" x="{x1 + 10}" y="{cy + 77}">p の型（上と同じ）</text>')
a(f'  <path class="flow" d="M{x1 + BW + 8},{cy + 72} L{x2 - 8},{cy + 72}" marker-end="url(#g)"/>')
a(f'  <text class="fn" x="{(x1 + BW + x2) / 2}" y="{cy + 64}" text-anchor="middle">*（第7章）</text>')
a(f'  <text class="note" x="{(x1 + BW + x2) / 2}" y="{cy + 90}" text-anchor="middle">calloc して</text>')
a(f'  <text class="note" x="{(x1 + BW + x2) / 2}" y="{cy + 106}" text-anchor="middle">base_size だけ写す</text>')
a(f'  <text class="ngt" x="{x2 + BW + 20}" y="{cy + 66}">st が落ちるので、.val の左側が</text>')
a(f'  <text class="ngt" x="{x2 + BW + 20}" y="{cy + 84}">どの構造体か分からない</text>')
a(f'  <text class="ngt" x="{x2 + BW + 20}" y="{cy + 102}">（member_of が val を引けない）</text>')

a('</svg>')
open(OUT, 'w', encoding='utf-8').write('\n'.join(o) + '\n')
print('wrote', os.path.basename(OUT), W, H)


# ---------------------------------------------------------------- fig-8-16
# 8.2.5: what gen_addr receives for (*p).val, and what node->lhs is.
OUT2 = os.path.join(HERE, '..', 'images', 'fig-8-16.svg')
W2, H2 = 840, 330
q = []
b = q.append
b(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W2} {H2}" width="{W2}" height="{H2}" font-family="{FONT}" font-size="14" fill="#1a202c">')
b('''  <style>
    .op   { fill: #fff1dc; stroke: #dd8a2a; stroke-width: 1.5; }
    .leaf { fill: #f4f6f8; stroke: #718096; stroke-width: 1.5; }
    .grp  { fill: none; stroke: #4a6fa5; stroke-width: 1.5; stroke-dasharray: 5 4; }
    .code { font-family: SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace; font-size: 13px; }
    .lbl  { font-family: SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace; font-size: 13px; font-weight: bold; }
    .note { font-size: 12px; fill: #4a5568; }
    .blue { fill: #4a6fa5; }
    .hot  { fill: #b86b14; }
    .head { font-weight: bold; }
    .edge { stroke: #4a5568; stroke-width: 1.3; }
    .ptr  { stroke: #4a5568; stroke-width: 1.5; fill: none; }
    .panel { fill: #fafbfc; stroke: #e2e8f0; stroke-width: 1; }
  </style>
  <defs>
    <marker id="g" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M0,0 L10,5 L0,10 z" fill="#4a5568"/>
    </marker>
  </defs>''')
b(f'  <rect width="{W2}" height="{H2}" fill="#ffffff"/>')
b('  <text class="head" x="20" y="26">(*p).val のアドレスを求める: gen_addr(node)</text>')


def box(cls, x, y, w, label):
    b(f'  <rect class="{cls}" x="{x}" y="{y}" width="{w}" height="30" rx="6"/>')
    b(f'  <text class="code" x="{x + w / 2}" y="{y + 20}" text-anchor="middle">{label}</text>')


cx = 270
box('op', cx - 70, 60, 140, 'MEMBER .val')
box('op', cx - 55, 140, 110, 'UNARY *')
box('leaf', cx - 55, 220, 110, 'IDENT p')
b(f'  <line class="edge" x1="{cx}" y1="90" x2="{cx}" y2="140"/>')
b(f'  <line class="edge" x1="{cx}" y1="170" x2="{cx}" y2="220"/>')
b(f'  <text class="note" x="{cx + 8}" y="119">lhs</text>')
b(f'  <text class="note" x="{cx + 78}" y="80">name = "val"</text>')
# node: the whole tree, starting at MEMBER .val
b(f'  <path class="ptr" d="M70,75 L{cx - 74},75" marker-end="url(#g)"/>')
b('  <text class="lbl hot" x="20" y="70">node</text>')
b('  <text class="note" x="20" y="96">gen_addr の引数</text>')
b('  <text class="note" x="20" y="112">（木の根）</text>')
# node->lhs: the subtree under MEMBER .val
b(f'  <rect class="grp" x="{cx - 75}" y="130" width="150" height="132" rx="8"/>')
b(f'  <path class="ptr" d="M70,195 L{cx - 79},195" marker-end="url(#g)"/>')
b('  <text class="lbl blue" x="20" y="190">node-&gt;lhs</text>')
b('  <text class="note" x="20" y="216">左側の部分木</text>')
b('  <text class="note" x="20" y="232">（= *p）</text>')

# right: what gen_addr does with them
px = 440
b(f'  <rect class="panel" x="{px}" y="50" width="385" height="255" rx="6"/>')
b(f'  <text class="head" x="{px + 14}" y="74">gen_addr(node) の中で</text>')
steps = [
    ('1', 'member_of(node)', '.val の左側の型（*p の型）から', 'Member val を引く。offset は 0'),
    ('2', 'gen_addr(node->lhs)', '*p のアドレス = p の値（6.2.4.2）', '%rax = p'),
    ('3', 'addq $offset, %rax', 'offset が 0 なので出さない', '%rax = &amp;(*p).val'),
]
y = 104
for n, code, l1, l2 in steps:
    b(f'  <circle cx="{px + 26}" cy="{y - 5}" r="10" fill="#4a6fa5"/>')
    b(f'  <text x="{px + 26}" y="{y}" text-anchor="middle" font-size="12" font-weight="bold" fill="#ffffff">{n}</text>')
    b(f'  <text class="lbl" x="{px + 46}" y="{y}">{code}</text>')
    b(f'  <text class="note" x="{px + 46}" y="{y + 20}">{l1}</text>')
    b(f'  <text class="note" x="{px + 46}" y="{y + 36}">{l2}</text>')
    y += 70

b('</svg>')
open(OUT2, 'w', encoding='utf-8').write('\n'.join(q) + '\n')
print('wrote', os.path.basename(OUT2), W2, H2)
