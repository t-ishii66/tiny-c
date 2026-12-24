"""Generate the LVar / Type / StrLit figures for Appendix B (symbol table and types).

Usage: python3 tools/diagrams/gen_symtab_cards.py [jp|en]

An LVar, Type or StrLit is drawn as a card with all of its fields. A dot on a
pointer field is the start of the arrow to what it points at. The stack
frame is drawn as a column of 8-byte slots, %rbp at the top.
Writes fig-B-*.svg to docs/images/diagrams/<lang>/ (default: jp).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardlib import *  # noqa: E402,F403

def LV(name, off, ty, glob='0'):
    return [('name', f'"{name}"'), ('offset', str(off)), ('type', ty), ('is_global', glob)]


next_name = Numbering('B')


RBP = (t('旧 %rbp', 'old %rbp'), 1, 'sys', '', '')

# ---------------------------------------------------------------- B.1 legend
s = Fig()
y = MARGIN
x = MARGIN
for title, cls, cap in [('LVar', 'lvar', t('変数 1 個', 'one variable')),
                        ('Type', 'type', t('型 1 個', 'one type')),
                        ('StrLit', 'strlit', t('文字列リテラル 1 個', 'one string literal'))]:
    c = Card(x, y, title, [], cls, w=120)
    s.card(c)
    s.text(x + 60, y + HH + 22, cap, 'cap', 'middle')
    x += 160
x += 40
dx = s.label(x, y + 11, 'locals')
s.text(x + 40, y + HH + 22, t('codegen.c の static 変数', 'static variable in codegen.c'), 'cap', 'middle')
s.text(x + 40, y + HH + 39, t('● から指す先へ矢印', 'arrow from ● to its target'), 'note', 'middle')
x += 200
s.frame(x, y, [('x', 1, 'var', '', '')], rbp=False)
s.text(x + SLOT_W / 2, y + HH + 22, t('スタックの 8 バイト 1 枠', 'one 8-byte stack slot'), 'cap', 'middle')
s.text(x + SLOT_W / 2, y + HH + 39, t('左の青字は %rbp からの位置', 'blue text: position from %rbp'), 'note', 'middle')
s.grow(x + SLOT_W + 40, 0)
write_svg(next_name(), s)

# ---------------------------------------------------------------- B.2 Type
s = Fig()
rows = [
    [('int x', '0', '0', '4', '0', '4'), ('int *p', '1', '0', '4', '0', '8'), ('int a[5]', '0', '1', '4', '5', '20')],
    [('char c', '0', '0', '1', '0', '1'), ('char *s', '1', '0', '1', '0', '8'), ('char b[8]', '0', '1', '1', '8', '8')],
]
y = MARGIN
for row in rows:
    x = MARGIN
    for code, ip, ia, bs, asz, size in row:
        s.text(x + CW / 2, y + 14, code, 'src', 'middle', code=True)
        c = Card(x, y + 26, 'Type', [('is_pointer', ip), ('is_array', ia), ('base_size', bs), ('array_size', asz)], 'type')
        s.card(c)
        s.text(x + CW / 2, c.bottom + 18, f'type_size = {size}', 'note', 'middle', code=True)
        x += CW + 50
    y = c.bottom + 44
write_svg(next_name(), s)

# ---------------------------------------------------------------- B.3 locals
# B.3.1 one variable, with the offset drawn as a dashed line to its slot
s = Fig()
yc = s.code(MARGIN, MARGIN + 14, ['int x = 1;'])
cy = yc + 14
cards = s.chain(MARGIN, cy, 'locals', [LV('x', 8, 'int')])
fx = cards[-1].right + 120
s.frame(fx, cy, [RBP, ('x', 1, 'var', '-8(%rbp)', '')])
oy = cards[0].row('offset')
s.dot(cards[0].right, oy)
s.links.append(f'<path d="M{cards[0].right:.1f},{oy:.1f} H{cards[0].right + 30:.1f} V{cy + SLOT_H * 1.5:.1f} H{fx - 76:.1f}" class="dash" marker-end="url(#o)"/>')
s.text(cards[0].right + 36, oy + 18, t('offset 8 は -8(%rbp) のこと', 'offset 8 means -8(%rbp)'), 'note')
write_svg(next_name(), s)

# B.3.2 two variables: the newest is at the head
s = Fig()
yc = s.code(MARGIN, MARGIN + 14, ['int x = 1;', 'int y = 2;'])
cy = yc + 14
cards = s.chain(MARGIN, cy, 'locals', [LV('y', 16, 'int'), LV('x', 8, 'int')])
fx = cards[-1].right + 110
s.frame(fx, cy, [RBP, ('x', 1, 'var', '-8(%rbp)', ''), ('y', 1, 'var', '-16(%rbp)', '')])
write_svg(next_name(), s)

# B.3.3 different types: slot size comes from type_size, rounded up to 8
s = Fig()
yc = s.code(MARGIN, MARGIN + 14, ['int x = 1;', 'char *p = "hi";', 'int a[5];'])
cy = yc + 14
cards = s.chain(MARGIN, cy, 'locals', [LV('a', 40, 'int[5]'), LV('p', 16, 'char *'), LV('x', 8, 'int')])
fx = cards[-1].right + 110
s.frame(fx, cy, [RBP,
                 ('x', 1, 'var', '-8(%rbp)', t('4 バイト → 8', '4 bytes → 8')),
                 ('p', 1, 'var', '-16(%rbp)', t('8 バイト', '8 bytes')),
                 ('a', 3, 'var', '-40(%rbp)', t('20 バイト → 24', '20 bytes → 24'))])
s.text(fx + SLOT_W + 10, cy + SLOT_H * 6 - 6, t('a[0] が一番下、a[4] が上', 'a[0] at the bottom, a[4] at the top'), 'note')
write_svg(next_name(), s)

# B.3.4 parameters are added first
s = Fig()
yc = s.code(MARGIN, MARGIN + 14, ['int f(int a, char *s) {', '    int x = 1;', '    ...'])
cy = yc + 14
cards = s.chain(MARGIN, cy, 'locals', [LV('x', 24, 'int'), LV('s', 16, 'char *'), LV('a', 8, 'int')])
fx = cards[-1].right + 110
s.frame(fx, cy, [RBP,
                 ('a', 1, 'var', '-8(%rbp)', t('%edi から書く', 'written from %edi')),
                 ('s', 1, 'var', '-16(%rbp)', t('%rsi から書く', 'written from %rsi')),
                 ('x', 1, 'var', '-24(%rbp)', '')])
write_svg(next_name(), s)

# B.3.5 globals: a separate list, no slot in the frame
s = Fig()
yc = s.code(MARGIN, MARGIN + 14, ['int g;', 'int main() {', '    int x = 1;', '    return g + x;', '}'])
cy = yc + 14
gc = s.chain(MARGIN, cy, 'globals', [LV('g', 0, 'int', '1')])
lc = s.chain(MARGIN, gc[0].bottom + 30, 'locals', [LV('x', 8, 'int')])
fx = max(gc[-1].right, lc[-1].right) + 110
bx = fx
s.body.append(f'<rect x="{bx}" y="{cy}" width="{SLOT_W}" height="{SLOT_H}" fill="#f4f6f8" stroke="#718096" stroke-width="1.5"/>')
s.text(bx + SLOT_W / 2, cy + SLOT_H / 2 + 4, 'g', 'cap', 'middle', code=True)
s.text(bx - 8, cy + SLOT_H / 2 + 4, 'g(%rip)', 'off', 'end', code=True)
s.text(bx + SLOT_W + 10, cy + SLOT_H / 2 + 4, t('.bss に置く（名前で指す）', 'in .bss (found by name)'), 'note')
s.frame(fx, lc[0].y, [RBP, ('x', 1, 'var', '-8(%rbp)', '')])
write_svg(next_name(), s)

# ---------------------------------------------------------------- B.4 block scope
SCOPE_CODE = ['int main() {', '    int x = 1;', '    { int a = 2; }', '    { int b = 3; }', '    return x;', '}']


def scope_code(s, mark):
    """Draw SCOPE_CODE with a ▶ in the margin at line `mark` (a float puts it between lines)."""
    yc = s.code(MARGIN + 18, MARGIN + 14, SCOPE_CODE)
    s.text(MARGIN, MARGIN + 14 + 18 * mark, '▶', 'src', code=True)
    return yc


def scope_fig(mark, items, top_to, slots, sizes):
    s = Fig()
    yc = scope_code(s, mark)
    cy = yc + 60
    cards = s.chain(MARGIN, cy, 'locals', items)
    if top_to is not None:
        c = cards[top_to]
        lx = c.cx - 60
        dx = s.label(lx, cy - 34, 'scope_top[2]')
        s.path(f'M{dx:.1f},{cy - 34:.1f} H{c.cx + 30:.1f} V{cy - 1:.1f}')
    fx = cards[-1].right + 110
    rects = s.frame(fx, cy, slots)
    s.text(fx + SLOT_W / 2, cy + sum(h for _, h in rects) + 22, sizes, 'note', 'middle', code=True)
    return s, cards


# B.4.1 inside the first inner block
s, _ = scope_fig(2, [LV('a', 16, 'int'), LV('x', 8, 'int')], 1,
                 [RBP, ('x', 1, 'var', '-8(%rbp)', ''), ('a', 1, 'var', '-16(%rbp)', '')],
                 'frame_size = 16, max_frame_size = 16')
write_svg(next_name(), s)

# B.4.2 after leaving the first inner block: locals is cut back to x
s = Fig()
yc = scope_code(s, 2.5)   # between the two inner blocks
cy = yc + 60
dot_x = s.label(MARGIN, cy + HH / 2, 'locals')
x0 = dot_x + 40
ca = Card(x0, cy, 'LVar', LV('a', 16, 'int') + [('next', PTR)], 'lvar', faded=True)
cx_ = Card(x0 + CW + GAP, cy, 'LVar', LV('x', 8, 'int') + [('next', 'NULL')], 'lvar')
s.card(ca)
s.card(cx_)
ny = ca.row('next')
s.dot(ca.right - 10, ny, True)
s.arrow(ca.right - 10, ny, cx_.x - 1, ny, True)
s.path(f'M{dot_x:.1f},{cy + HH / 2:.1f} H{dot_x + 16:.1f} V{cy - 26:.1f} H{cx_.cx:.1f} V{cy - 1:.1f}')
s.text(ca.cx, ca.bottom + 18, t('どこからもたどれない', 'no longer reachable'), 'note', 'middle')
fx = cx_.right + 110
rects = s.frame(fx, cy, [RBP, ('x', 1, 'var', '-8(%rbp)', ''), ('', 1, 'free', '-16(%rbp)', t('空き', 'free'))])
s.text(fx + SLOT_W / 2, cy + sum(h for _, h in rects) + 22, 'frame_size = 8, max_frame_size = 16', 'note', 'middle', code=True)
write_svg(next_name(), s)

# B.4.3 inside the second inner block: b reuses a's slot
s, _ = scope_fig(3, [LV('b', 16, 'int'), LV('x', 8, 'int')], 1,
                 [RBP, ('x', 1, 'var', '-8(%rbp)', ''), ('b', 1, 'var', '-16(%rbp)', t('a と同じ場所', 'same slot as a'))],
                 'frame_size = 16, max_frame_size = 16')
write_svg(next_name(), s)

# B.4.4 shadowing: the inner x is found first
s = Fig()
code = ['int main() {', '    int x = 1;', '    { int x = 2; return x; }', '}']
yc = s.code(MARGIN, MARGIN + 14, code)
cy = yc + 60
cards = s.chain(MARGIN, cy, 'locals', [LV('x', 16, 'int'), LV('x', 8, 'int')])
c = cards[1]
dx = s.label(c.cx - 60, cy - 34, 'scope_top[2]')
s.path(f'M{dx:.1f},{cy - 34:.1f} H{c.cx + 30:.1f} V{cy - 1:.1f}')
s.text(cards[0].cx, cards[0].bottom + 18, t('内側の x（find_var が先に見つける）', 'inner x (find_var finds it first)'), 'note', 'middle')
s.text(cards[1].cx, cards[1].bottom + 18, t('外側の x', 'outer x'), 'note', 'middle')
fx = cards[-1].right + 110
s.frame(fx, cy, [RBP, ('x', 1, 'var', '-8(%rbp)', t('外側', 'outer')), ('x', 1, 'var', '-16(%rbp)', t('内側', 'inner'))])
write_svg(next_name(), s)

# ---------------------------------------------------------------- B.5 Node and LVar share one Type
s = Fig()
yc = s.code(MARGIN, MARGIN + 14, ['char *p = "hi";'])
cy = yc + 16
nd = Card(MARGIN, cy, 'NODE_VAR_DECL', [('name', '"p"'), ('type', PTR), ('expr', PTR)], 'stmt', w=170)
lv = Card(MARGIN + 170 + 150, cy, 'LVar', LV('p', 8, PTR) + [('next', 'NULL')], 'lvar')
ty = Card(MARGIN + 170 + 20, cy + 150, 'Type', [('is_pointer', '1'), ('is_array', '0'), ('base_size', '1'), ('array_size', '0')], 'type')
sl = Card(MARGIN, cy + 150, 'NODE_STRING_LIT', [('str_val', '"hi"'), ('str_len', '3')], 'leaf', w=170)
for c in (nd, lv, ty, sl):
    s.card(c)
s.dot(nd.right, nd.row('type'))
s.path(f'M{nd.right:.1f},{nd.row("type"):.1f} C{nd.right + 30:.1f},{nd.row("type"):.1f} {ty.cx - 20:.1f},{ty.y - 40:.1f} {ty.cx - 20:.1f},{ty.y - 1:.1f}')
s.dot(lv.x, lv.row('type'))
s.path(f'M{lv.x:.1f},{lv.row("type"):.1f} C{lv.x - 30:.1f},{lv.row("type"):.1f} {ty.cx + 20:.1f},{ty.y - 40:.1f} {ty.cx + 20:.1f},{ty.y - 1:.1f}')
s.dot(nd.x, nd.row('expr'))
s.path(f'M{nd.x:.1f},{nd.row("expr"):.1f} C{nd.x - 20:.1f},{nd.row("expr"):.1f} {sl.x + 30:.1f},{sl.y - 40:.1f} {sl.x + 30:.1f},{sl.y - 1:.1f}')
s.text(nd.cx, nd.y - 6, t('parser が作る', 'made by the parser'), 'note', 'middle')
s.text(lv.cx, lv.y - 6, t('codegen の add_local が作る', 'made by add_local in codegen'), 'note', 'middle')
s.text(ty.cx, ty.bottom + 18, t('parser の type 規則が 1 個作る', 'made once by the parser\'s type rule'), 'note', 'middle')
write_svg(next_name(), s)

# ---------------------------------------------------------------- B.6 string literal table
s = Fig()
yc = s.code(MARGIN, MARGIN + 14, ['char *s = "hi";', 'char *t = "ok";'])
cy = yc + 16
cards = s.chain(MARGIN, cy, 'strs',
                [[('str', '"ok"'), ('len', '3'), ('label', '1')],
                 [('str', '"hi"'), ('len', '3'), ('label', '0')]],
                title='StrLit', cls='strlit')
ax = cards[-1].right + 50
s.asm(ax, cy, ['  .section .rodata', '.LS1:', '  .byte 111, 107, 0', '.LS0:', '  .byte 104, 105, 0'])
s.text(MARGIN, cards[0].bottom + 30, t('"hi" を読む式が出す命令:', 'emitted where "hi" is read:'), 'note')
s.text(MARGIN + 180, cards[0].bottom + 30, 'leaq .LS0(%rip), %rax', 'cap', code=True)
write_svg(next_name(), s)

print(f'wrote fig-B-1..{next_name.n} to', OUT)
