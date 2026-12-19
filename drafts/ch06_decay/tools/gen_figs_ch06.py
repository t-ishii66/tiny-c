"""Figures for the 6.2.6.1 draft (array decay).

Usage: python3 drafts/ch06_decay/tools/gen_figs_ch06.py
Writes drafts/ch06_decay/images/fig-6-1.svg .. fig-6-3.svg
(Japanese only). fig-6-1 reuses the helpers of
tools/diagrams/gen_trees.py, so it looks like the call-path figures of the
main docs. fig-6-1 replaces the main docs' fig-6-1: NODE_INDEX now gets its
base with gen_expr(lhs), so an array base goes through the decay branch.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
OUTDIR = os.path.join(HERE, '..', 'images')
FONT = "'Hiragino Sans','Hiragino Kaku Gothic ProN','Noto Sans JP','Yu Gothic',Meiryo,sans-serif"

# ---------------------------------------------------------------- fig-6-2
# int a[3] on the stack: the array starts where a[0] starts.
W, H = 760, 300
x0, cw = 120, 36            # 16 bytes: -16(%rbp) .. -1(%rbp)
o = []
a = o.append
a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{FONT}" font-size="14" fill="#1a202c">')
a('''  <style>
    .mem  { fill: #eef3fb; stroke: #4a6fa5; stroke-width: 1.5; }
    .pad  { fill: url(#hatch); stroke: #a0aec0; stroke-width: 1.5; stroke-dasharray: 5 4; }
    .byte { stroke: #4a6fa5; stroke-width: 0.8; stroke-opacity: 0.35; }
    .bytep { stroke: #a0aec0; stroke-width: 0.8; stroke-opacity: 0.5; }
    .code { font-family: SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace; font-size: 13px; }
    .addr { font-family: SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace; font-size: 12px; fill: #4a5568; }
    .note { font-size: 13px; fill: #2d3748; }
    .dim  { font-size: 12px; fill: #718096; }
    .hot  { fill: #b86b14; font-weight: bold; }
    .ptr  { stroke: #dd8a2a; stroke-width: 2; fill: none; }
    .span { stroke: #4a5568; stroke-width: 1.2; fill: none; }
  </style>
  <defs>
    <pattern id="hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <rect width="8" height="8" fill="#f7f8fa"/>
      <line x1="0" y1="0" x2="0" y2="8" stroke="#d5dbe3" stroke-width="3"/>
    </pattern>
    <marker id="o" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
      <path d="M0,0 L10,5 L0,10 z" fill="#dd8a2a"/>
    </marker>
    <marker id="g" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M0,0 L10,5 L0,10 z" fill="#4a5568"/>
    </marker>
  </defs>''')
a(f'  <rect width="{W}" height="{H}" fill="#ffffff"/>')
a('  <text class="code" x="20" y="28">int a[3];   // main の最初のローカル変数。12 バイトを 16 バイトに切り上げて置く</text>')


def cell(s, n, kind, lab, y=120, h=44):
    x = x0 + s * cw
    a(f'  <rect class="{"mem" if kind == "m" else "pad"}" x="{x}" y="{y}" width="{n * cw}" height="{h}"/>')
    for i in range(1, n):
        a(f'  <line class="{"byte" if kind == "m" else "bytep"}" x1="{x + i * cw}" y1="{y}" x2="{x + i * cw}" y2="{y + h}"/>')
    bg = '#eef3fb' if kind == 'm' else '#f7f8fa'
    cls = 'code' if kind == 'm' else 'dim'
    fw = ' font-weight="bold"' if kind == 'm' else ''
    a(f'  <text class="{cls}" x="{x + n * cw / 2}" y="{y + 27}" text-anchor="middle"{fw} stroke="{bg}" stroke-width="5" paint-order="stroke">{lab}</text>')


cell(0, 4, 'm', 'a[0]'); cell(4, 4, 'm', 'a[1]'); cell(8, 4, 'm', 'a[2]'); cell(12, 4, 'p', '余り')
# outline of the whole array (12 bytes)
a(f'  <rect x="{x0}" y="118" width="{12 * cw}" height="48" fill="none" stroke="#4a6fa5" stroke-width="2.5"/>')
# addresses below
for v, lab in ((0, '-16(%rbp)'), (4, '-12(%rbp)'), (8, '-8(%rbp)'), (16, '%rbp')):
    a(f'  <text class="addr" x="{x0 + v * cw}" y="184" text-anchor="middle">{lab}</text>')
# the two names for the same address
px = x0
a(f'  <path class="ptr" d="M{px},62 L{px},114" marker-end="url(#o)"/>')
a(f'  <text class="code hot" x="{px + 8}" y="58">&amp;a（配列 a の先頭）</text>')
a(f'  <text class="code hot" x="{px + 8}" y="80">&amp;a[0]（先頭要素 a[0] の先頭）</text>')
a(f'  <text class="note" x="{px + 8}" y="102">どちらも同じアドレス -16(%rbp)</text>')
# a[1] = start + 1 x 4
x1 = x0 + 4 * cw
a(f'  <path class="span" d="M{x0 + 2},206 L{x1 - 2},206" marker-end="url(#g)"/>')
a(f'  <text class="note" x="{(x0 + x1) / 2}" y="226" text-anchor="middle">+ 1 × 4 で a[1]</text>')
# the whole content does not fit a register
a(f'  <path class="span" d="M{x0 + 2},246 L{x0 + 12 * cw - 2},246" marker-start="url(#g)" marker-end="url(#g)"/>')
a(f'  <text class="note" x="{x0 + 6 * cw}" y="266" text-anchor="middle">配列 a の中身は 12 バイト。%rax（8 バイト）には丸ごと入らない</text>')
a('  <text class="note" x="20" y="290">要素は隙間なく並ぶので、配列の先頭と先頭要素の先頭は同じ場所になる</text>')
a('</svg>')
open(os.path.join(OUTDIR, 'fig-6-2.svg'), 'w', encoding='utf-8').write('\n'.join(o) + '\n')
print('wrote fig-6-2.svg', W, H)

# ---------------------------------------------------------------- fig-6-1
# a[i] = ... : NODE_INDEX gets the base with gen_expr(IDENT a), which decays.
SRC = os.path.join(ROOT, 'tools', 'diagrams', 'gen_trees.py')
code = open(SRC, encoding='utf-8').read()
code = code[:code.index('# ================================================================ figures')]
sys.argv = [SRC, 'jp']
g = {'__file__': SRC, '__name__': 'gen_trees_helpers'}
exec(compile(code, SRC, 'exec'), g)
g['OUT'] = OUTDIR
N, outline_panel, compose = g['N'], g['outline_panel'], g['compose']

compose('fig-6-1.svg', [outline_panel(
    N('gen_stmt(EXPR_STMT)', children=[
        N('gen_expr(NODE_ASSIGN)', 'op', note='入口', children=[
            N('gen_addr(node->lhs)', note='lhs = NODE_INDEX(a, i)', children=[
                N('case NODE_INDEX', 'hot', note='★ 6.2.4.3 に到達', children=[
                    N('gen_expr(IDENT a)', 'leaf', note='ベース。配列なので decay して &a[0]（6.2.6.1）'),
                    N('gen_expr(IDENT i)', 'leaf'),
                    N('imulq $4, %rax', 'hot', note='スケーリング！'),
                    N('addq', 'leaf', note='%rax = &a[i]'),
                ]),
            ]),
            N('… store', 'leaf'),
        ]),
    ]), note_x=330)])

# ---------------------------------------------------------------- fig-6-3
# return a[1]: the parent INDEX calls gen_expr(IDENT a), gets &a[0] back and
# uses it as an address. So IDENT a itself does not need to load.
MONO = "SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
W, H = 620, 380
o = []
a = o.append
a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{FONT}" font-size="14" fill="#1a202c">')
a('''  <style>
    .code { font-family: %s; font-size: 13px; }
    .lab  { font-family: %s; font-size: 13px; }
    .note { font-size: 12px; fill: #4a5568; }
    .use  { font-size: 12px; fill: #b86b14; font-weight: bold; }
    .call { font-size: 12px; fill: #4a6fa5; }
    .ret  { font-size: 12px; fill: #b86b14; font-weight: bold; }
  </style>
  <defs>
    <marker id="b" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#4a6fa5"/></marker>
    <marker id="o" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#dd8a2a"/></marker>
  </defs>''' % (MONO, MONO))
a(f'  <rect width="{W}" height="{H}" fill="#ffffff"/>')

def box(cx, y, label, fill, stroke, w=None):
    w = w or (len(label) * 8.2 + 24)
    a(f'  <rect x="{cx - w/2:.1f}" y="{y}" width="{w:.1f}" height="30" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
    a(f'  <text class="lab" x="{cx}" y="{y + 20}" text-anchor="middle">{label}</text>')

PY, CY = 70, 232          # parent / child box tops
cols = [
    # cx, source, parent label, what the parent does with the address, child x, extra child
    (310, 'return a[1];', 'INDEX',      ('&amp;a[0] に 1 × 4 を足し、', 'load して a[1] を求める'), 310, (520, 'INT_LIT 1', 'rhs')),
]
for cx, src, plab, use, chx, extra in cols:
    a(f'  <text class="code" x="{cx}" y="{PY - 16}" text-anchor="middle" fill="#2d3748" font-weight="bold">{src}</text>')
    if extra:
        ex, elab, eedge = extra
        a(f'  <line x1="{cx + 30}" y1="{PY + 30}" x2="{ex}" y2="{CY}" stroke="#a0aec0" stroke-width="1.3"/>')
        a(f'  <text x="{(cx + 30 + ex)/2 + 22}" y="{(PY + 30 + CY)/2 + 4}" font-size="11" fill="#718096">{eedge}</text>')
        box(ex, CY, elab, '#f4f6f8', '#a0aec0')
    box(cx, PY, plab, '#fff1dc', '#dd8a2a')
    # what INDEX itself does, right beside its box
    bx = cx + len(plab) * 4.1 + 12 + 14
    for i, line in enumerate(use):
        a(f'  <text class="use" x="{bx}" y="{PY + 12 + i * 17}">{line}</text>')
    # call down, value up
    top, bot = PY + 30 + 4, CY - 6
    a(f'  <line x1="{chx - 24}" y1="{top}" x2="{chx - 24}" y2="{bot}" stroke="#4a6fa5" stroke-width="1.8" marker-end="url(#b)"/>')
    a(f'  <text class="call" x="{chx - 32}" y="{(top + bot)/2 + 4}" text-anchor="end">gen_expr を呼ぶ</text>')
    a(f'  <line x1="{chx + 24}" y1="{bot}" x2="{chx + 24}" y2="{top}" stroke="#dd8a2a" stroke-width="1.8" marker-end="url(#o)"/>')
    a(f'  <text class="ret" x="{chx + 32}" y="{(top + bot)/2 + 4}">&amp;a[0] が返る</text>')
    box(chx, CY, 'IDENT a', '#f4f6f8', '#718096')
    a(f'  <text class="note" x="{chx}" y="{CY + 30 + 18}" text-anchor="middle">gen_addr だけで返る（load しない）</text>')

a(f'  <line x1="20" y1="{H - 66}" x2="{W - 20}" y2="{H - 66}" stroke="#e2e8f0"/>')
a(f'  <text class="note" x="{W/2}" y="{H - 40}" text-anchor="middle" font-size="13" fill="#2d3748">gen_expr(IDENT a) を呼ぶのは、木の上にある親のノード INDEX（オレンジ）。</text>')
a(f'  <text class="note" x="{W/2}" y="{H - 18}" text-anchor="middle" font-size="13" fill="#2d3748">INDEX は、返ってきた &amp;a[0] をアドレスとして使う。だから IDENT a の段では load しない</text>')
a('</svg>')
open(os.path.join(OUTDIR, 'fig-6-3.svg'), 'w', encoding='utf-8').write('\n'.join(o) + '\n')
print('wrote fig-6-3.svg', W, H)
