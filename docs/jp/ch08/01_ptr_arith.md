# 8.1 ポインタ ± 整数 — 要素サイズを掛けて、64 ビットで足す

![](../../images/play-ch08-01-stepping-stones.png)

第6章で、`p + i` のように `+` / `-` にポインタが来たらコンパイルエラーにする判定を入れた（6.2.4.3）。この判定は第7章まで残っている。この節で、まず `p + i`、`i + p`、`p - i` を動かす。

## 8.1.1 なぜ `+` のままでは使えないか

第6章では、`*(p + i)` をコンパイルエラーにするとだけ書いた。なぜエラーにしたのかを、ここで見る。

`p[i]` と `*(p + i)` は、C では同じ要素を指す。ところが、parser が作る木の形は違う。

![p[i] は INDEX のノード 1 つ（gen_addr の case NODE_INDEX が受け持つ）。*(p + i) は UNARY * の下に BINARY + があり、足し算は BINARY +（第2章の addl）が受け持つ](../../images/diagrams/jp/fig-8-1.svg)

- `p[i]` は、`[]` の規則が `INDEX` のノードを作る。codegen では、`gen_addr` の `case NODE_INDEX`（6.2.4.3）が要素のアドレスを求める。
- `*(p + i)` は、`( )` の中の `p + i` が `BINARY +` のノードになり、その上に `*` の `UNARY *` が乗る。`[]` を書いていないので、`INDEX` のノードはできない。足し算を受け持つのは `BINARY +` だ。

`BINARY +` の codegen は、第2章で書いた、`int` 同士を `addl` で足すコードだった。これをアドレスに使うと、2 つの点で壊れる。

1. **アドレスの上位 32 ビットが消える**。`addl` は下位 32 ビットだけで足す。そして x86-64 の CPU は、32 ビットのレジスタ `%eax` に書き込むと、`%rax` の上位 32 ビットを 0 にする（5.4.6）。tiny-c が消しているのではなく、CPU がそう決まっている。`p = 0x00007ffd_e8a01230` に 1 を足すと `0x00000000_e8a01231` になり、まったく別の場所を指す。
2. **要素サイズを掛けていない**。`int *p` の `p + 1` は 4 バイト先を指すべきだが、`addl` は 1 しか足さない。

エラーにしなければ、壊れたアドレスが黙って作られ、実行したときに別の場所を読み書きする。第6章では、それよりもコンパイルの時点で止めるほうを選んだ。要素へのアクセスは `a[i]` / `p[i]` で書けるので、困ることはなかった。

上の 2 つは、どちらも `a[i]` の `NODE_INDEX`（6.2.4.3）がすでに正しくやっていることだ。`a[i]` のアドレスは、`i` を `movslq` で 64 ビットに広げ、`imulq` で要素サイズを掛け、`addq` で足して求めていた。`+` でも同じことをすればよい。

## 8.1.2 1 足すと 1 要素進む

![int a[5] と p = a: p は a[0]、p + 1 は 4 バイト先の a[1]、p + 2 は 8 バイト先の a[2] を指す](../../images/diagrams/jp/fig-8-2.svg)

`int *p` に 1 を足すと、`int` 1 個ぶん、4 バイト先を指す。`char *s` なら、要素サイズは 1 なので 1 バイト先だ。どちらも「1 要素ぶん進む」ことに変わりはない。だから、`p + i` のアドレスは、`p` に **i × 要素サイズ** を足して求める。

要素サイズは、ポインタの型から読む。`int *p` の型（`Type`）の `base_size` は、指す先のサイズ 4 だ（6.1.1）。配列 `int a[5]` の型でも、`base_size` は要素のサイズ 4 になっている。`NODE_INDEX` も、この `base_size` を要素サイズとして使っていた。

## 8.1.3 `gen_ptr_arith` ── ポインタ ± 整数

`gen_expr` の `case NODE_BINARY` の入口には、第7章まで、ポインタ算術をエラーにする判定があった。そのエラーを、`gen_ptr_arith` の呼び出しに置き換える。

```c
/* codegen.c ── gen_expr の switch 内 */
case NODE_BINARY:
    if ((node->op == '+' || node->op == '-') &&
        (is_addr_type(expr_type(node->lhs)) || is_addr_type(expr_type(node->rhs)))) {
        gen_ptr_arith(node);       /* 第7章まではここでエラーにしていた */
        return;
    }
    ...                            /* int 同士は第2章からの addl / subl のまま */
```

`is_addr_type` は、ポインタか配列なら真を返す（第6章からある関数）。配列 `a` も、`a + 4` のように値として使えば先頭のアドレスになる（6.2.6.1 の decay）ので、ポインタと同じに扱う。

`gen_ptr_arith` の中身は、**`NODE_INDEX` の写し**だ。

