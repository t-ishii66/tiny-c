![](../../images/play-appendix-b-sorting.png)

# 付録B — シンボルテーブル `LVar` と型 `Type`

codegen は、変数の名前を見るたびにシンボルテーブルを引き、「その変数はスタックのどこにあり、何の型か」を知る。その 1 件分が `LVar` で、型を表すのが `Type` だ。文字列リテラルも、`StrLit` という表に 1 件ずつ登録する。

この付録では、とても短いコードごとに、codegen が作る `LVar` の鎖と、スタックフレームの様子を図で示す。扱うのは第7章の最終形（`steps/ch07/src/`）だ。

## B.1 図の読み方

`struct Type` は `ast.h` に、`struct LVar` と `struct StrLit` は `codegen.c` にある。`LVar` と `StrLit` は codegen の中だけで使い、AST からは指さない。

```c
/* ast.h */
struct Type {
    int is_pointer;   /* ポインタなら 1 */
    int is_array;     /* 配列なら 1 */
    int base_size;    /* 1（char）か 4（int） */
    int array_size;   /* 配列の要素数 */
};

/* codegen.c */
struct LVar {
    char *name;       /* 変数名 */
    int offset;       /* -offset(%rbp) が変数の場所 */
    Type *type;       /* 変数の型 */
    int is_global;    /* グローバル変数なら 1 */
    LVar *next;       /* 次の LVar。最後なら NULL */
};

struct StrLit {
    char *str;        /* 文字列の中身 */
    int len;          /* バイト数（最後の \0 を含む） */
    int label;        /* .LS0、.LS1 の番号 */
    StrLit *next;     /* 次の StrLit。最後なら NULL */
};

static LVar *locals;   /* いま見えているローカル変数の鎖の先頭 */
static LVar *globals;  /* グローバル変数の鎖の先頭 */
static StrLit *strs;   /* 文字列リテラルの鎖の先頭 */
```

`LVar` も `StrLit` も、`next` でつないだ鎖にする。`locals`、`globals`、`strs` が、それぞれの鎖の先頭を指す。`LVar` は B.3〜B.5、`StrLit` は B.6 で使う。

![図の読み方: 上段は部品。紫の箱は LVar（変数 1 個）、緑の箱は Type（型 1 個）、桃色の箱は StrLit（文字列リテラル 1 個）、青い枠はスタックの 8 バイト 1 枠で、左の青字は %rbp からの位置。下段は codegen.c の static 変数 locals、globals、strs で、それぞれ LVar の鎖、LVar の鎖、StrLit の鎖の先頭を指す](../../images/diagrams/jp/fig-B-1.svg)

- 箱には、その構造体のフィールドをすべて書く。● はポインタで、矢印がその指す先だ。
- `LVar` の `type` は `Type` を指すポインタだが、B.3 と B.4 では矢印の先を描かず、`int` や `char *` のように型の名前で書く。
- スタックフレームは、上が `%rbp`（アドレスの大きい側）で、下へ 8 バイトずつ枠が並ぶ（3.2.2）。

## B.2 型

![int x、int *p、int a[5]、char c、char *s、char b[8] の Type。int は base_size 4、char は base_size 1。ポインタは is_pointer 1、配列は is_array 1 と array_size。箱の下は、その Type を type_size に渡したときの値で、それぞれ 4、8、20、1、8、8](../../images/diagrams/jp/fig-B-2.svg)

`Type` は、パーサが宣言の型の部分（`int`、`char *` など）を読んだときに 1 個作る（6.1.3）。

- `base_size` は、`int` か `char` かを表す。ポインタと配列では、**指す先の 1 要素** の大きさになる。`*p` や `a[i]` で読み書きする幅がこれだ。
- 変数そのものの大きさは、`Type` のフィールドには持たない。`ast.c` の関数 `type_size` が、4 つのフィールドからそのつど計算する。ポインタはいつも 8（アドレスだから）、配列は `base_size` × `array_size` だ。図の箱の下の `type_size(t)` は、その `Type` を `t` として渡したときに返る値だ。

```c
/* ast.c */
int type_size(Type *t) {
    if (!t) return 8;                                     /* 型がないときの用心。tiny-c ではここには来ない */
    if (t->is_pointer) return 8;                          /* ポインタはアドレスなので 8 */
    if (t->is_array) return t->base_size * t->array_size; /* 配列は 1 要素 × 要素数 */
    return t->base_size;                                  /* int は 4、char は 1 */
}
```

## B.3 ローカル変数

