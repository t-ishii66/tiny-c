# 6.2 lvalue と rvalue ── `gen_addr` の世界

![](../../images/play-ch06-02-toy-tea.png)

`x = 5` の左辺と右辺、`*p = 10` の左辺と右辺、`a[i]` ── これらを統一的に扱える視点が **lvalue / rvalue** だ。第6章の codegen はこの2つを別々の関数で計算する。

## 6.2.1 復習: rvalue は第5章までの世界

第6章の表紙で導入したように、判別の本質は **「アドレスを持つかどうか」** だ:

- **rvalue** ── アドレスを持たない、ただの値（`42`、`x + 1`、`f(2)` など）
- **lvalue** ── アドレスを持つ場所（`x`、`*p`、`a[i]` など）

第5章までの `gen_expr` は「**式の値** を `%eax`（または `%rax`）に置く」ことが約束だった。`x + 1` でも `f(2)` でも `42` でも、終わったあと `%eax` に値が保持されている ── これが rvalue（アドレスは関係なく、値だけ）。

第3章で唯一 lvalue っぽい操作があった: `NODE_ASSIGN` で `IDENT` の場合に `find_local(name)` でオフセットを求めて `movl %eax, -off(%rbp)` で書き込む、という流れ。これは **「変数という lvalue 限定」** の特殊処理だった。

第6章では **アドレスを持つ場所**（= lvalue）が増える:

- `x` （変数のスロットのアドレス、第3章から）
- `*p` （p が指す先のメモリ、新登場）
- `a[i]` （配列の i 番目要素のアドレス、新登場）

これらすべてを「**アドレスを計算する関数**」で扱いたい。それが **`gen_addr`** だ。

## 6.2.2 lvalue が必要になる場面 ── tiny-c では 2 つだけ

第6章の codegen は次の2つの関数で構成される:

```c
/* gen_expr: 式の VALUE を %eax/%rax に置く（rvalue） */
static void gen_expr(Node *node);

/* gen_addr: lvalue の ADDRESS を %rax に置く */
static void gen_addr(Node *node);
```

**「アドレスが必要」になるのは tiny-c では次の 2 箇所だけ**（= lvalue を要求する場面）:

1. **`NODE_ASSIGN` の左辺** ── 書き込み先のアドレスが必要
2. **`&` 演算子のオペランド** ── アドレスそのものを値として返したい

それ以外の文脈（`return x;`、`y = x + 1;`、`f(x)` の中の `x` など）はすべて rvalue を扱う ── 値だけ見ればよく、アドレスはどこにあるか気にしない。

`gen_stmt` から呼ばれるのは常に `gen_expr` で、`gen_addr` が直接呼ばれることはない。

## 6.2.3 lvalue / rvalue の対応表 ── `int x` と `char *p` の違いに注目

ポインタや配列が入ると、**アドレスを持つ場所が複数** になる。`int x` のように場所が 1 つだけの型と、`char *p` のように場所が 2 つある型（ポインタ変数自身と、それが指す先）の違いが、lvalue / rvalue の組み合わせ数を変える。

### `int x;` の場合 ── アドレスを持つ場所はひとつ

| 記述 | lvalue (アドレス) | rvalue (値) |
|------|------------------|-------------|
| `x` | `&x`（x 変数のスロットのアドレス） | x のスロットから load した int |

### `char *p;` の場合 ── アドレスを持つ場所はふたつ

ポインタ変数 `p` には **アドレスを持つ場所が 2 つ** 関わる:
- **`p` 自身のスロット** ── ポインタ変数として確保された 8 バイトの領域。そのアドレスは `&p`
- **`p` が指す先** ── `p` の中身（= 別の場所のアドレス）が示すメモリ。そのアドレスは `p` の値そのもの

それぞれに lvalue / rvalue がある:

| 記述 | lvalue (アドレス) | rvalue (値) | 例 |
|------|------------------|-------------|----|
| `p` | `&p`（p 変数のスロットのアドレス） | p のスロットから load したアドレス値 | lvalue: `p = some_addr;` / rvalue: `q = p;` |
| `*p` | `p` の rvalue そのもの（= 指す先のアドレス）| そのアドレスから load した char | lvalue: `*p = 'x';` / rvalue: `c = *p;` |

