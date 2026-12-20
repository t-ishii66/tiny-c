# 8.4 完全形とビルド

第7章で完成したコンパイラ（最適化、バックパッチ、ブロックスコープ、ピープホール）に足した変更を、ファイルごとに並べる（行数は空行を除く）。最後に、構造体のプログラムを動かして、生成されたアセンブリを読む。

| ファイル | 変更 | 追加 | 削除 |
|----------|------|------|------|
| `lexer.l` | `struct` キーワードと、`->`・`.` の 2 記号（8.1.3） | 3 | 0 |
| `parser.y` | 構造体の定義と、`struct S` / `struct S *` の型（8.1.4）。`primary` に `.` と `->` の 2 行、添字の左側を `primary` に（8.2.3） | 26 | 8 |
| `ast.h` | `Type.st`、`Struct`、`Member`（8.1.2）と、`NODE_MEMBER`（8.2.3） | 32 | 2 |
| `ast.c` | 構造体の表と、オフセットを決める `define_struct`（8.1.5〜8.1.8）。`round_up_8` を `codegen.c` から移す | 99 | 4 |
| `codegen.c` | `s.x` のアドレス（8.2 節）。**ポインタ算術**（8.3.3、8.3.4）。**ポインタの比較を 64 ビットに**（8.3.5）。構造体を丸ごと値として使う式はエラー（8.2.4）。グローバル変数に `.align 8`（8.4.4） | 146 | 49 |
| `optimize.c` | `s.x` の中にある添字やポインタの式も畳み込む（8.4.5） | 5 | 0 |
| `main.c` / `Makefile` | 変更なし | 0 | 0 |

**第7章のバックパッチ、ブロックスコープ、ピープホールは、手を入れなくても構造体のプログラムにそのまま働く**（AST の最適化だけは、新しいノードをたどる 5 行を足す）。

## 8.4.1 lexer.l — 1 キーワードと 2 記号

8.1.3 の 3 行（`struct`、`->`、`.`）を足すだけだ。

## 8.4.2 parser.y — 構造体の定義、型、`.` と `->`

差分の多くは、8.1.4（構造体の定義と型）、8.1.8（変数の宣言）、8.2.3（`.` と `->`）で全文を見た。ここでは、まだ見ていない宣言部と `top_levels` だけを載せる。完全版は `steps/ch08/src/parser.y`。

```yacc
/* tiny-c のソース（parser.y） */
%union {
    ...
    Type *type;
    Member *member;                                           /* 追加 */
}

%token INT CHAR VOID RETURN IF ELSE WHILE STRUCT              /* STRUCT を追加 */
%token EQ_OP NE_OP LE_OP GE_OP ARROW                          /* ARROW を追加 */

%type <member> members                                        /* 追加 */

top_levels
    : /* empty */                           { $$ = NULL; }
    | top_level top_levels                  { $$ = $1 ? new_node_list($1, $2) : $2; }   /* 変更: 構造体の定義は AST に残さない */
    ;
```

文法規則の変更は、次のとおり。

| 規則 | 変更 | 本文 |
|------|------|------|
| `top_level` | 構造体の定義 `STRUCT IDENT '{' members '}' ';'` を追加。グローバル変数の 2 つの規則は、先頭で `require_defined` を呼ぶ | 8.1.4、8.1.8 |
| `members` | 新しい規則。メンバの宣言（ふつうの形と配列の形）を並べる | 8.1.4 |
| `type` | `STRUCT IDENT` と `STRUCT IDENT '*'` を追加 | 8.1.4 |
| `stmt` | 初期化子なしの宣言 `type IDENT ';'`（構造体だけ）を追加。ローカル変数の規則は、先頭で `require_defined` を呼ぶ | 8.1.8 |
| `primary` | `primary '.' IDENT` と `primary ARROW IDENT` の 2 行を追加。添字の `IDENT '[' expr ']'` を `primary '[' expr ']'` に変える。`unary` は第7章のまま | 8.2.3 |