```c
/* codegen.c ── ポインタ算術: p + i、i + p、p - i（p - q は gen_ptr_diff へ） */
static void gen_ptr_arith(Node *node) {
    Node *ptr = node->lhs, *idx = node->rhs;
    if (node->op == '-' && is_addr_type(expr_type(ptr)) && is_addr_type(expr_type(idx))) {
        gen_ptr_diff(node);                     /* p - q（8.2.1） */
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
    int es = expr_type(ptr)->base_size;        /* 要素サイズ */
    gen_expr(ptr);                             /* %rax = p の値（アドレス） */
    emit_push();
    gen_expr(idx);                             /* %eax = i */
    fprintf(out, "  movslq %%eax, %%rax\n");   /* 64 ビットに符号拡張 */
    if (es != 1)
        fprintf(out, "  imulq $%d, %%rax\n", es);   /* %rax = i × 要素サイズ */
    emit_pop("%rcx");                          /* %rcx = p */
    if (node->op == '+') {
        fprintf(out, "  addq %%rcx, %%rax\n");      /* %rax = p + i × 要素サイズ */
    } else {
        fprintf(out, "  subq %%rax, %%rcx\n");      /* %rcx = p - i × 要素サイズ */
        fprintf(out, "  movq %%rcx, %%rax\n");
    }
}
```

前半は、式の形をそろえる部分だ。C では `i + p` のように整数を左に書いてもよいので、そのときは左右を入れ替え、いつも `ptr` がポインタ、`idx` が整数になるようにする。入れ替えたあとで `idx` もアドレスなら、それは `p + q` だ。`i - p`（整数からポインタを引く）とあわせて、C でも書けない式なので、エラーにする。

`movslq` が要るのは、`gen_expr` が `i` を `%eax`（32 ビット）に置くからだ。`%eax` に書き込むと、CPU が `%rax` の上位 32 ビットを 0 にするので（5.4.6）、`i = -1` なら `%rax` は `0x00000000_ffffffff`（約 42 億）になってしまう。`movslq` は `%eax` を符号付きの値として 64 ビットに広げ、`%rax = 0xffffffff_ffffffff`（= −1）にする。

`return *(p + 2);`（`int a[5]; int *p = a;`）の `*(p + 2)` は、こうなる（`a` はスタックの `-24(%rbp)` から 24 バイト、`p` は `-32(%rbp)`）。

```asm
  leaq -32(%rbp), %rax
  movq (%rax), %rax       # %rax = p（8 バイト読む）
  pushq %rax
  movl $2, %eax           # %eax = 2
  movslq %eax, %rax       # 64 ビットに広げる
  imulq $4, %rax          # × 要素サイズ 4
  popq %rcx
  addq %rcx, %rax         # %rax = p + 8
  movl (%rax), %eax       # * で 4 バイト読む
```

`return p[2];` と書いたときの出力と、1 命令も違わない。`NODE_INDEX` も、ベースを `gen_expr` で求めてから、同じ順に足すからだ（6.2.4.3）。

## 8.1.4 `p + i` の型

もう 1 つ直すところがある。`expr_type` は、`NODE_BINARY` に対して常に `int` を返していた。`*` は、オペランドの型の `base_size` だけ読む（6.2 節）。`int` の型の `base_size` は 4 なので、`char *s` の `*(s + 1)` でも 4 バイト読んでしまう。

そこで、`p + i` の型は `p` と同じポインタ型だ、と教える。

```c
/* codegen.c ── expr_type の switch 内 */
case NODE_BINARY:
    if (node->op == '+' || node->op == '-') {
        Type *l = expr_type(node->lhs), *r = expr_type(node->rhs);
        if (node->op == '-' && is_addr_type(l) && is_addr_type(r))
            return type_int();                               /* (1) p - q は要素の数（8.2.1） */
        if (is_addr_type(l)) return type_ptr(l->base_size);  /* (2) p + i、p - i */
        if (node->op == '+' && is_addr_type(r)) return type_ptr(r->base_size);   /* (3) i + p */
    }
    return type_int();
```

- (1) 両側がアドレスの `-`（`p - q`）は、要素の数なので `int`。
- (2) 左がアドレスなら（`p + i`、`p - i`）、左と同じポインタ型。
- (3) 右がアドレスの `+`（`i + p`）は、右と同じポインタ型。

`type_ptr(n)` は、サイズ n のものを指すポインタの型を作る（6.1.3）。`a + 1` のように左が配列でも、`base_size` を引き継いだポインタの型になる。

(1) は (2) より前に置く。`p - q` は左もアドレスなので、(2) が先にあると (2) に当たり、ポインタ型になってしまう。すると、`(p - q) + 1` の `+` がポインタ算術として扱われ、1 ではなく 4 を足す。

## 次へ

8.2 節では、ポインタ同士の差 `p - q` と、ポインタの比較を扱う。

---

**次へ:** [8.2 ポインタ同士の差と比較](02_diff_compare.md)