注目点: **`*p` の lvalue は `p` の rvalue と一致する**。これが「`&` と `*` は対称」の正体だ ── `*` は load を 1 段足し、`&` は load を 1 段取り去る。

> **Alice**: ポインタ、何回読んでも頭がこんがらがる……。
>
> **Bob**: `*` は 1 段たどって、`&` は 1 段戻るだけ。だから `&*p` は `p` に戻る。
>
> **Alice**: じゃあ `&*&*&*p` も `p`？
>
> **Bob**: そう。でも、そんなコードを書いたら嫌われるよ。
>
> **Alice**: へへ。

### `int a[5];` の場合 ── 配列特有のルール（decay）

<div style="background-color: #fff8c5; color: #1f2328; border-left: 4px solid #d4a72c; padding: 4px 16px; margin: 8px 0;">

**【draft: ここから書き換え】**（decay の定義と、表の `a[i]` の行。元はそれぞれ「添字をつけずに使う」「base + i × elem_size」）

> **decay（配列 → ポインタの暗黙変換）**: 配列名を式の中で **値として使う** と、自動的に「先頭要素のアドレス」（= ポインタ値）として扱われる、という C の言語仕様。`int a[5]; int *p = a;` の `a` は `&a[0]` に変換されて `p` に代入される。配列そのものは「rvalue としての値」を持たず、rvalue 文脈ではアドレスに化ける ── これが decay の中身。

| 記述 | lvalue (アドレス) | rvalue (値) |
|------|------------------|-------------|
| `a` | `&a` = 配列先頭アドレス | rvalue は **アドレスとして decay**（= lvalue と同じ）|
| `a[i]` | 配列先頭アドレス + `i` × 要素サイズ | そのアドレスから load した値 |

**【draft: ここまで】**

</div>

### 規則のまとめ

- **`gen_addr` がアドレス計算までを担当**、その上に **load を重ねたものが `gen_expr`**
- ポインタ変数では `p` と `*p` の **2 階層** を意識する必要がある
- 配列名の rvalue は decay によって lvalue と同じになる ── これが C の特殊事情

これ以降の節では、まず **lvalue 側** で各記述のアドレス取得を見たあと（6.2.4）、**lvalue を使う側**（6.2.5）、最後に **rvalue 側**（6.2.6）と進む。

## 6.2.4 lvalue 側 ── アドレス取得 (`gen_addr`)

`gen_addr` の約束: **対象 (lvalue) のアドレスを `%rax` に置く**。3 つの case ── `IDENT`、`*`、`a[i]` ── すべてこの約束を守って return する。

```c
static void gen_addr(Node *node) {
    switch (node->kind) {
    case NODE_IDENT: { ... }                  /* 6.2.4.1 */
    case NODE_UNARY: if (node->op == '*') ... /* 6.2.4.2 */
    case NODE_INDEX: { ... }                  /* 6.2.4.3 */
    default:
        fprintf(stderr, "not an lvalue\n");
        exit(1);
    }
}
```

`default` ケースに来ると「lvalue でないノードのアドレスを取ろうとした」エラー。

### 6.2.4.1 `IDENT` のアドレス（`x`、`p`、`a` などの変数）

```c
/* gen_addr の switch 内 ── lvalue 側、アドレスを %rax に置く */
case NODE_IDENT: {
    LVar *v = find_var(node->name);
    if (v->is_global)
        fprintf(out, "  leaq %s(%%rip), %%rax\n", v->name);    /* %rax = グローバル変数のアドレス */
    else
        fprintf(out, "  leaq -%d(%%rbp), %%rax\n", v->offset); /* %rax = ローカル変数のアドレス */
    return;
}
```

`int x` も `int *p` も `int a[5]` も、IDENT としては **同じ 1 命令** で扱う。

なお tiny-c では **どの変数もスタック上に 8 バイト単位で確保**する（オフセット計算をシンプルに保つため、`add_local` の中で `round_up_8` する）。型サイズが 8 の倍数でない場合はその分パディングで拡張される:

<div style="background-color: #fff8c5; color: #1f2328; border-left: 4px solid #d4a72c; padding: 4px 16px; margin: 8px 0;">

**【draft: ここから書き換え】**（表の `int *p` の行）