bison の衝突（conflict）は増えない。`%expect 1`（dangling-else）のままでよい。

## 8.4.3 ast.h / ast.c — 構造体の表と型の関数

`ast.h` には、8.1.2 の `Type.st`、`Struct`、`Member` と、`NODE_MEMBER` を足す。関数の宣言は次のとおり。

```c
/* tiny-c のソース（ast.h） ── 型を作る関数 */
Type *type_array(Type *base, int n);    /* T[n]（変更: 要素の型を受け取る） */
Type *type_struct(Struct *st);          /* struct S（追加） */
Type *type_ptr_to(Type *base);          /* T*（追加: 構造体の情報も引き継ぐ） */
Type *type_base(Type *t);               /* T* や T[n] から T を取り出す（追加） */

/* 構造体の表（parser が埋める）── すべて追加 */
int round_up_8(int n);                        /* 8 の倍数に切り上げる（codegen.c から移した） */
Struct *get_struct(char *name);               /* 引く。なければ空の構造体を作る */
void define_struct(char *name, Member *members);
void require_defined(Type *t);                /* 値として置く構造体が未定義ならエラー */
int elem_size(Type *t);                       /* T のサイズ。構造体なら st->size */
Member *find_member(Struct *st, char *name);
Member *new_member(char *name, Type *type, Member *next);

Node *new_member_ref(Node *lhs, char *name);  /* NODE_MEMBER（追加） */
```

`ast.c` の追加の大半は、8.1.5 の `get_struct`、8.1.6 の `define_struct`（`add_local` と同じ `round_up_8` で、メンバを 8 バイトの区画に置く）と `elem_size`、8.1.8 の `require_defined` だ。`type_struct` は `base_size` を設定せず、`type_size` も `elem_size` を通す（8.1.6）。`--dump-ast` も `MEMBER .x` と `struct S*` を表示するようにした。

## 8.4.4 codegen.c — 4 つの変更

`codegen.c` の変更は、目的で 4 つに分かれる。

| 目的 | 中身 | 説明 |
|------|------|------|
| 構造体 | `NODE_MEMBER` の `gen_addr` / `gen_expr` / `expr_type`、`member_of`、`expr_type` の `*` と `[]` が構造体の情報を引き継ぐ修正、`value_size`（構造体を丸ごと読み書きする式と、配列への代入を止める）、配列のメンバの decay、値渡しの引数のエラー | 8.2 |
| ポインタ算術 | `gen_ptr_arith`、`gen_ptr_diff`、`expr_type` の `NODE_BINARY` | 8.3.3、8.3.4 |
| 64 ビットの比較 | `emit_compare` に `cmpq`、`emit_cmp_zero`（`if` / `while` / `!`） | 8.3.5 |
| グローバル変数の揃え方 | `.bss` の各変数の前に `.align 8` | この項 |

既存のコードを書き換えたのは、次の箇所だ（新しい関数の中身は、8.2 節と 8.3 節で見た）。

```c
/* tiny-c のソース（codegen.c） ── gen_expr の switch 内 */
case NODE_IDENT:
    ...
    emit_load(value_size(v->type));              /* 変更: 読むサイズは value_size で決める（8.2.4） */
case NODE_INDEX:
    gen_addr(node);
    emit_load(value_size(expr_type(node)));      /* 変更: 同上 */
    return;
case NODE_MEMBER:                                /* 追加（8.2.5） */
    gen_addr(node);
    if (expr_type(node)->is_array)
        return;                                  /* 配列のメンバは、アドレスのまま */
    emit_load(value_size(expr_type(node)));
    return;
case NODE_BINARY:
    if ((node->op == '+' || node->op == '-') &&
        (is_addr_type(expr_type(node->lhs)) || is_addr_type(expr_type(node->rhs)))) {
        gen_ptr_arith(node);                     /* 変更: 第7章まではここでエラー（8.3.3） */
        return;
    }
    ...
    case '<': emit_compare(node, "setl"); return; /* 変更: node を渡して、オペランドの型を見る（8.3.5） */
    ...
```

