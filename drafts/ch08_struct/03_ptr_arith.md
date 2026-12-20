# 8.3 ポインタ算術 — 64 ビットでアドレスを計算する

第6章で、`p + i` のように `+` / `-` にポインタが来たらコンパイルエラーにする判定を入れた（6.2.4.3）。この判定は第7章まで残っている。この節で、それを正式な実装に置き換える。

## 8.3.1 なぜ `+` のままでは使えないか

第6章では、`*(p + i)` をコンパイルエラーにするとだけ書いた。なぜエラーにしたのかを、ここで見る。`*(p + i)` は `[]` 構文ではないので `NODE_INDEX` にならず、`*` の下の `NODE_BINARY '+'` を通る。ここは第2章で書いた、`int` 同士を `addl` で足すコードだった。これをアドレスに使うと、2 つの点で壊れる。

1. **アドレスの上位 32 ビットが消える**。`addl` は下位 32 ビットで足し、結果を `%rax` にゼロ拡張して書く（5.4.6 の規則）。`p = 0x00007ffd_e8a01230` に 1 を足すと `0x00000000_e8a01231` になり、まったく別の場所を指す。
2. **要素サイズを掛けていない**。`int *p` の `p + 1` は 4 バイト先を指すべきだが、`addl` は 1 しか足さない。

エラーにしなければ、壊れたアドレスが黙って作られ、実行したときに別の場所を読み書きする。第6章では、それよりもコンパイルの時点で止めるほうを選んだ。要素へのアクセスは `a[i]` / `p[i]` で書けるので、困ることはなかった。

上の 2 つは、どちらも `a[i]` の `NODE_INDEX`（6.2.4.3）がすでに正しくやっていることだ。`a[i]` のアドレスは、`i` を `movslq` で 64 ビットに広げ、`imulq` で要素サイズを掛け、`addq` で足して求めていた。`+` でも同じことをすればよい。

## 8.3.2 構造体の配列で考える

```c
// 入力プログラム
struct Node { int val; struct Node *next_node; };   // サイズ 16（8.1.1）
struct Node n[3];
```

`n[1]` は、`n[0]` の 16 バイト後ろにある。だから `n + 1` も、`n` の先頭アドレスに 1 ではなく 16 を足した値でなければならない。

![struct Node n[3] の配置: n + 0 は n[0] の先頭、n + 1 は 16 バイト後ろの n[1] の先頭を指す](images/fig-8-19.svg)

`char` と `int` だけを扱っていた第6章では、要素サイズは 1 か 4 しかなく、「4 を掛ける」は特別なことに見えなかった。構造体が入ると、要素サイズは 16 にも 48 にもなる。「`+ 1` は 1 要素ぶん進む」という C の約束を守るには、**型から要素サイズを読むしかない**。

要素サイズは、`elem_size` が型から読む（8.1.6）。`[]` 構文が要素サイズを知っているのではなく、`gen_addr` の `NODE_INDEX` が `expr_type` で型を引き、`elem_size` で要素サイズを読んでいるだけだ。`+` でも同じ `elem_size` を呼べばよい。

## 8.3.3 `gen_ptr_arith` ── ポインタ ± 整数

`gen_expr` の `case NODE_BINARY` の入口で、片側がポインタ（または配列）の `+` / `-` を振り分ける。

```c
/* tiny-c のソース（codegen.c） ── gen_expr の switch 内 */
case NODE_BINARY:
    if ((node->op == '+' || node->op == '-') &&
        (is_addr_type(expr_type(node->lhs)) || is_addr_type(expr_type(node->rhs)))) {
        gen_ptr_arith(node);       /* 第7章まではここでエラーにしていた */
        return;
    }
    ...                            /* int 同士は第2章からの addl / subl のまま */
```

`gen_ptr_arith` の中身は、**`NODE_INDEX` の写し**だ。