| 宣言 | 型サイズ | 8 バイト単位に拡張後 | `gen_addr(IDENT)` の結果 (`%rax`) |
|------|----------|--------------------|----------------------------------|
| `int x` | 4 | 8 | `x` のスロット先頭アドレス |
| `int *p` | 8 | 8 | `&p`（`p` 自身のスロット。指す先ではない。指す先のアドレスは 6.2.4.2） |
| `int a[5]` | 20 | 24 | 配列の先頭バイトのアドレス（= `&a[0]`）|

**【draft: ここまで】**

</div>

ローカル変数は `-off(%rbp)`、グローバル変数は `name(%rip)`（PC 相対参照）で取る。

**配列の場合のからくり**: `int a[5]` は型サイズ 20 バイト、8 バイト単位に拡張して 24 バイトを占有する。変数登録時の `add_local` が `frame_size` を 24 バイトに増やし、`v->offset` を「配列の先頭バイトと %rbp の差」にセットする。よって `leaq -off(%rbp), %rax` だけで `&a[0]` が得られる。`a + i * 要素サイズ` のような添字計算は出てこない ── それは `a[i]` を扱う `NODE_INDEX` の仕事（6.2.4.3）。

### 6.2.4.2 `*p` のアドレス

<div style="background-color: #fff8c5; color: #1f2328; border-left: 4px solid #d4a72c; padding: 4px 16px; margin: 8px 0;">

**【draft: ここから書き換え】**（6.2.4.2 の冒頭に追加）

6.2.4.1 で求めたのは、`p` 自身のスロットのアドレス `&p` だった。ここで求めるのは、`p` が **指す先** のアドレスだ。それは、`&p` から 1 回 load した `p` の値になる（`p` が `-8(%rbp)` にあるとき）。

```asm
  leaq -8(%rbp), %rax     # 6.2.4.1: &p（p 自身のスロット）
  movq (%rax), %rax       # load: p の値 = p が指す先のアドレス = *p のアドレス
```

**【draft: ここまで】**

</div>

```c
/* gen_addr の switch 内 ── lvalue 側、*p のアドレスを %rax に置く */
case NODE_UNARY:
    if (node->op == '*') {
        /* *p のアドレスは「p の値（ポインタが指す先のアドレス）」そのもの。
           gen_expr(p) を呼べば %rax に p の値が入り、それがそのまま *p のアドレスになる。
           これで `*p = 10;` の左辺評価も、`&(*p)` の処理も同じ経路で扱える。 */
        gen_expr(node->operand);
        return;
    }
    break;
```

`*p` の **アドレス** が欲しいなら、`p` の **値** を取ればいい。なぜなら p の値そのものがそのアドレスだから（6.2.3 の対応表で「`*p` の lvalue は `p` の rvalue と一致」と書いた通り）。

### 6.2.4.3 `a[i]` のアドレス（`[]` 構文 ── 配列でもポインタでも）

ここで扱うのは AST 上の `NODE_INDEX`、つまり **`[]` 構文** が使われたとき。lhs が **配列名 `a`** でも **ポインタ `p`** でも同じ `NODE_INDEX` ノードになり、この 6.2.4.3 に来る:

- `a[i]` → `NODE_INDEX(a, i)` → 6.2.4.3
- `p[i]` → `NODE_INDEX(p, i)` → 6.2.4.3
- `*(p + i)` → `NODE_UNARY * → NODE_BINARY +` → **6.2.4.3 には来ない**。tiny-c ではコンパイルエラーになる（後述）

<div style="background-color: #fff8c5; color: #1f2328; border-left: 4px solid #d4a72c; padding: 4px 16px; margin: 8px 0;">

**【draft: ここから書き換え】**（6.2.4.3 のベースの求め方と、その後ろの 6.2.5 の手前まで。ベースは、元は「配列名なら `gen_addr`、ポインタ名なら `gen_expr`」の `if/else` だった。後半は、「C 標準との対比」の具体値の例を本文に移し、`*(p + i)` は「コンパイルエラーにする」とだけ書いた。どこを通ってエラーになるかの図（本編の fig-6-2）は外した。なぜエラーにするのか（`addl` では上位 32 ビットが消え、要素サイズも掛けない）は 8.1.1 に任せる）