### B.3.1 変数 1 個

![int x = 1; の後。locals が LVar x（offset 8、type int、is_global 0、next NULL）を指す。offset 8 は、スタックフレームの -8(%rbp) の枠のこと](../../images/diagrams/jp/fig-B-3.svg)

`int x = 1;` を見ると、codegen の `add_local` が `LVar` を 1 個作り、`locals` の鎖の先頭につなぐ。`offset` が 8 なら、`x` の場所は `-8(%rbp)` だ。以後、式の中に `x` が出てくるたびに、`find_var` がこの `LVar` を見つけ、`leaq -8(%rbp), %rax` でアドレスを求める（6.2.4.1）。

> **Alice**: `offset` は 8 なのに、場所は `-8(%rbp)`？ マイナスはどこへ行ったの？
>
> **Bob**: `offset` は「%rbp から下へ何バイトか」を覚えているだけ。マイナスは使うときに付けるんだ。
>
> **Alice**: 地下 8 階、みたいなものね。

### B.3.2 変数 2 個

![int x = 1; int y = 2; の後。locals → y（offset 16）→ x（offset 8）→ NULL。フレームは -8(%rbp) が x、-16(%rbp) が y](../../images/diagrams/jp/fig-B-4.svg)

- 新しい変数は、鎖の **先頭** につく。`locals` から順にたどると、後に宣言した変数から見つかる。
- `offset` は、それまでに割り当てたバイト数の合計（`frame_size`）だ。1 個目は 8、2 個目は 16 になる。

### B.3.3 型が違う変数

![int x = 1; char *p = "hi"; int a[5]; の後。locals → a（offset 40、int[5]）→ p（offset 16、char *）→ x（offset 8、int）。フレームは x が 8 バイト、p が 8 バイト、a が 24 バイトで、a[0] は一番下の -40(%rbp)](../../images/diagrams/jp/fig-B-5.svg)

枠の大きさは `type_size` を 8 の倍数に切り上げた値だ。`int` は 4 バイトだが 8 バイトの枠を使い、`int a[5]` は 20 バイトを 24 バイトに切り上げる。

配列の `offset` は、配列の **一番下**（アドレスの一番小さい所）を指す。そこが `a[0]` で、`a[1]` 以降は上（アドレスの大きい方）へ並ぶ。

### B.3.4 仮引数

![int f(int a, char *s) { int x = 1; ... } で x の宣言の後。locals → x（offset 24）→ s（offset 16、char *）→ a（offset 8）。フレームは a に %edi、s に %rsi から書き込む](../../images/diagrams/jp/fig-B-6.svg)

仮引数も、ふつうのローカル変数と同じ `LVar` になる。`gen_func` が本体より先に、仮引数を左から順に `add_local` するので、`a` が 8、`s` が 16 だ。そのあとすぐ、レジスタで渡された値を自分の枠へ書き込む（5.3.4）。

### B.3.5 グローバル変数

![int g; int main() { int x = 1; return g + x; } で x の宣言の後。globals → g（offset 0、is_global 1）、locals → x（offset 8）。g は .bss に置き、g(%rip) で名前で指す。x はフレームの -8(%rbp)](../../images/diagrams/jp/fig-B-7.svg)

- グローバル変数は、別の鎖 `globals` に入る。`codegen` が関数を処理する前に、プログラム中のグローバル変数を全部登録しておく。
- `is_global` が 1 の `LVar` は、`offset` を使わない。場所はスタックではなく `.bss` で、アドレスは `leaq g(%rip), %rax` のように名前で求める（6.3 節）。
- `find_var` は `locals` を先に、`globals` を後に探す。同じ名前があれば、ローカル変数が勝つ。

## B.4 ブロックスコープ（第7章）

スコープは、「この名前は、どの変数のことか」を決める仕組みだ。同じ `x` と書いても、どのブロックの中で書いたかで、指す変数が変わる。次のプログラムでは、`x` を書いた 5 か所（①〜⑤）で、見つかる `x` が入れ替わっていく。

```c
int x;                    /* グローバルの x */
int main() {
    x = 1;                /* ① */
    {
        int x = 20;
        x = x + 1;        /* ② */
        {
            int x = 300;
            x = x + 1;    /* ③ */
        }
        x = x + 1;        /* ④ */
    }
    return x;             /* ⑤ 1 を返す */
}
```

