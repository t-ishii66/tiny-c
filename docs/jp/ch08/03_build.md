# 8.3 完全形とビルド

![](../../images/play-ch08-03-hilltop.png)

第7章で完成したコンパイラ（最適化、バックパッチ、ブロックスコープ、ピープホール）に足した変更を並べる（行数は空行を除く）。最後に、プログラムを動かして、生成されたアセンブリを読む。

| ファイル | 変更 | 追加 | 削除 |
|----------|------|------|------|
| `codegen.c` | **ポインタ算術**（8.1.3、8.2.1）、`p + i` の型（8.1.4）、**ポインタの比較を 64 ビットに**（8.2.2） | 85 | 16 |
| `lexer.l`、`parser.y`、`ast.h`、`ast.c`、`optimize.c`、`main.c`、`Makefile` | 変更なし | 0 | 0 |

変わるのは `codegen.c` だけだ。新しい構文がないので、lexer と parser には手を入れない。`p + i` は第2章から、`p < q` は第4章から、同じ `NODE_BINARY` の木になっていた。違うのは、その木からどの命令を出すかだけだ。

**第7章のバックパッチ、ブロックスコープ、ピープホール、AST の最適化も、手を入れなくてもそのまま働く。** ソースの合計は、空行を含めて 1,545 行から 1,617 行になる。

## 8.3.1 codegen.c — 3 つの変更

| 目的 | 中身 | 説明 |
|------|------|------|
| ポインタ ± 整数 | `gen_ptr_arith`（新しい関数）。`gen_expr` の `NODE_BINARY` の入口のエラーを、その呼び出しに置き換える | 8.1.3 |
| ポインタ同士の差 | `gen_ptr_diff`（新しい関数） | 8.2.1 |
| 式の型 | `expr_type` の `NODE_BINARY` が、`p + i` にポインタの型、`p - q` に `int` を返す | 8.1.4 |
| 64 ビットの比較 | `emit_compare` に `cmpq`、`emit_cmp_zero`（新しい関数）。`if` / `while` / `!` から呼ぶ | 8.2.2 |

削除した 16 行の内訳は、次のとおり。

- 第7章まで残っていたポインタ算術のエラー（コメントを含めて 4 行）
- `emit_compare` の先頭の 3 行（`node` を受け取り、`cmpq` と `cmpl` を選ぶ形に書き直した）
- `emit_compare` の呼び出し 6 行（`node` を渡す形に替えた）
- `if` / `while` / `!` の `cmpl $0` の 3 行（`emit_cmp_zero` の呼び出しに替えた）

完全版は `steps/ch08/src/codegen.c`。

## 8.3.2 ビルドして動かす

この章の部品をひととおり使うプログラムで試す。`a` に 1〜5 を入れ、両端から 2 つのポインタを寄せながら並びを逆にしてから、足し合わせる。

```c
// walk.c
int sum(int *p, int *end) {
    int s = 0;
    while (p < end) {
        s = s + *p;
        p = p + 1;
    }
    return s;
}

int length(char *s) {
    char *p = s;
    while (*p) {
        p = p + 1;
    }
    return p - s;
}

void reverse(int *lo, int *hi) {
    while (lo < hi) {
        int t = *lo;
        *lo = *hi;
        *hi = t;
        lo = lo + 1;
        hi = hi - 1;
    }
}

int main() {
    int a[5];
    int *p = a;
    int i = 0;
    while (i < 5) {
        *(p + i) = i + 1;
        i = i + 1;
    }
    reverse(a, a + 4);
    printf("sum %d, a[0] %d, length %d\n", sum(a, a + 5), a[0], length("hello"));
    return 0;
}
```

```bash
$ cd steps/ch08
$ make
$ ./tinyc walk.c > walk.s && gcc -o walk walk.s && ./walk
sum 15, a[0] 5, length 5
```

### エラーになる例

```bash
$ ./tinyc plus.c
unsupported pointer arithmetic
$ ./tinyc diff.c
pointer types differ in p - q
```

（`plus.c` は `*(p + q)` を、`diff.c` は `int *p` と `char *s` の `p - s` を含むプログラム）

### 第7章の仕組みと一緒に動く

```c
// opt.c
int main() {
    int a[3];
    int *p = a;
    *(p + (1 + 1)) = 40;
    *(p + 0) = 2;
    return a[2] + a[0];
}
```