ベースのアドレスは、lhs を `gen_expr` で **値として** 求めれば手に入る。ポインタ `p` の値は、指す先のアドレスそのものだ。配列名 `a` の値は、decay によって先頭要素のアドレス `&a[0]` になる（6.2.6.1）。どちらも「ベースアドレス」として揃うので、配列かポインタかで分ける必要はない。

```c
/* gen_addr の switch 内 ── lvalue 側、a[i] のアドレスを %rax に置く */
case NODE_INDEX: {
    Type *t = expr_type(node->lhs);
    int es = t->base_size;                     /* 要素サイズ */
    gen_expr(node->lhs);                       /* ベース = lhs の値（配列は decay で &a[0]、ポインタはその値） */
    emit_push();                               /* ベースを退避 */
    gen_expr(node->rhs);                       /* %eax = i */
    fprintf(out, "  movslq %%eax, %%rax\n");   /* 64ビット符号拡張 */
    if (es != 1)
        fprintf(out, "  imulq $%d, %%rax\n", es);  /* %rax = i * 要素サイズ（char なら掛け算は要らない） */
    emit_pop("%rcx");                          /* %rcx = ベース */
    fprintf(out, "  addq %%rcx, %%rax\n");     /* %rax = ベース + i * 要素サイズ = &a[i] */
    return;
}
```

`a[i]` や `p[i]` の **添字 `i`**（`NODE_INDEX` の `rhs`）には、**任意の式** を書ける ── 整数リテラル（`a[5]`）でも、変数（`a[n]`）でも、計算式（`a[j+1]`）でも、関数呼び出し（`a[f()]`）でもよい。`gen_expr(node->rhs)` が実行時に添字の値を `%eax` に求めるので、添字がコンパイル時に決まっていなくても動く。

要素サイズも、配列とポインタで同じ式で取れる。`Type` 構造体（`ast.h`）の `base_size` フィールドが「ポインタが指す先のサイズ」または「配列の要素サイズ」を保持しているので、`t->base_size` で正しい要素サイズが取れる:

- 配列名 `a`（型 `int[5]`）── `base_size` = 4（配列要素 `int` のサイズ）。ベースは `gen_expr(a)` が decay で返す `&a[0]`。
- ポインタ `p`（型 `int *`）── `base_size` = 4（指す先 `int` のサイズ）。ベースは `gen_expr(p)` が返す `p` の値。

そのうえで、ベース + `i` × 要素サイズ を計算してアドレスを `%rax` に置く。

具体値の例:
- `int a[5]` で `a[2]` のアドレス: `&a[0] + 2 × 4 = &a[0] + 8` バイト
- `char *s` で `s[3]` のアドレス: `s + 3 × 1 = s + 3` バイト

これらはコンパイル時計算ではなく、生成されたアセンブリが実行時に同じ式を評価する。`a[2]` のように index が定数でも、tiny-c はあえて畳み込まず `imulq $4, %rax` を出す（最適化は第7章で導入）。

### 6.2.4.3 に至る経路

`gen_expr` が入口、というのは 6.2 節全体の前提（6.2.2 参照）。`a[i] = X;` なら、ASSIGN の左辺として次の経路で `case NODE_INDEX` に来る:

![a[i] = ... の codegen の呼び出し経路: case NODE_INDEX が、ベースを gen_expr(IDENT a) で求める（配列なので decay して &a[0]）](images/fig-6-1.svg)

### `*(p + i)` はコンパイルエラーにする

C では `*(p + i)` も `p[i]` と同じ要素を指す。だが第6章の tiny-c は、`+` / `-` をポインタに使うこと（**ポインタ算術**）を扱わない。`+` / `-` の片側がポインタか配列なら、コンパイルエラーにして止める。`*(a + i)` も、ポインタ同士の差 `p - q` も同じエラーになる。

```c
/* gen_expr の switch 内 ── ポインタの + / - はエラーにする */
case NODE_BINARY:
    if ((op が '+' か '-') && (lhs か rhs がポインタ・配列)) {
        fprintf(stderr, "pointer arithmetic is not supported (use a[i])\n");
        exit(1);
    }
    ...                     /* int 同士は第2章からの addl / subl のまま */
```

