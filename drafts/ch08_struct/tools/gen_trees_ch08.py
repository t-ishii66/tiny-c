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


# 8.2.3: the parser rewrites p->x into (*p).x
with_arrow_w(150, 'fig-8-12.svg', [
    tree_panel(N('p->x', 'tok'), title='ソース'),
    tree_panel(N('MEMBER .x', 'op', children=[
        N('UNARY *', 'hot', note='-> から作った *p', children=[N('IDENT p', 'leaf')]),
    ]), title='AST'),
], arrow_labels=['parser が書き換える'],
   caption='-> 専用のノードはない。(*p).x と書いても、まったく同じ木になる')

# 8.2.6: how gen_addr walks p->val, which the parser turned into (*p).val
compose('fig-8-13.svg', [outline_panel(
    N('gen_addr(MEMBER .val)', 'op', note='8.2.5 の case NODE_MEMBER', children=[
        N('gen_addr(UNARY *)', note="6.2.4.2 の case NODE_UNARY '*'", children=[
            N('gen_expr(IDENT p)', 'leaf', note='「*p のアドレスは p の値」 %rax = p'),
        ]),
        N('addq $offset, %rax', 'hot', note='val は 0 なので出ない。next_node なら addq $8'),
    ]), note_x=250)],
    caption='-> のための新しいコードはない。8.2.5 の . と、第6章の * が順に働くだけ')