```c
/* tiny-c のソース（codegen.c） ── gen_stmt の switch 内（NODE_WHILE も同じ。gen_expr の ! も emit_cmp_zero に替えた） */
case NODE_IF:
    gen_expr(node->cond);
    emit_cmp_zero(node->cond);                   /* 変更: cmpl $0 を、型を見て cmpq / cmpl に（8.3.5） */
    ...

/* gen_func ── 引数の登録 */
for (NodeList *l = fn->params; l; l = l->next) {
    Type *pt = l->node->type;
    if (pt->st && !pt->is_pointer) {             /* 追加: 構造体の値渡しはエラー */
        fprintf(stderr, "struct parameter is not supported (pass a pointer): %s\n", l->node->name);
        exit(1);
    }
    ...
```

削除した行は、`gen_addr` の `NODE_INDEX` で要素サイズを `t->base_size` から読んでいた行（`elem_size(t)` に替えた。8.1.6）、第7章まで残っていたポインタ算術のエラー（`gen_ptr_arith` の呼び出しに置き換えた）、`expr_type` の `&` / `*` / `[]`（`type_ptr_to` と `type_base` を使う形に書き直した）、load / store のサイズを `value_size` にまとめた箇所、比較の `cmpl` を `emit_compare` / `emit_cmp_zero` に置き換えた箇所だ。

構造体のローカル変数も `add_local` がその場で確保し、大きさは `type_size`（構造体なら `st->size`）から決まる。兄弟ブロックでスロットを使い回す仕組み（7.3.5）も、そのまま構造体に働く。

グローバル変数には、1 行だけ足した。第6章からのグローバル変数は、`.bss` に `.zero N`（N は型のサイズ）で詰めて並べていた（6.3.2）。そのままだと、`char c;` のすぐ後ろの `struct Point g;` は 8 の倍数でない番地から始まり、メンバも 8.1.1 の区画どおりには揃わない。そこで、各変数の前に `.align 8` を出し、ローカル変数やメンバと同じく、8 の倍数の番地から置く。

```c
/* tiny-c のソース（codegen.c） ── codegen 関数の中、.bss の出力 */
    int sz = type_size(n->type);
    fprintf(out, "  .align 8\n");                    /* 追加: 8 の倍数の番地から置く */
    fprintf(out, "  .globl %s\n", n->name);
    fprintf(out, "%s:\n", n->name);
    fprintf(out, "  .zero %d\n", sz);
```

`.align 8` は、アセンブラに「次の位置を 8 の倍数まで進めよ」と指示する疑似命令だ。進めた分の隙間は使わない。

完全版は `steps/ch08/src/codegen.c`。

## 8.4.5 optimize.c — `NODE_MEMBER` をたどる

```c
/* tiny-c のソース（optimize.c） */
case NODE_MEMBER:                                             /* 追加 */
    /* lhs stays an lvalue: only subscripts and pointer operands inside
       it can fold (a[1 + 1].x, (*(p + 0)).x). */
    node->lhs = optimize_ast(node->lhs);
    return node;
```

`s.x` の `s` の側（`lhs`）をたどって、中にある定数の式を畳み込む。`lhs` は代入先にもなる式だが、たどった先で書き換わるのは添字（`a[1 + 1]` の `1 + 1`）や間接参照の中身（`p->x` は `(*p).x` なので、`(p + 0)->x` の `p + 0`）だけで、式そのものが代入先でなくなることはない。

この 5 行がなくても、出力は正しい。`NODE_MEMBER` の下を最適化しないだけだ。

## 8.4.6 main.c / Makefile — 変更なし

## 8.4.7 ビルドして動かす

```bash
$ make
$ ./tinyc rects.c > rects.s && gcc -o rects rects.s && ./rects
largest: r[2], area 9
```