```c
/* tiny-c のソース（codegen.c） ── ポインタ算術: p + i、i + p、p - i（p - q は gen_ptr_diff へ） */
static void gen_ptr_arith(Node *node) {
    Node *ptr = node->lhs, *idx = node->rhs;
    if (node->op == '-' && is_addr_type(expr_type(ptr)) && is_addr_type(expr_type(idx))) {
        gen_ptr_diff(node);                     /* p - q（8.3.4） */
        return;
    }
    if (!is_addr_type(expr_type(ptr))) {       /* i + p なら左右を入れ替える */
        ptr = node->rhs;
        idx = node->lhs;
    }
    if (is_addr_type(expr_type(idx)) || (node->op == '-' && ptr == node->rhs)) {
        fprintf(stderr, "unsupported pointer arithmetic\n");   /* p + q、i - p */
        exit(1);
    }
    int es = elem_size(expr_type(ptr));        /* 要素サイズ（8.1.6） */
    gen_expr(ptr);                             /* %rax = p の値（アドレス） */
    emit_push();
    gen_expr(idx);                             /* %eax = i */
    fprintf(out, "  movslq %%eax, %%rax\n");   /* 64 ビットに符号拡張 */
    if (es != 1)
        fprintf(out, "  imulq $%d, %%rax\n", es);   /* %rax = i * 要素サイズ */
    emit_pop("%rcx");                          /* %rcx = p */
    if (node->op == '+') {
        fprintf(out, "  addq %%rcx, %%rax\n");      /* %rax = p + i*要素サイズ */
    } else {
        fprintf(out, "  subq %%rax, %%rcx\n");      /* %rcx = p - i*要素サイズ */
        fprintf(out, "  movq %%rcx, %%rax\n");
    }
}
```

前半は、式の形をそろえる部分だ。C では `i + p` のように整数を左に書いてもよいので、そのときは左右を入れ替え、いつも `ptr` がポインタ、`idx` が整数になるようにする。入れ替えたあとで `idx` もアドレスなら、それは `p + q` で、2 つのアドレスを足しても意味のある場所は指さない。`i - p`（整数からポインタを引く）も同じく意味がない。どちらも C で書けない式なので、エラーにする。

`movslq` が要るのは、`gen_expr` が `i` を `%eax`（32 ビット）に置くからだ。5.4.6 の規則で `%rax` の上位 32 ビットは 0 になるので、`i = -1` なら `%rax` は `0x00000000_ffffffff`（約 42 億）になってしまう。`movslq` は `%eax` を符号付きの値として 64 ビットに広げ、`%rax = 0xffffffff_ffffffff`（= −1）にする。

`(n + 1)->val` は、こうなる（`n` はスタックの `-48(%rbp)` から 48 バイト）。

```asm
  leaq -48(%rbp), %rax    # %rax = n（配列の先頭アドレス）
  pushq %rax
  movl $1, %eax           # %eax = 1
  movslq %eax, %rax       # 64 ビットに広げる
  imulq $16, %rax         # × 要素サイズ 16
  popq %rcx
  addq %rcx, %rax         # %rax = n + 16
  movl (%rax), %eax       # ->val（オフセット 0）を 4 バイト読む
```

`n[1].val` の `n[1]` の部分（`NODE_INDEX`）と、1 命令も違わない。

もう 1 つ直すところがある。`expr_type` が `NODE_BINARY` に対して常に `int` を返したままだと、`*(s + 1)`（`char *s`）を読むサイズが `int` の 4 バイトになってしまう。`p + i` の型は `p` と同じポインタ型だ、と教える。

```c
/* tiny-c のソース（codegen.c） ── expr_type の switch 内 */
case NODE_BINARY:
    if (node->op == '+' || node->op == '-') {
        Type *l = expr_type(node->lhs), *r = expr_type(node->rhs);
        if (node->op == '-' && is_addr_type(l) && is_addr_type(r))
            return type_int();                         /* p - q は要素の数 */
        if (is_addr_type(l)) return type_ptr_to(l);    /* p + i、p - i */
        if (node->op == '+' && is_addr_type(r)) return type_ptr_to(r);   /* i + p */
    }
    return type_int();
```

`p - q` の行は、`p - i` の行より前に置く。逆にすると、`p - q` が「左がポインタの `-`」に当たってポインタ型になり、`(p - q) * 10` のような式が壊れる。

## 8.3.4 `p - q` ── ポインタ同士の差

同じ配列を指す 2 つのポインタの差は、間にある要素の数だ。**アドレスの差（バイト数）を、要素サイズで割ればよい**。

```c
/* tiny-c のソース（codegen.c） ── p - q: バイト数の差を要素サイズで割る */
static void gen_ptr_diff(Node *node) {
    int es = elem_size(expr_type(node->lhs));
    if (elem_size(expr_type(node->rhs)) != es) {
        fprintf(stderr, "pointer types differ in p - q\n");
        exit(1);
    }
    gen_expr(node->rhs);
    emit_push();
    gen_expr(node->lhs);                       /* %rax = p */
    emit_pop("%rcx");                          /* %rcx = q */
    fprintf(out, "  subq %%rcx, %%rax\n");     /* %rax = バイト数の差 */
    if (es != 1) {
        fprintf(out, "  cqto\n");              /* %rax を %rdx:%rax に符号拡張 */
        fprintf(out, "  movq $%d, %%rcx\n", es);
        fprintf(out, "  idivq %%rcx\n");       /* %rax = バイト数 / 要素サイズ */
    }
}
```

