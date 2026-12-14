"""Tree diagrams for the chapter 8 draft (section 8.2).

Reuses the drawing helpers of tools/diagrams/gen_trees.py so the figures
look the same as the tree diagrams in docs/. Japanese only for now.

Usage: python3 drafts/ch08_struct/tools/gen_trees_ch08.py
Writes to drafts/ch08_struct/images/.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
SRC = os.path.join(ROOT, 'tools', 'diagrams', 'gen_trees.py')

# Load only the helper part of gen_trees.py (everything before the figure
# definitions), so that running this script does not rewrite docs/.
code = open(SRC, encoding='utf-8').read()
code = code[:code.index('# ================================================================ figures')]
sys.argv = [SRC, 'jp']
g = {'__file__': SRC, '__name__': 'gen_trees_helpers'}
exec(compile(code, SRC, 'exec'), g)
g['OUT'] = os.path.join(HERE, '..', 'images')
N, tree_panel, outline_panel, compose = g['N'], g['tree_panel'], g['outline_panel'], g['compose']


def with_arrow_w(w, *args, **kw):
    """compose() with a wider arrow, for a longer arrow label."""
    old = g['ARROW_W']
    g['ARROW_W'] = w
    try:
        compose(*args, **kw)
    finally:
        g['ARROW_W'] = old


def compose_equal(name, panels, gap=80, margin=20, caption=None):
    """Two panels side by side with '=' between them (no arrow): same tree, different source."""
    text_w, escape, FONT = g['text_w'], g['escape'], g['FONT']
    widths = [p[0] for p in panels]
    heights = [p[1] for p in panels]
    content_w = sum(widths) + gap * (len(panels) - 1)
    cap_w = text_w(caption, 12) if caption else 0
    W = int(margin * 2 + max(content_w, cap_w)) + 1
    H = int(margin * 2 + max(heights) + (26 if caption else 0)) + 1
    shift = (max(content_w, cap_w) - content_w) / 2
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" '
           'font-family="%s" font-size="14" fill="#1a202c">' % (W, H, W, H, FONT),
           '<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H)]
    x = margin + shift
    for i, (w, h, draw) in enumerate(panels):
        draw(out, x, margin)
        x += w
        if i < len(panels) - 1:
            cy = margin + max(heights) / 2 + 14
            out.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="28" font-weight="bold" fill="#4a5568">=</text>'
                       % (x + gap / 2, cy))
            out.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="11" fill="#4a5568">同じ木</text>'
                       % (x + gap / 2, cy + 20))
            x += gap
    if caption:
        out.append('<text x="%d" y="%d" font-size="12" fill="#4a5568">%s</text>' % (margin, H - margin + 4, escape(caption)))
    out.append('</svg>')
    open(os.path.join(g['OUT'], name), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    print('wrote', name, W, H)


# 8.2.3: p->x and (*p).x give the same tree
compose_equal('fig-8-12.svg', [
    tree_panel(N('MEMBER .x', 'op', children=[
        N('UNARY *', 'hot', note='( ) の中の *p', children=[N('IDENT p', 'leaf')]),
    ]), title='(*p).x と書いたとき'),
    tree_panel(N('MEMBER .x', 'op', children=[
        N('UNARY *', 'hot', note='-> から作る *p', children=[N('IDENT p', 'leaf')]),
    ]), title='p->x と書いたとき'),
], caption='-> 専用のノードはない。parser は p->x から、(*p).x と同じ木を作る')

# 8.2.6: how gen_addr walks p->val, which the parser turned into (*p).val
compose('fig-8-13.svg', [outline_panel(
    N('gen_addr(MEMBER .val)', 'op', note='8.2.5 の case NODE_MEMBER', children=[
        N('gen_addr(UNARY *)', note="6.2.4.2 の case NODE_UNARY '*'", children=[
            N('gen_expr(IDENT p)', 'leaf', note='「*p のアドレスは p の値」 %rax = p'),
        ]),
        N('addq $offset, %rax', 'hot', note='val は 0 なので出ない。next_node なら addq $8'),
    ]), note_x=250)],
    caption='-> のための新しいコードはない。8.2.5 の . と、第6章の * が順に働くだけ')
