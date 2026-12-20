# 8.2 ポインタ同士の差と比較 — これも 64 ビットで

![](../../images/play-ch08-02-footsteps.png)

8.1 節で `p + i` が動くようになった。残るのは、ポインタ同士の差 `p - q` と、ポインタの比較だ。

## 8.2.1 `p - q` ── ポインタ同士の差

同じ配列を指す 2 つのポインタの差は、間にある要素の数だ。**アドレスの差（バイト数）を、要素サイズで割ればよい**。8.1.3 の `gen_ptr_arith` は、両側がアドレスの `-` を、この `gen_ptr_diff` に渡していた。

```c
/* codegen.c ── p - q: バイト数の差を要素サイズで割る */
static void gen_ptr_diff(Node *node) {
    int es = expr_type(node->lhs)->base_size;
    if (expr_type(node->rhs)->base_size != es) {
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

割り算は、2.2.6 で見た `cdq` + `idivl` の 64 ビット版（`cqto` + `idivq`）だ。`int *` と `char *` のように要素サイズの違うポインタ同士の差は、何を数えればよいか決まらないので、エラーにする。

`int a[5]; int *p = a + 4; int *q = a + 1;` のとき、`return p - q;` はこうなる（`p` は `-32(%rbp)`、`q` は `-40(%rbp)`）。

```asm
  leaq -40(%rbp), %rax
  movq (%rax), %rax       # %rax = q
  pushq %rax
  leaq -32(%rbp), %rax
  movq (%rax), %rax       # %rax = p
  popq %rcx               # %rcx = q
  subq %rcx, %rax         # %rax = 12（バイト）
  cqto
  movq $4, %rcx
  idivq %rcx              # %rax = 12 / 4 = 3（要素）
```

要素サイズは 1 か 4 なので、右シフト（`sarq $2`）でも割れる。ここでは、第2章の割り算と同じ形の `idivq` にしておく。

結果は要素の数で、ポインタではない。8.1.4 の `expr_type` が `p - q` に `int` を返すのは、このためだ。

## 8.2.2 ポインタの比較も 64 ビットで

ここまでで `+` と `-` は直ったが、ポインタを 32 ビットで扱っている場所がもう 2 つ残っている。

- **比較** `p < q`、`p == q`、`p != 0` ── `emit_compare` が `cmpl %ecx, %eax` で、下位 32 ビットしか比べていない
- **真偽** `if (p)`、`while (p)`、`!p` ── `cmpl $0, %eax` で、下位 32 ビットしか見ていない

第7章までは、ポインタを比べる場面はほとんどなかった。ポインタ算術が入ると、`while (p < end)` のように、ポインタを進めながら比べる書き方が自然になる。ところが下位 32 ビットだけで比べると、たとえば `p = 0x00007ffd_7ffffffc` と、その次の要素 `q = 0x00007ffd_80000000` で、`p < q` が偽になる。`cmpl` は下位 32 ビットを符号付きの整数として比べるので、`0x80000000` は負の数に見えるからだ。

オペランドがポインタなら `cmpq` を出すように直す。

```c
/* codegen.c ── 比較: ポインタは 64 ビット（cmpq）、int は 32 ビット（cmpl）で比べる */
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

`emit_compare` は、型を見るために引数に `node` を受け取るようになった。呼び出し側の 6 行（`<`、`<=`、`>`、`>=`、`==`、`!=`）も、`emit_compare(node, "setl")` のように `node` を渡す。`if`、`while`、`!` で `cmpl $0, %eax` を出していた 3 か所は、`emit_cmp_zero` の呼び出しに替える。

ポインタを `end` の手前まで進めながら足す関数で見る。

```c
int sum(int *p, int *end) {
    int s = 0;
    while (p < end) {
        s = s + *p;
        p = p + 1;
    }
    return s;
}
```

`while (p < end)`（`p` は `-8(%rbp)`、`end` は `-16(%rbp)` の引数）は、こうなる。

```asm
.Lbegin_0:
  leaq -16(%rbp), %rax
  movq (%rax), %rax       # 右辺 end（8 バイト）
  pushq %rax
  leaq -8(%rbp), %rax
  movq (%rax), %rax       # 左辺 p（8 バイト）
  popq %rcx
  cmpq %rcx, %rax         # 64 ビットで比べる
  setl %al
  movzbl %al, %eax
  cmpl $0, %eax           # 比較の結果（int）を 0 と比べる
  je .Lendwhile_0
```

最後の `cmpl $0, %eax` は、`p < end` の **結果**（0 か 1 の `int`）を見ているので 32 ビットのままでよい。`while (p)` と書いた場合は、`emit_cmp_zero` が `p` の型を見て `cmpq $0, %rax` を出す。

> **Alice**: `addl` が `addq` に、`cmpl` が `cmpq` に。1 文字しか違わないのね。
>
> **Bob**: 命令は 1 文字。でも、その 1 文字を選ぶには型を見ないといけない。コンパイラの仕事は、そっちなんだ。
>
> **Alice**: `if (p)` や `p == q` も、第7章までは `int` と同じ 4 バイトの `cmpl` で比べていたのね。たまにしか間違えないなら、かえって見つけにくいバグになりそう。

## 8.2.3 これで C の約束が成り立つ

C では `a[i] ≡ *(a + i) ≡ *(p + i)` が成り立つ。第7章までの tiny-c は `a[i]` しか扱えなかったが、ここで **3 つとも同じ要素を指すようになった**。

| 書き方 | 第7章まで | 第8章 |
|--------|-----------|-------|
| `a[i]`、`p[i]` | 動く | 動く |
| `*(a + i)`、`*(p + i)`、`p - i` | コンパイルエラー | 動く（要素サイズを掛け、64 ビットで足す） |
| `p - q` | コンパイルエラー | 動く（要素の数） |
| `p < q`、`p == q`、`if (p)` | 下位 32 ビットで比べる | 64 ビットで比べる |
| `p + q`、`i - p` | コンパイルエラー | コンパイルエラー（C でもエラー） |

## 次へ

8.3 節では、`codegen.c` の差分をまとめ、ビルドして動かす。

---

**次へ:** [8.3 完全形とビルド](03_build.md)