要素へのアクセスは `a[i]` / `p[i]` で書けば足りる。ポインタ算術は第8章で扱う（8.1 節）。

**【draft: ここまで】**

</div>

## 6.2.5 lvalue を使う側 ── `NODE_ASSIGN` と `&`

6.2.4 で得た「アドレス」を実際に使うのが ASSIGN と `&`。

### 6.2.5.1 `NODE_ASSIGN`

**ASSIGN は常に左辺のアドレスを必要とする** ── そこに値を書き込むのが代入の仕事だから。左辺の形（`x` / `*p` / `a[i]`）が何であれ、まず `gen_addr(node->lhs)` を呼んで lvalue のアドレスを取り、それを退避してから右辺を計算する。

```c
/* gen_expr の switch 内 ── lvalue を内部で使って書き込む */
case NODE_ASSIGN: {
    gen_addr(node->lhs);    /* lhs のアドレスを計算（6.2.4） */
    emit_push();            /* スタックに退避 */
    gen_expr(node->rhs);    /* rhs の値を %eax に（6.2.6） */
    emit_pop("%rcx");       /* %rcx = lhs アドレス */
    Type *t = expr_type(node->lhs);
    int sz = t->is_pointer ? 8 : t->base_size;
    emit_store(sz);         /* *(%rcx) = %eax / %rax */
    return;
}
```

`x = 5;`、`p = some_addr;`、`*p = 10;`、`a[i] = 7;` ── すべて同じパターン。**lvalue かどうかは `gen_addr` が「not an lvalue」エラーを出す形に集約される**。

### 6.2.5.2 `&` 演算子

`&x` の値は「`x` のアドレス」。これは `gen_addr(x)` そのもの:

```c
/* gen_expr の switch 内 ── &x の rvalue（アドレス値）を返す */
case NODE_UNARY:
    if (node->op == '&') {
        gen_addr(node->operand);    /* %rax = x のアドレス */
        return;
    }
    ...
```

`gen_expr` の中で `gen_addr` を呼ぶだけ。普段の識別子読み出し（`gen_expr(x)`、6.2.6.1）なら `gen_addr` で得たアドレスからさらに値を load する（= `%rax` に入っているアドレスを参照して、そのアドレスが指すメモリの内容を読み出し、`%rax` に上書きする）が、`&x` ではその load をスキップする。結果として **`%rax` にはアドレスがそのまま残り、そのアドレスが指す先のデータには触らない**。

## 6.2.6 rvalue 側 ── 値の取得 (`gen_expr`)

各記述（`x` / `*p` / `a[i]`）の **値** を `%eax` / `%rax` に置く側。基本パターンは「`gen_addr` でアドレスを取って、そこから load」。

### 6.2.6.1 `IDENT` を値として読む（配列の decay も）

<div style="background-color: #fff8c5; color: #1f2328; border-left: 4px solid #d4a72c; padding: 4px 16px; margin: 8px 0;">

**【draft: ここから書き換え】**（6.2.6.1 の前半。元は、冒頭の段落、AST の表、コード、decay の段落と例、「ショートカット」の段落の順だった。何をする case かを先に言い、decay で返すアドレスが `&a[0]` と同じことを、`int a[3]` の配置の図で示した。表と `strlen(s)` の例は外した）

ここで扱うのは、`gen_expr` の `switch` の `case NODE_IDENT` ── `x`、`p`、`a` のように、識別子 1 つを値として読むところだ。第3章では `movl -off(%rbp), %eax` だけでよかった。第6章では変数の型を見て、2 通りに分かれる。

- **スカラーとポインタ**（`int x`、`int *p`）: `gen_addr` で変数のアドレスを求め、そこから load する。
- **配列**（`int a[5]`）: `gen_addr` で配列のアドレスを求め、**load せずに返す**。

```c
/* gen_expr の switch 内 ── rvalue 側、識別子の値を %eax/%rax に置く */
case NODE_IDENT: {
    LVar *v = find_var(node->name);
    if (v->type->is_array) {
        /* 配列名は decay する: 値 = 先頭要素のアドレス */
        gen_addr(node);
        return;
    }
    /* スカラー or ポインタ: アドレスを取って load */
    gen_addr(node);
    emit_load(type_size(v->type));
    return;
}
```