以下の図では、左の ▶ が、いま処理している行だ。右に `locals` と `globals` の鎖を描き、`x` を探して見つかる `LVar` を橙の枠で囲む。探すときは `locals` の鎖を先頭からたどり、なければ `globals` の鎖をたどる。下の箱は、そのとき codegen が `x` のアドレスとして出す命令だ。

### B.4.1 ① ブロックの外

![① x = 1; の時点。locals は NULL。globals → グローバルの x（is_global 1）。グローバルの x が見つかり、leaq x(%rip), %rax を出す](../../images/diagrams/jp/fig-B-8.svg)

まだローカル変数は 1 つもない。`locals` が `NULL` なので、`globals` の鎖でグローバルの `x` が見つかる。

### B.4.2 ② ブロックに入る

![② ブロックの中の x = x + 1; の時点。locals → ブロックの x（offset 8）。ブロックの x が見つかり、leaq -8(%rbp), %rax を出す。グローバルの x はたどられない](../../images/diagrams/jp/fig-B-9.svg)

`int x = 20;` で、ブロックの `x` が `locals` の鎖につく。`locals` の鎖で見つかるので、`globals` まではたどらない。グローバルの `x` は、消えたのではなく **隠れた** だけだ。

### B.4.3 ③ もう 1 段内側のブロック

![③ 内側のブロックの x = x + 1; の時点。locals → 内側の x（offset 16）→ ブロックの x（offset 8）。scope_top[3] はブロックの x を指す。先頭の内側の x が見つかり、leaq -16(%rbp), %rax を出す](../../images/diagrams/jp/fig-B-10.svg)

内側の `{` に入るとき、そのときの鎖の先頭（ブロックの `x`）を `scope_top[3]` に覚えておく。`int x = 300;` で、内側の `x` が鎖の先頭につく。先頭から探すので内側の `x` が先に見つかり、ブロックの `x` はその後ろに隠れる。

### B.4.4 ④ 内側のブロックを抜ける

![④ 内側のブロックを抜けた後の x = x + 1; の時点。locals は内側の x を飛ばして、ブロックの x を直接指す。内側の x はどこからもたどれない。ブロックの x が見つかり、leaq -8(%rbp), %rax を出す](../../images/diagrams/jp/fig-B-11.svg)

`}` で、`locals` を ③ で覚えておいた `scope_top[3]`（ブロックの `x`）に戻す。内側の `x` は鎖からたどれなくなり、② と同じブロックの `x` が見つかる。

### B.4.5 ⑤ 外側のブロックも抜ける

![⑤ return x; の時点。locals は NULL に戻り、ブロックの x はどこからもたどれない。グローバルの x が見つかり、leaq x(%rip), %rax を出す](../../images/diagrams/jp/fig-B-12.svg)

外側の `}` で、`locals` はブロックに入る前の `NULL` に戻り、① と同じグローバルの `x` が見つかる。② から ④ で足したのはローカル変数の `x` なので、グローバルの `x` は 1 のままだ。このプログラムは 1 を返す。

### B.4.6 兄弟ブロックが枠を使い回す

スコープを抜けると `frame_size` も戻るので、並んだブロックどうしは同じ枠を使い回す。

```c
int main() {
    int x = 1;
    { int a = 2; }
    { int b = 3; }
    return x;
}
```

![2 つ目のブロックの中。locals → b（offset 16）→ x。scope_top[2] が x を指す。b は、1 つ目のブロックの a と同じ -16(%rbp) の枠を使う。frame_size = 16、max_frame_size = 16](../../images/diagrams/jp/fig-B-13.svg)

1 つ目のブロックを抜けた時点で、`frame_size` は 8 に戻っている。2 つ目のブロックの `int b` は 8 から数えるので、`a` と同じ `offset` 16 になる。変数は 3 個でも、フレームは 16 バイトで足りる。

## B.5 `Node` と `LVar` は同じ `Type` を指す

![char *p = "hi"; のとき。パーサが作る NODE_VAR_DECL の type と、codegen の add_local が作る LVar の type が、同じ Type（is_pointer 1、base_size 1）を指す。NODE_VAR_DECL の expr は NODE_STRING_LIT を指す](../../images/diagrams/jp/fig-B-14.svg)

`Type` を作るのはパーサで、`NODE_VAR_DECL` の `type` に入れる（付録A の A.3.2）。codegen はその宣言を処理するときに、同じポインタを `LVar` の `type` にコピーする。`Type` は 1 個のまま、2 か所から指される。

変数でない式の型は、シンボルテーブルにない。codegen の `expr_type` が、式の形から求める（6.1.10）。

