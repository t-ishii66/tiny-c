# 8.2 メンバへのアクセス — `.` と `->`

`s.x` は「`s` のアドレス + `x` のオフセット」だ。あとは第6章の `gen_addr` / `gen_expr` の仕組みにそのまま乗る。

## 8.2.1 `s.x` のアドレス = `&s` + オフセット

```c
/* tiny-c のソース（codegen.c） ── gen_addr の switch 内。lvalue 側、s.x のアドレスを %rax に置く */
case NODE_MEMBER: {
    Member *m = member_of(node);             /* x のオフセットを引く */
    gen_addr(node->lhs);                     /* %rax = &s */
    if (m->offset != 0)
        fprintf(out, "  addq $%d, %%rax\n", m->offset);   /* %rax = &s + offset */
    return;
}
```

`gen_addr(node->lhs)` で構造体の先頭アドレスを求め、**オフセットを `addq` で足す**。オフセットが 0 のメンバ（先頭のメンバ）なら、足し算も要らない。

`struct Point p;` で `p.y = 4;` をコンパイルすると、こうなる（`p` はスタックの `-8(%rbp)` から 8 バイト）。

```asm
  leaq -8(%rbp), %rax     # %rax = &p
  addq $4, %rax           # %rax = &p.y（y のオフセットは 4）
  pushq %rax
  movl $4, %eax
  popq %rcx
  movl %eax, (%rcx)       # p.y = 4
```

`p.x = 3;` なら、`addq` の行がなくなるだけだ。

**足し算は `addq`（64 ビット）で行う**。アドレスは 64 ビットなので、32 ビットの `addl` で足すと上位 32 ビットが消えてしまう（8.3 節）。

## 8.2.2 第6章の仕組みにそのまま乗る

6.2 節の結論は「rvalue = lvalue + load」だった。`s.x` も同じで、値として読むときは `gen_addr` のあとに load を 1 段乗せる。

```c
/* tiny-c のソース（codegen.c） ── gen_expr の switch 内。rvalue 側、s.x の値を %eax/%rax に置く */
case NODE_MEMBER:
    /* s.x は *(&s.x) */
    gen_addr(node);
    emit_load(value_size(expr_type(node)));    /* メンバの型のサイズで読む */
    return;
```

代入 `s.x = 3;` のほうは、**新しいコードが 1 行も要らない**。6.2.5 の `NODE_ASSIGN` は左辺を `gen_addr` に任せているので、`gen_addr` に `NODE_MEMBER` を足した時点で、`s.x` は代入の左辺にも書けるようになっている。`&s.x` も同じ理由で動く。

| 書き方 | 経路 | 結果 |
|--------|------|------|
| `s.x = 3;`（lvalue） | `NODE_ASSIGN` → `gen_addr(MEMBER)` | `&s + offset` に store |
| `return s.x;`（rvalue） | `gen_expr(MEMBER)` → `gen_addr(MEMBER)` + load | `&s + offset` から load |
| `&s.x` | `UNARY &` → `gen_addr(MEMBER)` | `&s + offset` そのもの |

読み書きのサイズは、メンバの型で決まる。`struct Node` なら、`val` は `movl`（4 バイト）、`next` は `movq`（8 バイト）になる。`char` のメンバなら `movb` / `movsbl`（1 バイト）だ。これも第6章の `emit_load` / `emit_store` のままだ。

## 8.2.3 `p->x` は `(*p).x`

構造体へのポインタ `p` からメンバをたどる `p->x` は、C の定義では `(*p).x` と同じ意味だ。tiny-c はこれを **parser の段階で `(*p).x` に書き換えてしまい、`->` 専用のノードを作らない**。

```yacc
/* tiny-c のソース（parser.y） */
postfix
    ...
    | postfix ARROW IDENT                   { $$ = new_member_ref(new_unary('*', $1), $3); }  /* p->x は (*p).x */
    ;
```

`p->val` の AST は次のとおり。

```
MEMBER .val
  UNARY *
    IDENT p
```

これを `gen_addr` に渡すと:

1. `case NODE_MEMBER` が `gen_addr(UNARY *)` を呼ぶ
2. `case NODE_UNARY '*'`（6.2.4.2）は `gen_expr(p)` を呼ぶ ──「`*p` のアドレスは `p` の値」
3. `%rax` = `p` の値（構造体の先頭アドレス）に、オフセットを足す

連結リストをたどる関数で、引数 `p`（`struct Node *`、8.1.3 の `struct Node`）の `p->next` を読むと、こうなる（`p` は `-8(%rbp)` に置かれている）。

```asm
  leaq -8(%rbp), %rax     # %rax = &p
  movq (%rax), %rax       # %rax = p（構造体のアドレス）
  addq $8, %rax           # %rax = &p->next（next のオフセットは 8）
  movq (%rax), %rax       # %rax = p->next（ポインタなので 8 バイト）
```