配列の分岐が、C の **配列 → ポインタ decay**（6.2.3）そのものだ。配列名を値として使うと、先頭要素のアドレスになる。配列の「値」と「アドレス」が同じになるので、6.2.3 の表では `a` の rvalue を「アドレスとして decay」と書いた。

`gen_addr` の結果が、そのまま先頭要素のアドレスになるのは、配列が要素を隙間なく並べたものだからだ。`int a[3];` で見ると、配列 `a` の先頭は、そのまま `a[0]` の先頭でもある。

![int a[3] のスタック上の配置: a[0]、a[1]、a[2] が 4 バイトずつ並ぶ。&a と &a[0] はどちらも -16(%rbp)。a の中身は 12 バイトで、%rax には丸ごと入らない](images/fig-6-2.svg)

`gen_addr(IDENT a)` が求める `&a`（`leaq -16(%rbp), %rax`）は、図のとおり `&a[0]` と同じ値だ。一方、配列には `%rax` に読み込める値がない。`a` の中身は 12 バイトあり、`%rax`（8 バイト）には丸ごと入らない。load しても、`a[0]` と `a[1]` をつなげた 8 バイトを 1 つの数として読むだけになる。

**【draft: ここまで】**

</div>

<div style="background-color: #fff8c5; color: #1f2328; border-left: 4px solid #d4a72c; padding: 4px 16px; margin: 8px 0;">

**【draft: ここから書き換え】**（6.2.6.1 の後半。元は最後の 1 行だけだった）

#### なぜアドレスだけで終われるのか

値を求めるはずの `gen_expr` が、load をせずにアドレスのまま返す。これで辻褄が合うのは、`gen_expr(IDENT a)` を呼ぶのが、いつも木の上にある **親のノード** で、親がその値を **アドレスとして使う** からだ。`return a[1];` で見る。

![return a[1]; の木: 親の INDEX が子の IDENT a に gen_expr を呼び、&a[0] が返る（IDENT a は gen_addr だけで返り、load しない）。INDEX はそれに 1 × 4 を足して load し、a[1] を求める。rhs は INT_LIT 1](images/fig-6-3.svg)

```asm
  leaq -16(%rbp), %rax    # gen_expr(IDENT a): decay で %rax = &a[0]。load しない
  pushq %rax              # INDEX: ベースを退避
  movl $1, %eax           #   添字 1
  movslq %eax, %rax
  imulq $4, %rax          #   1 × 4
  popq %rcx
  addq %rcx, %rax         #   %rax = &a[1]
  movl (%rax), %eax       # INDEX の段で 1 回だけ読む（6.2.6.3）
```

`IDENT a` の段は 1 行目の `leaq` だけで、読まない。読むのは、要素のアドレスが決まった親の `INDEX` の段だ。

ほかの親も同じで、`int *p = a;` なら `p` に store し、`foo(a)` ならポインタの引数として渡す。どれも、受け取った値をアドレスとして使う。

要素の中身が要るときは、親の段で読む。だから `gen_expr(IDENT a)` は、アドレスを返した時点で仕事を終えてよい。

**【draft: ここまで】**

</div>

### 6.2.6.2 `*p` を値として読む

`*p` の値は「p に格納されているアドレスから読み出した値」。

```c
/* gen_expr の switch 内 ── rvalue 側、*p の値を %eax/%rax に置く */
case NODE_UNARY:
    if (node->op == '*') {
        gen_expr(node->operand);    /* %rax = p の値（= ポインタ先のアドレス） */
        Type *t = expr_type(node->operand);
        emit_load(t->base_size);    /* そのアドレスから読み出す */
        return;
    }
    ...
```

`emit_load` のサイズは「p が指す先の要素サイズ」。`int *p` なら 4 バイト、`char *s` なら 1 バイト。

6.2.4.2 で見た `gen_addr(*p)` と比べると、違いは「load を上に乗せるか乗せないか」だけ。これが「`*` は load を足す」の意味。

### 6.2.6.3 `a[i]` を値として読む