| 式 | `expr_type` が返す型 |
| --- | --- |
| 変数 `x` | `find_var` で見つけた `LVar` の `type` |
| 整数・文字リテラル | `int` |
| 文字列リテラル | `char *` |
| `&x` | `x` を指すポインタ（`x` が `int` なら `int *`） |
| `*p`、`a[i]` | 指す先の 1 要素の型（`p` が `char *` なら `char`、`a` が `int a[5]` なら `int`） |
| `x = …` | 左辺の型 |
| 二項演算、関数呼び出し | `int` |

## B.6 文字列リテラルの表 `StrLit`

文字列リテラルの中身は、スタックではなく `.rodata` に置く。codegen は、式の中で文字列リテラルに出会うたびに、それを `StrLit` の鎖 `strs` に登録し、ラベル番号を割り当てる。`struct StrLit` のソースは B.1 に載せた。

![char *s = "hi"; char *t = "ok"; の後。strs → "ok"（len 3、label 1）→ "hi"（len 3、label 0）→ NULL。.rodata には鎖の順に .LS1 と .LS0 が並ぶ。"hi" を読む式は leaq .LS0(%rip), %rax を出す](../../images/diagrams/jp/fig-B-15.svg)

`char *s = "hi";` を例に、codegen が右辺の `"hi"`（`NODE_STRING_LIT`）を処理するところを追う。

1. `add_string` が、`"hi"` の `StrLit` を作って `strs` の鎖の先頭につなぎ、ラベル番号 0 を返す。
2. codegen は、その番号で `leaq .LS0(%rip), %rax` を出す。`"hi"` の値は文字列そのものではなく、文字列が置かれる場所のアドレスだ。このアドレスが `s` に入る。
3. この時点では、`.LS0` というラベルも、`"hi"` の中身も、まだどこにも書いていない。名前だけ先に使っておけば、実際の場所はアセンブラとリンカが後で決める。

続く `char *t = "ok";` でも同じことが起き、`"ok"` はラベル番号 1（`.LS1`）になる。

- 中身は、すべての関数を出し終えてから、鎖をたどって `.rodata` にまとめて書く（6.3.6）。鎖は新しいものが先頭なので、`.LS1` が `.LS0` より前に出るが、ラベルで指すので順番は関係ない。
- 同じ文字列が 2 回出てきても、別の `StrLit` になる。まとめる処理はしていない。
- `str` が指すのは、`NODE_STRING_LIT` の `str_val` と同じバッファだ（付録C の C.5）。

## B.7 一覧

`LVar` のフィールドと、それが加わった章。

| フィールド | 中身 | 章 |
| --- | --- | --- |
| `name` | 変数名 | 3 |
| `offset` | `-offset(%rbp)` が変数の場所。グローバル変数では使わない | 3 |
| `next` | 鎖の次の `LVar` | 3 |
| `type` | 変数の型（`Type` へのポインタ） | 6 |
| `is_global` | グローバル変数なら 1 | 6 |

シンボルテーブルを扱う `codegen.c` の static 変数。

| 変数 | 中身 | 章 |
| --- | --- | --- |
| `locals` | いま見えているローカル変数の鎖の先頭 | 3 |
| `frame_size` | いま割り当てているバイト数。次の `offset` になる | 3 |
| `globals` | グローバル変数の鎖の先頭 | 6 |
| `scope_top` | ブロックに入ったときの `locals` | 7 |
| `frame_save` | ブロックに入ったときの `frame_size` | 7 |
| `scope_depth` | いま何段目のスコープにいるか | 7 |
| `max_frame_size` | `frame_size` の最大値。プロローグの `subq` に使う | 7 |

シンボルテーブルを扱う関数。

| 関数 | すること |
| --- | --- |
| `add_local` | 今のブロックで重複がないか調べ、枠を割り当て、`LVar` を `locals` の先頭につなぐ |
| `add_global` | `LVar` を `globals` の先頭につなぐ |
| `find_var` | `locals`、`globals` の順に名前を探す |
| `enter_scope` | `locals` と `frame_size` を退避する |
| `exit_scope` | 退避した `locals` と `frame_size` を戻す |
| `add_string` | `StrLit` を `strs` の先頭につなぎ、ラベル番号を返す（第6章） |

第3章から第5章までは、`LVar` は `name`、`offset`、`next` だけで、探す関数は `offset` を返す `find_local` だった（3.2.3）。

---

**次へ:** [付録C — `%union` と値スタック](c_union.md)
