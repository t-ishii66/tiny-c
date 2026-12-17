"""Figures for the 6.2.6.1 draft (array decay).

Usage: python3 drafts/ch06_decay/tools/gen_figs_ch06.py
Writes drafts/ch06_decay/images/fig-6-1.svg, fig-6-3.svg, fig-6-4.svg and
fig-6-5.svg (Japanese only). The tree figures reuse the helpers of
tools/diagrams/gen_trees.py, so they look like the call-path figures of the
main docs. fig-6-1 replaces the main docs' fig-6-1: NODE_INDEX now gets its
base with gen_expr(lhs), so an array base goes through the decay branch.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
OUTDIR = os.path.join(HERE, '..', 'images')
FONT = "'Hiragino Sans','Hiragino Kaku Gothic ProN','Noto Sans JP','Yu Gothic',Meiryo,sans-serif"

# ---------------------------------------------------------------- fig-6-3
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
open(os.path.join(OUTDIR, 'fig-6-3.svg'), 'w', encoding='utf-8').write('\n'.join(o) + '\n')
print('wrote fig-6-3.svg', W, H)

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

# ---------------------------------------------------------------- fig-6-4
# int *p = a; : gen_expr(IDENT a) stops after gen_addr, and that address is stored.

compose('fig-6-4.svg', [outline_panel(
    N('gen_stmt(VAR_DECL p)', 'op', note='int *p = a; を処理する', children=[
        N('leaq -24(%rbp), %rax', 'leaf', note='代入先 p のアドレス（push しておく）'),
        N('gen_expr(IDENT a)', note='初期化子 a の「値」が欲しい', children=[
            N('gen_addr(IDENT a)', 'leaf', note='leaq -16(%rbp), %rax  → %rax = &a = &a[0]'),
            N('is_array なので return', 'hot', note='load しない。%rax のアドレスが a の値（decay）'),
        ]),
        N('movq %rax, (%rcx)', 'leaf', note='p に 8 バイトで store  → p = &a[0]'),
    ]), note_x=270)],
    caption='gen_expr(IDENT a) は gen_addr で終わる。そのアドレスが、そのまま p に入る')

# ---------------------------------------------------------------- fig-6-5
# a[1]: gen_expr is called on the INDEX root; the parent INDEX asks IDENT a for
# its value, gets &a[0] (decay), adds 1 x 4 and does the one load itself.
tree_panel = g['tree_panel']
compose('fig-6-5.svg', [
    tree_panel(N('INDEX', 'op', note='gen_expr はここ（根）に対して呼ばれる。最後に load して a[1] の値', children=[
        N('IDENT a', 'leaf', edge='lhs', note='INDEX が gen_expr で値を求める。decay で &a[0] が返る（読まない）'),
        N('INT_LIT 1', 'leaf', edge='rhs', note='添字の値 1'),
    ]), title='return a[1]; の a[1]'),
], caption='a の段では読まない。親の INDEX が &a[0] + 1 × 4 = &a[1] を求め、自分の段で読む')