```bash
$ ./tinyc opt.c > opt.s && gcc -o opt opt.s && ./opt; echo $?
42
$ ./tinyc --no-opt opt.c > opt.s && gcc -o opt opt.s && ./opt; echo $?
42
```

- `p + (1 + 1)` は、AST の最適化（7.1.1）で `p + 2` に畳み込まれてから、8.1.3 のポインタ算術で要素サイズを掛けられる。
- `p + 0` は、代数的単純化（7.1.2）で `p` になる。`--no-opt` なら `p + 0` のままポインタ算術を通るが、0 を掛けて足すだけなので結果は同じだ。

## 8.3.3 生成されたアセンブリを読む

8.3.2 の `walk.c` の `length` の出力を読む。`char *` は要素サイズが 1 なので、`imulq` と `idivq` が出ない形になる。

```c
int length(char *s) {
    char *p = s;
    while (*p) {
        p = p + 1;
    }
    return p - s;
}
```

`s` は `-8(%rbp)`、`p` は `-16(%rbp)` にある。

```asm
length:
  pushq %rbp
  movq %rsp, %rbp
  subq $16        , %rsp  # s と p の 16 バイト（7.2.3 のバックパッチの固定幅）
  movq %rdi, -8(%rbp)     # 引数 s をスタックへ

  leaq -16(%rbp), %rax    # char *p = s;
  pushq %rax
  leaq -8(%rbp), %rax
  movq (%rax), %rax
  popq %rcx
  movq %rax, (%rcx)       #   ポインタなので 8 バイト書く

.Lbegin_1:                # while (*p)
  leaq -16(%rbp), %rax
  movq (%rax), %rax
  movsbl (%rax), %eax     #   *p を 1 バイト読む
  cmpl $0, %eax           #   *p は char なので 32 ビットで比べる
  je .Lendwhile_1

  leaq -16(%rbp), %rax    # p = p + 1;
  pushq %rax
  leaq -16(%rbp), %rax
  movq (%rax), %rax       #   %rax = p
  pushq %rax
  movl $1, %eax
  movslq %eax, %rax       #   1 を 64 ビットに
  popq %rcx               #   要素サイズ 1 なので imulq なし
  addq %rcx, %rax         #   %rax = p + 1
  popq %rcx
  movq %rax, (%rcx)
  jmp .Lbegin_1
.Lendwhile_1:

  leaq -8(%rbp), %rax     # return p - s;
  movq (%rax), %rax       #   %rax = s
  pushq %rax
  leaq -16(%rbp), %rax
  movq (%rax), %rax       #   %rax = p
  popq %rcx
  subq %rcx, %rax         #   バイト数の差。要素サイズ 1 なので idivq なし
  leave
  ret
```

（実際の出力には、空行と `#` のコメントはない。読みやすさのために足した）

`while (*p)` の条件は、`p` ではなく `*p`（`char`）なので、`emit_cmp_zero` は 32 ビットの `cmpl` を出す。ポインタを扱う命令（`movq`、`addq`、`subq`）と、文字を扱う命令（`movsbl`、`cmpl`）が、型に応じて使い分けられている。

## 8.3.4 ここまでで作ったもの

- **ポインタ ± 整数**: `p + i`、`i + p`、`p - i`。要素サイズを掛け、64 ビットで計算する
- **ポインタ同士の差**: `p - q`。バイト数の差を要素サイズで割る
- **ポインタの比較**: `p < q`、`p == q`、`p != 0`、`if (p)` を 64 ビットで比べる

## まとめ

- `p + i` は、`i` バイトではなく `i` 要素ぶん進む。要素サイズは、ポインタの型の `base_size` から読む。
- ポインタ算術は `NODE_INDEX` の写しで、`movslq` → `imulq $N`（N は要素サイズ）→ `addq`。`p - q` は `subq` → `cqto` → `idivq`。
- `p + i` の型は `p` と同じポインタ型、`p - q` の型は `int`。`expr_type` がそれを知っていないと、`*(p + i)` を読むサイズも決まらない。
- アドレスは 64 ビット。`addl` / `cmpl` ではなく、`addq` / `cmpq` を使う。5.4.6 のゼロ拡張の規則は、`int` には便利だが、アドレスでは上位 32 ビットを消してしまう。
- 変えたのは `codegen.c` だけ。同じ木から、オペランドの型を見て、違う命令を出す。

## 次へ

これで発展編も終わりになる。

---

**次へ:** [トップページに戻る](../../../README-jp.md)