（`rects.c` は第8章の表紙のコード）

### 連結リスト

8.1 節から使ってきた `struct Node` で、連結リストの値を足し合わせる。

```c
// 入力プログラム（list.c）
struct Node { int val; struct Node *next_node; };

int sum(struct Node *p) {
    int s = 0;
    while (p != 0) {
        s = s + p->val;
        p = p->next_node;
    }
    return s;
}

int main() {
    struct Node n[3];
    n[0].val = 1; n[0].next_node = &n[1];
    n[1].val = 2; n[1].next_node = &n[2];
    n[2].val = 3; n[2].next_node = 0;
    return sum(&n[0]);
}
```

```bash
$ ./tinyc list.c > list.s && gcc -o list list.s && ./list; echo $?
6
```

`p->val` と `p->next_node` は 8.2.6、`while (p != 0)` の 64 ビットの比較は 8.3.5 で見たコードになる。

### エラーになる例

```bash
$ ./tinyc assign.c
struct value is not supported (use s.x or &s)
```

（`assign.c` は `n[0] = n[1];` を含むプログラム）

### 第7章の仕組みと一緒に動く

```c
// 入力プログラム（scope.c）
struct Point { int x; int y; };

int main() {
    int r = 0;
    { struct Point a; a.x = 10; a.y = 20; r = r + a.x + a.y; }
    { struct Point b; b.x = 3; b.y = 4; r = r + b.x * b.y; }
    struct Point arr[3];
    struct Point *p = &arr[0];
    arr[2].x = 5;
    (p + (1 + 1))->x = (p + (1 + 1))->x + 1;
    (p + 0)->y = 7;
    return r + arr[2].x - 6 + arr[0].y - 7;
}
```

```bash
$ ./tinyc scope.c > scope.s && gcc -o scope scope.s && ./scope; echo $?
42
$ ./tinyc --no-opt scope.c > scope.s && gcc -o scope scope.s && ./scope; echo $?
42
```

- 兄弟ブロックの `a` と `b` は、同じスロットを使い回す（7.3.5）。ブロックを出たあとの `arr` も、その場所から使う。フレームは `r` 8、`arr` 48、`p` 8 の 64 バイトで、プロローグはバックパッチで `subq $64` になる。使い回さなければ、`a` と `b` の 16 バイトずつが加わって 96 バイトになる。
- `p + (1 + 1)` は、AST の最適化（7.1.1）で `p + 2` に畳み込まれてから、8.3.3 のポインタ算術でスケーリングされる。
- `(p + 0)->y` の `p + 0` は、代数的単純化（7.1.2）で `p` になる。`--no-opt` なら `p + 0` のままポインタ算術を通るが、0 を掛けて足すだけなので結果は同じだ。

## 8.4.8 生成されたアセンブリを読む

いちばん小さな構造体のプログラムで、出力を読む。

```c
// 入力プログラム（point.c）
struct Point { int x; int y; };

int main() {
    struct Point p;
    p.x = 3;
    p.y = 4;
    return p.x * p.x + p.y * p.y;   // 25
}
```

`main` の出力は次のとおり（先頭の `.text` / `.globl` の行は省いた）。`p` はスタックの `-16(%rbp)` から 16 バイトで、`p.x` が `-16(%rbp)`、`p.y` が `-8(%rbp)` にある。

