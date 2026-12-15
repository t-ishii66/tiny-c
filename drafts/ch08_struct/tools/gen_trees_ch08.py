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


def compose_steps(name, panels, reads, calls, arrow_w=170, margin=20, caption=None):
    """Panels left to right; each arrow says what is read (above) and which
    function the rule's action calls at that moment (below)."""
    text_w, escape, FONT = g['text_w'], g['escape'], g['FONT']
    widths = [p[0] for p in panels]
    heights = [p[1] for p in panels]
    content_w = sum(widths) + arrow_w * (len(panels) - 1)
    cap_w = text_w(caption, 12) * 1.15 if caption else 0
    W = int(margin * 2 + max(content_w, cap_w)) + 1
    H = int(margin * 2 + max(heights) + (26 if caption else 0)) + 1
    shift = (max(content_w, cap_w) - content_w) / 2
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" '
           'font-family="%s" font-size="14" fill="#1a202c">' % (W, H, W, H, FONT),
           '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" '
           'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#4a5568"/></marker></defs>',
           '<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H)]
    x = margin + shift
    for i, (w, h, draw) in enumerate(panels):
        draw(out, x, margin)
        x += w
        if i < len(panels) - 1:
            ay = margin + 42
            cx = x + arrow_w / 2
            out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#4a5568" stroke-width="1.6" marker-end="url(#a)"/>'
                       % (x + 12, ay, x + arrow_w - 12, ay))
            out.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="12" font-weight="bold" fill="#2d3748">%s</text>'
                       % (cx, ay - 8, escape(reads[i])))
            out.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="11" fill="#b86b14">%s</text>'
                       % (cx, ay + 18, escape(calls[i])))
            x += arrow_w
    if caption:
        out.append('<text x="%d" y="%d" font-size="12" fill="#4a5568">%s</text>' % (margin, H - margin + 4, escape(caption)))
    out.append('</svg>')
    open(os.path.join(g['OUT'], name), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    print('wrote', name, W, H)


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


# 8.2.3: '.' builds a NODE_MEMBER with new_member_ref
compose_steps('fig-8-12.svg', [
    tree_panel(N('p.y', 'tok'), title='ソース'),
    tree_panel(N('IDENT p', 'leaf'), title='できたノード'),
    tree_panel(N('MEMBER .y', 'op', note='name = "y"', children=[
        N('IDENT p', 'leaf', edge='lhs'),
    ]), title='できたノード'),
], reads=['p を読む', '.y を読む'],
   calls=['→ new_ident("p")', '→ new_member_ref(…, "y")'],
   caption='読んだその場で、規則のアクションが関数を呼ぶ。new_member_ref は、左側のノードを lhs に、名前を name に入れる')

# 8.2.3: how the existing rules read (*p).x
compose_steps('fig-8-13.svg', [
    tree_panel(N('(*p).x', 'tok'), title='ソース'),
    tree_panel(N('IDENT p', 'leaf'), title='できたノード'),
    tree_panel(N('UNARY *', 'op', children=[N('IDENT p', 'leaf')]), title='できたノード'),
    tree_panel(N('MEMBER .x', 'op', note='name = "x"', children=[
        N('UNARY *', 'op', edge='lhs', children=[N('IDENT p', 'leaf')]),
    ]), title='できたノード'),
], reads=['p を読む', '*p を読む', ') と .x を読む'],
   calls=['→ new_ident("p")', "→ new_unary('*', …)", '→ new_member_ref(…, "x")'],
   arrow_w=185,
   caption='( ) はノードを作らない（\'(\' expr \')\' の規則は中身をそのまま渡す）。. の左側（lhs）には UNARY * が入る')

# 8.2.3: p->x and (*p).x give the same tree
compose_equal('fig-8-14.svg', [
    tree_panel(N('MEMBER .x', 'op', children=[
        N('UNARY *', 'hot', note='( ) の中の *p', children=[N('IDENT p', 'leaf')]),
    ]), title='(*p).x と書いたとき'),
    tree_panel(N('MEMBER .x', 'op', children=[
        N('UNARY *', 'hot', note='-> から作る *p', children=[N('IDENT p', 'leaf')]),
    ]), title='p->x と書いたとき'),
], caption='-> 専用のノードはない。parser は p->x から、(*p).x と同じ木を作る')

# 8.2.5: the AST of b.name[1]
compose('fig-8-17.svg', [tree_panel(
    N('INDEX', 'op', note='[1]', children=[
        N('MEMBER .name', 'op', note='b.name（配列のメンバ）', edge='lhs', children=[
            N('IDENT b', 'leaf'),
        ]),
        N('INT_LIT 1', 'leaf', edge='rhs'),
    ]), title='return b.name[1]; の b.name[1]')],
    caption='INDEX が根で、その左側（lhs）が MEMBER .name。b.name は [1] のベースになる')

# 8.2.5: the gen_expr call tree for b.name[1], with the instructions each call emits
compose('fig-8-18.svg', [outline_panel(
    N('gen_expr(INDEX)', 'op', note='値が欲しい（return するので）', children=[
        N('gen_addr(INDEX)', note='まず &b.name[1] を求める（6.2.4.3）', children=[
            N('gen_expr(MEMBER .name)', note='ベースのアドレスが欲しい', children=[
                N('gen_addr(MEMBER .name)', 'leaf', note='leaq -16(%rbp) / addq $8  → %rax = &b.name'),
                N('if (is_array) return;', 'hot', note='配列なので load せずに返る（decay）'),
            ]),
            N('gen_expr(INT_LIT 1)', 'leaf', note='movl $1 / movslq'),
            N('ベース + 1 × 要素サイズ', 'leaf', note='addq  → %rax = &b.name[1]'),
        ]),
        N('emit_load(1)', 'hot', note='movsbl (%rax)  → b.name[1] の値。load はここで 1 回だけ'),
    ]), note_x=300)],
    caption='rvalue = lvalue + load: gen_expr(INDEX) = gen_addr(INDEX) + load。途中の b.name はベースのアドレスとして使うので読まない')

# 8.2.6: how gen_addr walks p->val, which the parser turned into (*p).val
compose('fig-8-19.svg', [outline_panel(
    N('gen_addr(MEMBER .val)', 'op', note='8.2.5 の case NODE_MEMBER', children=[
        N('gen_addr(UNARY *)', note="6.2.4.2 の case NODE_UNARY '*'", children=[
            N('gen_expr(IDENT p)', 'leaf', note='「*p のアドレスは p の値」 %rax = p'),
        ]),
        N('addq $offset, %rax', 'hot', note='val は 0 なので出ない。next_node なら addq $8'),
    ]), note_x=250)],
    caption='-> のための新しいコードはない。8.2.5 の . と、第6章の * が順に働くだけ')

# 8.2.6: a tangled expression is still "address arithmetic + a load per ->"
compose('fig-8-20.svg', [outline_panel(
    N('MEMBER .q', 'op', note='.q  … addq なし（q のオフセット 0）。最後に値を load', children=[
        N('UNARY *', 'hot', note='2 つめの -> の *  … a の値を load（*x のアドレスは x の値）', children=[
            N('MEMBER .a', 'op', note='.a  … addq $8', children=[
                N('INDEX', 'op', note='[3]  … 3 × 16 を足す', children=[
                    N('MEMBER .s', 'op', note='.s  … addq $8。配列なので load しない（decay）', children=[
                        N('UNARY *', 'hot', note='1 つめの -> の *  … p の値を load', children=[
                            N('IDENT p', 'leaf', note='p  … leaq でアドレス'),
                        ]),
                    ]),
                    N('INT_LIT 3', 'leaf'),
                ]),
            ]),
        ]),
    ]), note_x=230)],
    caption='p->s[3].a->q の AST。. と [] はアドレスの足し算、-> の * と最後の値で load。赤の UNARY * は -> から作ったもの')

