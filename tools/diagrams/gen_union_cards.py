"""Generate the %union / value stack figures for Appendix C.

Usage: python3 tools/diagrams/gen_union_cards.py [jp|en]

Tokens and value-stack entries are drawn as cards: the symbol on top, then
the %union member it uses. A dot is the start of the arrow to the value.
Writes fig-C-*.svg to docs/images/diagrams/<lang>/ (default: jp).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardlib import *  # noqa: E402,F403

next_name = Numbering('C')

# ---------------------------------------------------------------- C.1 the union in memory
s = Fig()
BW = 20                      # pixels per byte
x0 = MARGIN + 290
y = MARGIN
s.text(x0, y + 12, t('YYSTYPE（16 バイト）', 'YYSTYPE (16 bytes)'), 'cap')
for b in range(0, 17, 4):
    s.text(x0 + b * BW, y + 30, str(b), 'note', 'middle')
y += 40
rows = [('int_val', 'int', [('', 4, 'v')]),
        ('name', 'char *', [('', 8, 'v')]),
        ('str', 'struct { char *s; int n; }', [('s', 8, 'v'), ('n', 4, 'v'), ('', 4, 'pad')]),
        ('node', 'Node *', [('', 8, 'v')]),
        ('list', 'NodeList *', [('', 8, 'v')]),
        ('type', 'Type *', [('', 8, 'v')])]
for name, ctype, parts in rows:
    s.text(MARGIN, y + 17, name, 'cap', code=True)
    s.text(MARGIN + 64, y + 17, ctype, 'note', code=True)
    bx = x0
    for label, n, kind in parts:
        if kind == 'pad':
            s.body.append(f'<rect x="{bx}" y="{y}" width="{n * BW}" height="24" fill="#fff" stroke="#cbd5e0" stroke-width="1.2" stroke-dasharray="4 3"/>')
        else:
            s.body.append(f'<rect x="{bx}" y="{y}" width="{n * BW}" height="24" fill="#fffbea" stroke="#b7791f" stroke-width="1.2"/>')
        if label:
            s.text(bx + n * BW / 2, y + 16, label, 'cap', 'middle', code=True)
        bx += n * BW
    y += 32
s.body.append(f'<line x1="{x0}" y1="{MARGIN + 36}" x2="{x0}" y2="{y}" stroke="#4a5568" stroke-width="1.2"/>')
s.text(x0 + 16 * BW + 14, MARGIN + 40 + 32 * 2.5, t('どれも 0 バイト目から始まる。', 'All start at byte 0.'), 'note')
s.text(x0 + 16 * BW + 14, MARGIN + 40 + 32 * 2.5 + 17, t('入れられる値は 1 度に 1 つ', 'Holds one value at a time'), 'note')
write_svg(next_name(), s)

# ---------------------------------------------------------------- C.2 tokens from the lexer
s = Fig()
yc = s.code(MARGIN, MARGIN + 14, ['int x = 42;'])
y = yc + 30
x = MARGIN
TW = 112
for src, tok, field in [('int', 'INT', None), ('x', 'IDENT', ('name', PTR)), ('=', "'='", None),
                        ('42', 'INT_LIT', ('int_val', '42')), (';', "';'", None)]:
    s.text(x + TW / 2, y - 10, src, 'src', 'middle', code=True)
    c = Card(x, y, tok, [field] if field else [], 'tok', w=TW)
    s.card(c)
    if field is None:
        s.text(c.cx, c.bottom + 18, t('値なし', 'no value'), 'note', 'middle')
    elif field[1] is PTR:
        ry = c.row('name')
        s.dot(c.right - 12, ry)
        sx, sy, sw = s.strbox(c.x + 30, c.bottom + 34, ['x', '\\0'])
        s.path(f'M{c.right - 12:.1f},{ry:.1f} C{c.right + 10:.1f},{ry + 20:.1f} {sx + 13:.1f},{sy - 30:.1f} {sx + 13:.1f},{sy - 1:.1f}')
        s.text(sx + sw + 8, sy + 16, 'strdup', 'note', code=True)
    x += TW + 24
s.text(MARGIN, y + HH + RH + 92, t('yylval に値を入れてから、トークンの種類を return する', 'the lexer sets yylval, then returns the token kind'), 'note')
write_svg(next_name(), s)


# ---------------------------------------------------------------- value-stack figures
def stack_row(s, x, y, cells, w=100, gap=16):
    """cells: (symbol, member or None). Returns the cards, $n labels above."""
    cards = []
    for i, (sym, member) in enumerate(cells):
        cw = w if member else 64
        s.text(x + cw / 2, y - 8, f'${i + 1}', 'cap b', 'middle', code=True)
        c = Card(x, y, sym, [(member, PTR)] if member else [], 'stack', w=cw)
        s.card(c)
        if member:
            s.dot(c.cx, c.bottom)
        else:
            s.text(c.cx, c.bottom + 16, t('値なし', 'none'), 'note', 'middle')
        cards.append(c)
        x += cw + gap
    return cards


def down(s, c, tx, ty):
    s.path(f'M{c.cx:.1f},{c.bottom:.1f} C{c.cx:.1f},{c.bottom + 30:.1f} {tx:.1f},{ty - 30:.1f} {tx:.1f},{ty - 1:.1f}')


# C.3 int x = 42;
s = Fig()
yc = s.code(MARGIN, MARGIN + 14, ['int x = 42;', '', "stmt : type IDENT '=' expr ';'", '         { $$ = new_var_decl($2, $1, $4); }'])
y = yc + 30
cells = stack_row(s, MARGIN, y, [('type', '<type>'), ('IDENT', '<name>'), ("'='", None), ('expr', '<node>'), ("';'", None)])
ty = cells[0].bottom + 60
tc = Card(MARGIN - 10, ty, 'Type', [('is_pointer', '0'), ('is_array', '0'), ('base_size', '4'), ('array_size', '0')], 'type', w=140)
s.card(tc)
down(s, cells[0], tc.cx, ty)
sx, sy, sw = s.strbox(cells[1].cx - 13, ty, ['x', '\\0'])
down(s, cells[1], sx + 13, sy)
ic = Card(cells[3].cx - 60, ty, 'NODE_INT_LIT', [('int_val', '42')], 'leaf', w=130)
s.card(ic)
down(s, cells[3], ic.cx, ty)
ay = tc.bottom + 20
vd = Card(MARGIN + 190, ay + 20, 'NODE_VAR_DECL', [('name', PTR), ('type', PTR), ('expr', PTR)], 'stmt', w=170)
s.card(vd)
s.text(vd.right + 12, vd.y + 15, t('$$（新しくできたノード）', '$$ (the new node)'), 'note')
for f, (tx, tyy), side in [('name', (sx + 30, sy + 24), 'l'), ('type', (tc.cx + 30, tc.bottom), 'l'), ('expr', (ic.cx, ic.bottom), 'r')]:
    ry = vd.row(f)
    px = vd.x if side == 'l' else vd.right
    s.dot(px, ry)
    ex = px - 40 if side == 'l' else px + 40
    s.path(f'M{px:.1f},{ry:.1f} C{ex:.1f},{ry:.1f} {tx:.1f},{tyy + 40:.1f} {tx:.1f},{tyy + 1:.1f}')
write_svg(next_name(), s)

# C.4 int f(int a) { return a; }
s = Fig()
yc = s.code(MARGIN, MARGIN + 14, ['int f(int a) { return a; }', '',
                                  "func_def : type IDENT '(' params ')' '{' stmts '}'"])
y = yc + 30
cells = stack_row(s, MARGIN, y, [('type', '<type>'), ('IDENT', '<name>'), ("'('", None), ('params', '<list>'),
                                 ("')'", None), ("'{'", None), ('stmts', '<list>'), ("'}'", None)], w=96, gap=12)
ty = cells[0].bottom + 60
tc = Card(MARGIN - 10, ty, 'Type', [('is_pointer', '0'), ('is_array', '0'), ('base_size', '4'), ('array_size', '0')], 'type', w=140)
s.card(tc)
down(s, cells[0], tc.cx, ty)
sx, sy, sw = s.strbox(cells[1].cx - 13 + 30, ty, ['f', '\\0'])
down(s, cells[1], sx + 13, sy)
for ci, node in [(3, Card(0, 0, 'NODE_IDENT', [('name', '"a"'), ('type', 'int')], 'leaf', w=130)),
                 (6, Card(0, 0, 'NODE_RETURN', [('expr', PTR)], 'stmt', w=130))]:
    c = cells[ci]
    lx, ly = c.cx - 34, ty
    dx_, dy_ = s.listcell(lx, ly)
    down(s, c, lx + 20, ly)
    node.x, node.y = lx - 10, ly + 24 + 40
    s.card(node)
    s.path(f'M{dx_:.1f},{dy_:.1f} C{dx_:.1f},{dy_ + 30:.1f} {node.cx:.1f},{node.y - 30:.1f} {node.cx:.1f},{node.y - 1:.1f}')
    if ci == 6:
        rid = Card(node.x, node.bottom + 40, 'NODE_IDENT', [('name', '"a"')], 'leaf', w=130)
        s.card(rid)
        s.dot(node.right, node.row('expr'))
        s.path(f'M{node.right:.1f},{node.row("expr"):.1f} C{node.right + 30:.1f},{node.row("expr"):.1f} {rid.cx:.1f},{rid.y - 30:.1f} {rid.cx:.1f},{rid.y - 1:.1f}')
s.text(tc.cx, tc.bottom + 18, t('使わずに捨てる', 'discarded'), 'note', 'middle')
s.text(MARGIN, s.maxy + 30, '$$ = new_func_def($2, $4, new_block($7));', 'src', code=True)
write_svg(next_name(), s)

# ---------------------------------------------------------------- C.5 string literal
s = Fig()
yc = s.code(MARGIN, MARGIN + 14, ['"hi"', '', 'primary : STRING_LIT   { $$ = new_string_lit($1.s, $1.n); }'])
y = yc + 30
s.text(MARGIN + 75, y - 8, t('lexer が入れた yylval.str（$1）', 'yylval.str set by the lexer ($1)'), 'note', 'middle')
st = Card(MARGIN, y, 'STRING_LIT', [('str.s', PTR), ('str.n', '3')], 'tok', w=150)
s.card(st)
nd = Card(MARGIN + 340, y, 'NODE_STRING_LIT', [('str_val', PTR), ('str_len', '3')], 'leaf', w=170)
s.card(nd)
s.text(nd.cx, y - 8, t('アクションが作るノード（$$）', 'node made by the action ($$)'), 'note', 'middle')
bx, by, bw = s.strbox(MARGIN + 210, st.bottom + 60, ['h', 'i', '\\0'])
s.dot(st.right, st.row('str.s'))
s.path(f'M{st.right:.1f},{st.row("str.s"):.1f} C{st.right + 40:.1f},{st.row("str.s"):.1f} {bx + 13:.1f},{by - 40:.1f} {bx + 13:.1f},{by - 1:.1f}')
s.dot(nd.x, nd.row('str_val'))
s.path(f'M{nd.x:.1f},{nd.row("str_val"):.1f} C{nd.x - 40:.1f},{nd.row("str_val"):.1f} {bx + bw - 13:.1f},{by - 40:.1f} {bx + bw - 13:.1f},{by - 1:.1f}')
s.text(bx + bw / 2, by + 42, t('lexer が malloc したバッファ（コピーしない）', 'buffer malloc\'d by the lexer (not copied)'), 'note', 'middle')
write_svg(next_name(), s)

print(f'wrote fig-C-1..{next_name.n} to', OUT)