```asm
main:
  pushq %rbp
  movq %rsp, %rbp
  subq $16        , %rsp  # p の 16 バイト（7.2.3 のバックパッチの固定幅）

  leaq -16(%rbp), %rax    # p.x = 3
  pushq %rax              #   &p.x = &p（オフセット 0 なので addq なし）
  movl $3, %eax
  popq %rcx
  movl %eax, (%rcx)

  leaq -16(%rbp), %rax    # p.y = 4
  addq $8, %rax           #   &p.y = &p + 8
  pushq %rax
  movl $4, %eax
  popq %rcx
  movl %eax, (%rcx)

  leaq -16(%rbp), %rax    # p.y * p.y（右辺から）
  addq $8, %rax
  movl (%rax), %eax
  pushq %rax
  leaq -16(%rbp), %rax
  addq $8, %rax
  movl (%rax), %eax
  popq %rcx
  imull %ecx, %eax
  pushq %rax

  leaq -16(%rbp), %rax    # p.x * p.x
  movl (%rax), %eax
  pushq %rax
  leaq -16(%rbp), %rax
  movl (%rax), %eax
  popq %rcx
  imull %ecx, %eax

  popq %rcx               # p.x*p.x + p.y*p.y
  addl %ecx, %eax
  leave
  ret
```

（実際の出力には、空行と `#` のコメントはない。読みやすさのために足した）

構造体だからといって、特別な命令は出てこない。メンバのアクセスは `leaq`（構造体の先頭）と `addq $N`（N はオフセット）だけで、読み書きは第6章と同じ `movl` だ。関数の最後の暗黙の `return 0` は、`ret` の後ろのデッドコードとして、ピープホール（7.4.5）が消している。

ただし、無駄も目立つ。`p.y` のアドレスは `-8(%rbp)` と決まっているのに、毎回 `leaq -16(%rbp), %rax` と `addq $8, %rax` の 2 命令で求めている。`pushq` / `popq` の組も多い。第7章の最適化は、このコードにはほとんど効かない。定数どうしの演算はなく、`pushq` と `popq` の間には必ず別の命令が挟まっているので、隣り合った 2 行だけを見るピープホール（7.4.3）には当たらない。これを取るには、7.4.6 で見たような、もっと広い範囲を見る最適化が要る。

## 8.4.9 ここまでで作ったもの

- **構造体**: 定義、ローカル変数・グローバル変数、構造体へのポインタ、構造体の配列、構造体の中の構造体、配列のメンバ、自分を指すポインタ（連結リスト）
- **メンバへのアクセス**: `s.x` と `p->x`。`n[i].val`、`p->next_node->val`、`p->rb.y`、`b.name[1]`、`(n + 1)->val` も、足したコードなしで書ける
- **ポインタ算術**: `p + i`、`i + p`、`p - i`、`p - q`。要素サイズでスケーリングし、64 ビットで計算する
- **ポインタの比較**: `p == q`、`p != 0`、`if (p)` を 64 ビットで比べる

## まとめ

- 構造体のメンバは宣言の順に、8 バイトの区画に並ぶ（ローカル変数と同じ割り切り）。構造体のサイズは、使った区画の合計。
- `Type` に、構造体を指す `st` を足した。構造体のサイズは `Type` に写さず、`st` の先の `size` の 1 か所にだけ置く。要素サイズは `elem_size` で読むので、`a[i]` のスケーリングも構造体の配列でそのまま動く。定義の途中の構造体を指すポインタ（連結リストの `next_node`）も、特別扱いなしに書ける。
- `s.x` のアドレスは `&s + オフセット`。足したのは `.` と `->` の処理だけで、`p->x` は parser が `(*p).x` と同じ木にするので、専用のコードは要らない。`[]`、`.`、`->` はどれも `primary` の後ろに付くので、ほかの書き方は、第7章までの codegen がそのまま面倒を見る。
- 構造体を丸ごと 1 つの値として読み書きする式は、`value_size` でエラーにする。
- ポインタ算術は `NODE_INDEX` の写しで、`movslq` → `imulq $N`（N は要素サイズ）→ `addq`。`p - q` は `subq` → `cqto` → `idivq`。
- アドレスは 64 ビット。`addl` / `cmpl` ではなく、`addq` / `cmpq` を使う。5.4.6 のゼロ拡張の規則は、`int` には便利だが、アドレスでは上位 32 ビットを消してしまう。

## 次へ

これで発展編も終わりになる。

---

**次へ:** [トップページに戻る](../../README-jp.md)