割り算は、2.2.6 で見た `cdq` + `idivl` の 64 ビット版（`cqto` + `idivq`）だ。`struct Node *p = &n[1];` のとき、`p - n` はこうなる（`p` は `-56(%rbp)`）。

```asm
  leaq -48(%rbp), %rax    # %rax = n
  pushq %rax
  leaq -56(%rbp), %rax
  movq (%rax), %rax       # %rax = p
  popq %rcx               # %rcx = n
  subq %rcx, %rax         # %rax = 16（バイト）
  cqto
  movq $16, %rcx
  idivq %rcx              # %rax = 16 / 16 = 1（要素）
```

右シフト（`sarq $4`）でも割れるが、それが使えるのは要素サイズが 2 のべき乗のときだけだ。構造体のサイズは、表紙の `struct Rect` の 48 のように、2 のべき乗にならないことも多いので、`idivq` にしておく。

## 8.3.5 ポインタの比較も 64 ビットで

ここまでで `+` と `-` は直ったが、ポインタを 32 ビットで扱っている場所がもう 2 つ残っている。

- **比較** `p == q`、`p != 0`、`p < q` ── `emit_compare` が `cmpl %ecx, %eax` で、下位 32 ビットしか比べていない
- **真偽** `if (p)`、`while (p)`、`!p` ── `cmpl $0, %eax` で、下位 32 ビットしか見ていない

連結リストの `while (p != 0)` は、まさにこれを使う。下位 32 ビットがたまたま 0 のアドレスがあると、リストの途中で止まってしまう。オペランドがポインタなら `cmpq` を出すように直す。

```c
/* tiny-c のソース（codegen.c） ── 比較: ポインタは 64 ビット（cmpq）、int は 32 ビット（cmpl）で比べる */
static void emit_compare(Node *node, const char *setcc) {
    if (is_addr_type(expr_type(node->lhs)) || is_addr_type(expr_type(node->rhs)))
        fprintf(out, "  cmpq %%rcx, %%rax\n");
    else
        fprintf(out, "  cmpl %%ecx, %%eax\n");
    fprintf(out, "  %s %%al\n", setcc);
    fprintf(out, "  movzbl %%al, %%eax\n");
}

/* 値（%eax/%rax にある）を 0 と比べる。if / while / ! が使う */
static void emit_cmp_zero(Node *node) {
    if (is_addr_type(expr_type(node)))
        fprintf(out, "  cmpq $0, %%rax\n");
    else
        fprintf(out, "  cmpl $0, %%eax\n");
}
```

連結リストをたどる `while (p != 0)`（`p` は `struct Node *` の引数）は、こうなる。

```asm
.Lbegin_0:
  movl $0, %eax           # 右辺 0（%rax 全体が 0 になる）
  pushq %rax
  leaq -8(%rbp), %rax
  movq (%rax), %rax       # 左辺 p（8 バイト）
  popq %rcx
  cmpq %rcx, %rax         # 64 ビットで比べる
  setne %al
  movzbl %al, %eax
  cmpl $0, %eax           # 比較の結果（int）を 0 と比べる
  je .Lendwhile_0
```

最後の `cmpl $0, %eax` は、`p != 0` の **結果**（0 か 1 の `int`）を見ているので 32 ビットのままでよい。`while (p)` と書いた場合は、`emit_cmp_zero` が `p` の型を見て `cmpq $0, %rax` を出す。

> **Alice**: `addl` が `addq` に、`cmpl` が `cmpq` に。1 文字しか違わないのね。
>
> **Bob**: 命令は 1 文字。でも、その 1 文字を選ぶには型を見ないといけない。コンパイラの仕事は、そっちなんだ。
>
> **Alice**: 5.4.6 で便利だった規則に、ここで足をすくわれたわけね。

## 8.3.6 これで C の約束が成り立つ

C では `a[i] ≡ *(a + i) ≡ *(p + i)` が成り立つ。第7章までの tiny-c は `a[i]` しか扱えなかったが、ここで **3 つとも同じ要素を指すようになった**。

| 書き方 | 第7章まで | 第8章 |
|--------|-----------|-------|
| `a[i]`、`p[i]` | 動く | 動く |
| `*(a + i)`、`*(p + i)`、`p - i` | コンパイルエラー | 動く（要素サイズでスケーリング、64 ビット） |
| `p - q` | コンパイルエラー | 動く（要素の数） |
| `p == q`、`if (p)` | 下位 32 ビットで比べる | 64 ビットで比べる |
| `p + q`、`i - p` | コンパイルエラー | コンパイルエラー（C でもエラー） |

## 次へ

次の 8.4 節では、全ファイルの差分を並べ、ビルドして動かす。

---

**次へ:** [8.4 完全形とビルド](04_build.md)
