"""Layout figure for section 8.1.1: a struct with array members.

Usage: python3 drafts/ch08_struct/tools/gen_layout_ch08.py
Writes drafts/ch08_struct/images/fig-8-2.svg. Each member starts on an
8-byte slot boundary, but the elements of an array member are packed by
their own size (int: 4 bytes, char: 1 byte).
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'images', 'fig-8-2.svg')
FONT = "'Hiragino Sans','Hiragino Kaku Gothic ProN','Noto Sans JP','Yu Gothic',Meiryo,sans-serif"

W, H = 716, 250
X0, BW = 110, 18            # x of offset 0, width of one byte
Y, RH = 110, 44             # top and height of the memory row
o = []
a = o.append


def bx(off):
    return X0 + off * BW


a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{FONT}" font-size="14" fill="#1a202c">')
a('''  <style>
    .mem  { fill: #eef3fb; stroke: #4a6fa5; stroke-width: 1.5; }
    .byte { stroke: #4a6fa5; stroke-width: 0.8; stroke-opacity: 0.35; }
    .elem { fill: none; stroke: #4a6fa5; stroke-width: 2.5; }
    .code { font-family: SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace; }
    .addr { font-size: 12px; fill: #718096; }
    .off  { font-size: 12px; fill: #b86b14; font-weight: bold; }
    .note { font-size: 13px; fill: #2d3748; }
    .dim  { font-size: 12px; fill: #718096; }
    .pad  { fill: url(#hatch); stroke: #a0aec0; stroke-width: 1.5; stroke-dasharray: 5 4; }
    .bytep { stroke: #a0aec0; stroke-width: 0.8; stroke-opacity: 0.5; }
  </style>
  <defs>
    <pattern id="hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <rect width="8" height="8" fill="#f7f8fa"/>
      <line x1="0" y1="0" x2="0" y2="8" stroke="#d5dbe3" stroke-width="3"/>
    </pattern>
  </defs>''')
a(f'  <rect width="{W}" height="{H}" fill="#ffffff"/>')
a('  <text class="code" x="20" y="28" font-size="13">struct Buf { char tag; int vals[3]; char name[5]; };</text>')


def cell(off, n, label=None, size=12):
    """A used cell of n bytes starting at off."""
    x = bx(off)
    a(f'  <rect class="mem" x="{x}" y="{Y}" width="{n * BW}" height="{RH}"/>')
    for i in range(1, n):
        a(f'  <line class="byte" x1="{x + i * BW}" y1="{Y}" x2="{x + i * BW}" y2="{Y + RH}"/>')
    if label:
        a(f'  <text class="code" x="{x + n * BW / 2}" y="{Y + 27}" text-anchor="middle" font-weight="bold" '
          f'font-size="{size}" stroke="#eef3fb" stroke-width="5" paint-order="stroke">{label}</text>')


def pad(off, n, label=None):
    x = bx(off)
    a(f'  <rect class="pad" x="{x}" y="{Y}" width="{n * BW}" height="{RH}"/>')
    for i in range(1, n):
        a(f'  <line class="bytep" x1="{x + i * BW}" y1="{Y}" x2="{x + i * BW}" y2="{Y + RH}"/>')
    if label:
        a(f'  <text class="dim" x="{x + n * BW / 2}" y="{Y + 27}" text-anchor="middle" '
          f'stroke="#f7f8fa" stroke-width="5" paint-order="stroke">{label}</text>')


def elem(off, n):
    a(f'  <rect class="elem" x="{bx(off)}" y="{Y}" width="{n * BW}" height="{RH}"/>')


# offsets: member starts in orange, element starts in grey
a('  <text class="addr" x="20" y="100">オフセット</text>')
for off, cls in ((0, 'off'), (8, 'off'), (12, 'addr'), (16, 'addr'), (24, 'off'), (32, 'off')):
    a(f'  <text class="{cls}" x="{bx(off)}" y="100" text-anchor="middle">{off}</text>')

# tag: 1 byte, then the rest of its slot
cell(0, 1)
pad(1, 7, '余り')
# vals: three ints packed 4 bytes apart, then 4 unused bytes
for i in range(3):
    cell(8 + 4 * i, 4, f'vals[{i}]', 11)
    elem(8 + 4 * i, 4)
pad(20, 4)
# name: five chars packed 1 byte apart, then 3 unused bytes
for i in range(5):
    cell(24 + i, 1, str(i), 11)
    elem(24 + i, 1)
pad(29, 3)

# slot boundaries
for off in (8, 16, 24):
    a(f'  <line stroke="#4a6fa5" stroke-width="2" x1="{bx(off)}" y1="{Y - 4}" x2="{bx(off)}" y2="{Y + RH + 2}"/>')

# member names under the row
for name, off, n in (('tag', 0, 1), ('vals', 8, 12), ('name', 24, 5)):
    a(f'  <text class="code" x="{bx(off) + n * BW / 2}" y="{Y + RH + 24}" text-anchor="middle" font-size="13">{name}</text>')

a('  <text class="note" x="20" y="210">メンバの先頭（<tspan class="code">tag</tspan> 0、<tspan class="code">vals</tspan> 8、<tspan class="code">name</tspan> 24）は、区画の境目に揃う。サイズは 32 バイト</text>')
a('  <text class="note" x="20" y="232">配列の中の要素は詰めて並ぶ: <tspan class="code">vals</tspan> は 4 バイトずつ（8、12、16）、<tspan class="code">name</tspan> は 1 バイトずつ（24〜28）</text>')
a('</svg>')
open(OUT, 'w', encoding='utf-8').write('\n'.join(o) + '\n')
print('wrote fig-8-2.svg', W, H)