`p->val` はオフセット 0 なので、`addq` がなく `movl (%rax), %eax` で読む。

> **Alice**: `->` のために新しい case を書くと思ってた。
>
> **Bob**: 書かなくていい。`*` のアドレスは 6.2 で作ってあるし、`.` のアドレスはさっき作った。`->` は、その 2 つを並べただけなんだ。
>
> **Alice**: 新しい記号なのに、中身は全部知ってる部品なのね。

## 8.2.4 後置演算子をつなげる ── `postfix` 規則

構造体が入ると、`n[i].val` や、表紙の `rects.c` の `p->pt[1].y` のように、添字とメンバのアクセスを続けて書きたくなる。第6章の文法では、添字は `IDENT '[' expr ']'` で、変数名の直後にしか書けなかった。

そこで、後ろに付く演算子（後置演算子）をまとめた `postfix` 規則を作る。

```yacc
/* tiny-c のソース（parser.y） */
unary
    : postfix                               { $$ = $1; }
    | '-' unary                             { $$ = new_unary('-', $2); }
    ...
    ;

postfix
    : primary                               { $$ = $1; }
    | postfix '[' expr ']'                  { $$ = new_index($1, $3); }
    | postfix '.' IDENT                     { $$ = new_member_ref($1, $3); }
    | postfix ARROW IDENT                   { $$ = new_member_ref(new_unary('*', $1), $3); }
    ;
```

`primary` から `IDENT '[' expr ']'` を外し、`postfix` に移した。**`postfix` は左再帰なので、左から順にくっつく**。`n[i].val` は `(n[i]).val`、`p->pt[1].y` は `((p->pt)[1]).y` になる。`p->pt[1].y` の AST は次のとおり。

```
MEMBER .y
  INDEX
    MEMBER .pt
      UNARY *
        IDENT p
    INT_LIT 1
```

下から読むと、`*p`（8.2.3）、`.pt`、`[1]`、`.y` の順に、後置演算子が 1 つずつ外側に重なっている。このコードは 8.2.7 で読む。

優先順位も C と同じになる。後置演算子は単項演算子より強いので、`&s.x` は `&(s.x)`、`*p.x` は `*(p.x)` と読まれる（`*p.x` は `p` がポインタならエラー。`(*p).x` か `p->x` と書く）。

## 8.2.5 型の推論 ── 構造体の情報を運ぶ

`gen_addr` がオフセットを引くには、`.` の左側がどの構造体なのかを知る必要がある。そのために `expr_type` に `NODE_MEMBER` を足す。

```c
/* tiny-c のソース（codegen.c） ── s.x の x を引く。左側は構造体でなければならない（ポインタは不可） */
static Member *member_of(Node *node) {
    Type *t = expr_type(node->lhs);
    if (!t->st || t->is_pointer || t->is_array) {
        fprintf(stderr, "left of .%s is not a struct\n", node->name);
        exit(1);
    }
    return find_member(t->st, node->name);
}

/* expr_type の switch 内 */
case NODE_MEMBER:
    return member_of(node)->type;            /* メンバの型 */
```

あわせて、`&`、`*`、`[]` の型の推論も、構造体の情報（`st`）を引き継ぐように直した。第6章では、`*p` の型を「サイズだけを持つ新しい `Type`」として作っていたので、`p` が `struct Node *` でも `*p` が構造体だと分からなかった。

```c
/* tiny-c のソース（codegen.c） ── expr_type の switch 内 */
case NODE_UNARY:
    if (node->op == '&')
        return type_ptr_to(expr_type(node->operand));   /* T → T* */
    if (node->op == '*')
        return type_base(expr_type(node->operand));     /* T* → T */
    return type_int();
case NODE_INDEX:
    return type_base(expr_type(node->lhs));             /* T[N] や T* → T */
```

`type_ptr_to(T)` は「T へのポインタ」の型を作る関数（8.1.5）、`type_base(T)` はその逆で、`T*` や `T[N]` から T を取り出す関数だ。どちらも `base_size` と `st` をまとめて引き継ぐ。これで `(*p).x`、`a[i].x`、`(&s)->x` のどれも、**左側が構造体だと分かる**。

## 8.2.6 構造体を丸ごと値として扱わない

tiny-c の構造体は、メンバを通して読み書きするか、アドレスを取るかのどちらかでしか使えない。**構造体を丸ごと 1 つの値として読み書きする式は、コンパイルエラーにする**。

```c
/* tiny-c のソース（codegen.c） */
/* 型 t の値を読み書きするバイト数。構造体は丸ごとの値にならない。
   配列も値にならない（読むときはアドレスに decay し、代入はできない） */
static int value_size(Type *t) {
    if (t->is_array) {
        fprintf(stderr, "array cannot be assigned (assign to its elements)\n");
        exit(1);
    }
    if (t->st && !t->is_pointer) {
        fprintf(stderr, "struct value is not supported (use s.x or &s)\n");
        exit(1);
    }
    return t->is_pointer ? 8 : t->base_size;
}
```