```c
/* gen_expr の switch 内 ── rvalue 側、a[i] の値を %eax/%rax に置く */
case NODE_INDEX: {
    /* gen_addr で要素アドレスを %rax に置いてから、そこから load */
    gen_addr(node);                            /* %rax = &a[i]（6.2.4.3） */
    Type *t = expr_type(node->lhs);
    emit_load(t->base_size);                   /* %rax = a[i] の値 */
    return;
}
```

6.2.4.3 で見た `gen_addr` の上に load を 1 段乗せるだけ。

### 同じ `a[2]` を rvalue / lvalue で対比

| ソース | 経路 | `%rax` の最終値 | 後続処理 |
|--------|------|--------------|---------|
| `int b = a[2];`（右辺、rvalue） | `gen_expr(NODE_INDEX)` → 内部で `gen_addr` → さらに load | `a[2]` の **値** | `b` のスロットに store |
| `a[2] = 3;`（左辺、lvalue） | ASSIGN から `gen_addr(NODE_INDEX)` を直接呼ぶ | `a[2]` の **アドレス** | 右辺 `3` を計算してそのアドレスへ store |

**アドレス計算までは完全に同じ**。違いは「アドレス計算のあとに load を続けて値を読むか / store を続けて書き込むか」だけ。lvalue / rvalue の対称性が `gen_addr` を共通部品として浮かび上がらせる。

## 6.2.7 サイズ別 load / store

### `emit_load`

```c
static void emit_load(int sz) {
    if (sz == 1)      fprintf(out, "  movsbl (%%rax), %%eax\n");
    else if (sz == 4) fprintf(out, "  movl (%%rax), %%eax\n");
    else              fprintf(out, "  movq (%%rax), %%rax\n");
}
```

`movsbl` (move-sign-extend-byte-to-long) は 1 バイトを符号拡張して 4 バイト `%eax` に入れる。char の値は signed extension されるが、tiny-c の文字列処理ではこの選択で問題ない（ASCII 範囲の値しか扱わない）。

### `emit_store`

```c
static void emit_store(int sz) {
    if (sz == 1)      fprintf(out, "  movb %%al, (%%rcx)\n");
    else if (sz == 4) fprintf(out, "  movl %%eax, (%%rcx)\n");
    else              fprintf(out, "  movq %%rax, (%%rcx)\n");
}
```

- `movb`: 1 バイト store（char）
- `movl`: 4 バイト store（int）
- `movq`: 8 バイト store（pointer）

`%al` は `%rax` の最下位 1 バイト、`%eax` は下位 4 バイト、`%rax` 全体は 8 バイト。同じレジスタの違う部分を使い分けて適切なサイズで書き込む。

> **Alice**: `%al` と `%eax` と `%rax`、名前が 3 つもあるのに、同じ箱なの？
>
> **Bob**: 入れ子なんだ。`%rax` の下半分が `%eax`、そのいちばん下の 1 バイトが `%al`。
>
> **Alice**: マトリョーシカだ！

## まとめ

- lvalue が要求されるのは **`NODE_ASSIGN` の左辺** と **`&` のオペランド** の 2 箇所だけ。それ以外は rvalue 文脈。
- `gen_expr` は **rvalue（値）**、`gen_addr` は **lvalue（アドレス）** を計算 ── どちらも結果は `%rax`（or `%eax`）に置く。
- ポインタ変数 `p` は **2 つの場所**（`p` 自身と `*p` が指す先）を持つ。`int x` のような単一の場所しか持たない型と違って、`p` と `*p` それぞれに lvalue / rvalue がある。
- 配列名は rvalue 文脈で **decay**（先頭要素のアドレスになる）── `gen_expr(IDENT 配列)` は `gen_addr` にショートカット。
- ASSIGN は `gen_addr(lhs)` で左辺の形（`x` / `*p` / `a[i]`）を吸収。lhs の場合分けが消える。
- load/store のサイズ（`movb`/`movl`/`movq`、`movsbl` で読み込み符号拡張）は型から決まる。
- **ひとことで言うと**: rvalue = lvalue + load。`&` は load を取り去る、`*` は load を足す。

## 次へ

次の 6.3 節では、グローバル変数（`.bss`）と文字列リテラル（`.rodata`）── つまり **スタックの外** にあるデータをどう扱うかを見る。

---

**次へ:** [6.3 グローバル変数と文字列リテラル](03_globals_strings.md)