配列の行は、配列への代入（`r.pt = 0;` や `int a[3]; a = 0;`）を止めるためにある。配列を読むときは、`value_size` を呼ぶ前にアドレスへ decay させるので（6.2.6.1、8.2.7）、ここに配列が来るのは代入のときだけだ。第6章のコンパイラは、配列への代入を黙って先頭の要素への store にしていたが、ここで止まるようになる。

load と store のサイズを決める箇所（`IDENT`、`*p`、`a[i]`、`s.x` の読み出しと、代入と、初期化子付きの宣言）は、すべてこの `value_size` を通す。もしこの関数がないと、16 バイトの構造体を `emit_load(16)` で読もうとして、`movq`（8 バイト）で半分だけ読む、という間違ったコードを黙って出してしまう。

止まる例と、出るメッセージ（`n` は `struct Node n[3];`、`p` は `struct Node *p`、`r` は `struct Rect r;`）:

| 書き方 | メッセージ |
|--------|------------|
| `n[0] = n[1];`（構造体の代入） | `struct value is not supported (use s.x or &s)` |
| `struct Node m = n[0];`（構造体の初期化子） | `struct value is not supported (use s.x or &s)` |
| `int sum(struct Node p)`（値渡し） | `struct parameter is not supported (pass a pointer): p` |
| `p.val`（`p` がポインタ） | `left of .val is not a struct` |
| `n[0].value`（ないメンバ） | `no member value in struct Node` |
| `struct Node { int val; struct Node next; };` | `struct Node is not defined yet (use a pointer)` |
| `struct Node n;`（`Node` の定義より前） | `struct Node is not defined yet (use a pointer)` |
| `r.pt = 0;`（配列への代入） | `array cannot be assigned (assign to its elements)` |

値渡しの引数だけは、`gen_func` で引数を登録するときに別に確かめている。引数はレジスタで渡されるので、load / store を通らないからだ。

## 8.2.7 配列のメンバ ── メンバでも decay する

構造体のメンバには、配列も置ける。表紙の `rects.c` の `struct Rect` の `pt` がそうだ。

```c
// 入力プログラム
struct Rect { struct Point pt[2]; struct Rect *next; };   // pt はオフセット 0、next は 16（8.1.2）
```

配列のメンバは、配列の変数と同じく、式の中では **先頭要素のアドレス** に変わる（decay、6.2.6.1）。`r.pt` は「`r.pt` に入っている値」ではなく「`r.pt[0]` のアドレス」だ。だから `gen_expr` の `NODE_MEMBER` は、メンバが配列なら load をしない。

```c
/* tiny-c のソース（codegen.c） ── gen_expr の switch 内 */
case NODE_MEMBER:
    gen_addr(node);                          /* %rax = &s.x */
    if (expr_type(node)->is_array)
        return;                              /* 配列のメンバは、アドレスのまま（decay） */
    emit_load(value_size(expr_type(node)));
    return;
```

足したのはこの 2 行だけで、あとは今ある仕組みがそのまま働く。

- `p->pt[1]` は、8.2.4 の `postfix` 規則で `NODE_INDEX(p->pt, 1)` になる。6.2.4.3 の `NODE_INDEX` は、左側を `gen_expr` で評価してベースのアドレスにするので、decay した `p->pt` がそのままベースになる。要素サイズは `struct Point` の 8 で、`elem_size` が `st` の先から読む（8.1.7）。
- `r.pt + 1` は、8.3 節のポインタ算術がそのまま使える。`+` / `-` の片側がアドレスかどうかは `is_addr_type`（型がポインタか配列なら真を返す関数。第6章でポインタ算術のエラーを判定するために入れた）で見分けるので、配列のメンバもアドレスとして扱われる。

長方形の高さを返す関数（引数 `p` が `struct Rect *`）で `p->pt[1].y` を読むと、次のようになる（`p` は `-8(%rbp)`）。

```asm
  leaq -8(%rbp), %rax
  movq (%rax), %rax       # %rax = p = &p->pt（オフセット 0）。配列なので load しない
  pushq %rax
  movl $1, %eax           # 添字 1
  movslq %eax, %rax
  imulq $8, %rax          # × 要素サイズ 8（struct Point）
  popq %rcx
  addq %rcx, %rax         # %rax = &p->pt[1]
  addq $4, %rax           # %rax = &p->pt[1].y（y のオフセットは 4）
  movl (%rax), %eax       # %eax = p->pt[1].y
```

前半が 8.2.3 の `p->x`（`pt` はオフセット 0 なので `addq` もない）、中ほどが第6章の `a[i]`（`movslq` → `imulq` → `addq`）、最後が 8.2.1 の `.y`（`addq $4`）で、新しい命令は出てこない。

## 次へ

次の 8.3 節では、第7章まで止めていたポインタ算術を解禁する。

---

**次へ:** [8.3 ポインタ算術](03_ptr_arith.md)
