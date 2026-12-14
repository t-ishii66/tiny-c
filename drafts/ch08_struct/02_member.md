# 8.2 メンバへのアクセス — `.` と `->`

8.1 節では、構造体の **中** の並びを決めた。`struct Point` なら、`x` は先頭から 0 バイト目、`y` は 8 バイト目（オフセット）で、全体は 16 バイトだ。ここまでは、構造体がメモリのどこに置かれるかとは関係のない、構造体そのものの話だった。

この節では、その数字を使って `p.y` や `p->next_node` のアセンブリを出す。そのためには視点を切り替えて、**実行時に、構造体がメモリのどこに置かれているか** を考える。オフセットは「構造体の先頭から何バイト目か」しか教えてくれないので、まず構造体の先頭のアドレスが要るからだ。

## 8.2.1 構造体の変数は、スタックのどこにあるか

前の章までの 2 つのことを思い出しておく。

- **ローカル変数は、`%rbp` より下に置く**（3.2 節）。関数のローカル変数は、スタックフレームの中に `-8(%rbp)`、`-16(%rbp)`、…と下へ並ぶ。場所を決めるのは `add_local` で、型のサイズを 8 の倍数に切り上げた分だけ確保する。構造体の変数も同じで、`struct Point p;` なら 16 バイトを取る。`add_local` は第7章のままで、1 行も変えていない。変えたのは、`add_local` が呼ぶ `type_size` が構造体のサイズ（`st` の先の `size`、8.1.6）を返すようにしたところだけだ。
- **変数のアドレスは、`gen_addr` が `leaq` で求める**（6.2.4.1）。ローカル変数 `p` のアドレスは、`leaq -N(%rbp), %rax` の 1 命令で `%rax` に入る。代入は、左辺のアドレスをこうして求め、そこに値を書き込む（6.2.5.1）。

`main` の最初のローカル変数として `struct Point p;` を宣言すると、`p` は `%rbp` のすぐ下の 16 バイト、`-16(%rbp)` から `-1(%rbp)` に置かれる。`p` の先頭（= `p.x`）は `-16(%rbp)`、`p.y` はそこから 8 バイト先の `-8(%rbp)` だ。

![struct Point p のスタック上の位置: 構造体の中のオフセット 0 と 8 が、-16(%rbp) と -8(%rbp) に対応する。leaq -16(%rbp) で &p、addq $8 で &p.y](images/fig-8-10.svg)

上の段が 8.1 節の「構造体の中のオフセット」、下の段が実行時の「スタック上の位置」だ。2 つをつなぐのは足し算 1 つで、**メンバのアドレス = 構造体の先頭アドレス + メンバのオフセット** になる。

## 8.2.2 目標: `s.x` は「`&s` + オフセット」

8.2.1 の図をそのまま命令にする。`p.y = 4;` をコンパイルすると、次のアセンブリになってほしい。

```asm
  leaq -16(%rbp), %rax    # %rax = &p
  addq $8, %rax           # %rax = &p.y（y のオフセットは 8）
  pushq %rax
  movl $4, %eax
  popq %rcx
  movl %eax, (%rcx)       # p.y = 4
```

新しいのは 2 行目だけだ。1 行目で `p` の先頭アドレスを求め、2 行目で `y` のオフセット 8（8.1.1）を足す。残りは第6章の代入と同じ store だ。`p.x = 3;` なら、オフセットが 0 なので `addq` の行がなくなる。

**足し算は `addq`（64 ビット）で行う**。アドレスは 64 ビットなので、32 ビットの `addl` で足すと上位 32 ビットが消えてしまう（8.3 節）。

このコードを出すために足すのは、**`.` と `->` の処理だけ** だ。

| どこに | 何を | 項 |
|--------|------|----|
| 文法（`parser.y`） | `primary` に `.` と `->` の 2 行。添字の規則の左側を、変数名から `primary` に広げる | 8.2.3 |
| 型の推論（`codegen.c` の `expr_type`） | `.` の左側の構造体を引く。`*` と `[]` が構造体の情報を落とさないように直す | 8.2.4 |
| codegen（`gen_addr` / `gen_expr`） | `NODE_MEMBER` の case を 1 つずつ | 8.2.5 |

`n[i].val`、`(*p).x`、`p->next_node->val`、`b.name[1]` のような、ほかの書き方のための処理は足さない。どれも、第7章までの仕組みと組み合わさって自然に動く（8.2.6）。

## 8.2.3 文法: `[]`、`.`、`->` を `primary` の後ろに付ける

第7章の文法で、変数名や `( 式 )`、`a[i]` を読むのは `primary` の規則だった。その後ろに `.` と `->` を付けられるように、2 行足す。あわせて、添字 `[]` の左側も、変数名（`IDENT`）から `primary` に広げる。

```yacc
/* tiny-c のソース（parser.y） */
primary
    : INT_LIT                               { $$ = new_int_lit($1); }
    ...
    | IDENT                                 { $$ = new_ident($1); }
    | IDENT '(' args ')'                    { $$ = new_call($1, $3); }
    | primary '[' expr ']'                  { $$ = new_index($1, $3); }                         /* 変更: IDENT → primary */
    | primary '.' IDENT                     { $$ = new_member_ref($1, $3); }                    /* 追加 */
    | primary ARROW IDENT                   { $$ = new_member_ref(new_unary('*', $1), $3); }    /* 追加: p->x は (*p).x */
    | '(' expr ')'                          { $$ = $2; }
    ;
```

`.` は、`NODE_MEMBER` のノードを作る。左側（`lhs`）が構造体、`name` がメンバの名前だ。

`->` には専用のノードを作らない。C の定義では、`p->x` は `(*p).x` と同じ意味だ。そこで **parser の段階で `(*p).x` に書き換えてしまう**。

![p->x は parser が (*p).x に書き換える: MEMBER .x の下に UNARY *、その下に IDENT p](images/fig-8-11.svg)

この書き換えのおかげで、`->` のための codegen は 1 行も要らない（8.2.6）。

添字の規則は、第6章では `IDENT '[' expr ']'` で、`[]` は変数名の直後にしか付かなかった。左側を `primary` に広げると、`b.name[1]`（配列のメンバの要素）や `p->s[1]`（ポインタのメンバの指す先）のように、メンバの後ろにも `[]` を付けられる。作るノードは第6章と同じ `NODE_INDEX` だ。第6章の `NODE_INDEX` の codegen は、左側が変数名でなければ `gen_expr` でベースのアドレスを求めるように、もともと書いてある（6.2.4.3）ので、変えなくてよい（要素サイズを `elem_size` で読むようにしたのは 8.1.6）。

こうして、**`[]`、`.`、`->` の 3 つは、どれも `primary` の後ろに付き、結果がまた `primary` になる**。だから、続けていくつでも付けられる（8.2.6）。

## 8.2.4 型: `.` の左側がどの構造体かを知る

8.2.2 の `addq $8` を出すには、`y` のオフセットが要る。オフセットは `Struct` の中の `Member` にあるので（8.1.2）、`.` の左側がどの構造体なのかを、型から知る必要がある。そのために `expr_type` に `NODE_MEMBER` を足す。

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

`member_of` は、左側の型の `st` から `Struct` をたどり、名前でメンバを引く。`find_member` は、見つからなければ `no member ... in struct ...` で止まる。

既存のコードで 1 か所だけ直すところがある。`*` と `[]` の型の推論だ。第7章では、`*p` や `a[i]` の型を「サイズだけを持つ新しい `Type`」として作り直していたので、構造体の情報（`st`）が落ちてしまう。これでは、`p->x`（= `(*p).x`）や `n[i].val` で、`.` の左側が構造体だと分からない。そこで、型をそのまま引き継ぐように直す。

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

`type_ptr_to(T)` は「T へのポインタ」の型を作る関数（8.1.4）、`type_base(T)` はその逆で、`T*` や `T[N]` から T を取り出す関数だ。どちらも `base_size` と `st` をまとめて引き継ぐ。

型からは、読み書きのバイト数も決まる。`struct Node` なら、`val` は `movl`（4 バイト）、`next_node` は `movq`（8 バイト）で読み書きする。このバイト数を返すのが `value_size` で、**構造体を丸ごと 1 つの値として読み書きしようとしたら、ここで止める**。

```c
/* tiny-c のソース（codegen.c） ── 型 t の値を読み書きするバイト数。構造体も配列も、丸ごとの値にならない */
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

load と store のサイズを決める箇所（`IDENT`、`*p`、`a[i]`、`s.x` の読み出しと、代入と、初期化子付きの宣言）は、すべてこの `value_size` を通す。もしこの関数がないと、16 バイトの構造体を `emit_load(16)` で読もうとして、`movq`（8 バイト）で半分だけ読む、という間違ったコードを黙って出してしまう。

配列の行は、配列への代入（`b.name = "hi";` や `int a[3]; a = 0;`）を止めるためにある。配列を読むときは、`value_size` を呼ぶ前にアドレスへ decay させるので（6.2.6.1、8.2.5）、ここに配列が来るのは代入のときだけだ。第7章のコンパイラは、配列への代入を黙って先頭の要素への store にしていたが、ここで止まるようになる。

## 8.2.5 codegen: アドレスを求め、必要なら読む

型からオフセットが引けるようになったので、8.2.2 のコードを出せる。まず `gen_addr` に `NODE_MEMBER` を足す。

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

`gen_addr(node->lhs)` で構造体の先頭アドレスを求め、**オフセットを `addq` で足す**。オフセットが 0 のメンバ（先頭のメンバ）なら、足し算も要らない。これが 8.2.2 の 1、2 行目だ。

値として読むほうは、6.2 節の結論「rvalue = lvalue + load」のとおり、`gen_addr` のあとに load を 1 段乗せる。

```c
/* tiny-c のソース（codegen.c） ── gen_expr の switch 内。rvalue 側、s.x の値を %eax/%rax に置く */
case NODE_MEMBER:
    gen_addr(node);                          /* %rax = &s.x */
    if (expr_type(node)->is_array)
        return;                              /* 配列のメンバは、アドレスのまま（decay） */
    emit_load(value_size(expr_type(node)));  /* メンバの型のサイズで読む */
    return;
```

途中の `if` は、配列のメンバのためにある。`struct Buf { int len; char name[8]; }` の `name` のような配列のメンバは、配列の変数と同じく、式の中では **先頭要素のアドレス** に変わる（decay、6.2.6.1）。`b.name` は「`b.name` に入っている値」ではなく「`b.name[0]` のアドレス」なので、load をしない。

代入 `s.x = 3;` のほうは、**新しいコードが 1 行も要らない**。6.2.5 の `NODE_ASSIGN` は左辺を `gen_addr` に任せているので、`gen_addr` に `NODE_MEMBER` を足した時点で、`s.x` は代入の左辺にも書けるようになっている。`&s.x` も同じ理由で動く。

| 書き方 | 経路 | 結果 |
|--------|------|------|
| `s.x = 3;`（lvalue） | `NODE_ASSIGN` → `gen_addr(MEMBER)` | `&s + offset` に store |
| `return s.x;`（rvalue） | `gen_expr(MEMBER)` → `gen_addr(MEMBER)` + load | `&s + offset` から load |
| `&s.x` | `UNARY &` → `gen_addr(MEMBER)` | `&s + offset` そのもの |

足したコードは、これで全部だ。

## 8.2.6 ほかの書き方は、既存の仕組みで動く

8.2.3〜8.2.5 で足したのは `.` と `->` の処理だけだが、それで書けるようになる式は、`s.x` と `p->x` にとどまらない。

### `p->x` ── `*` は第6章のまま

8.2.3 で、`p->x` は parser が `(*p).x` に書き換えた。`p->val` を `gen_addr` に渡すと、次の順に呼ばれる。

![p->val の gen_addr の呼び出し経路: gen_addr(MEMBER .val) が gen_addr(UNARY *) を呼び、それが gen_expr(IDENT p) を呼ぶ。最後にオフセットを足す](images/fig-8-12.svg)

1. `case NODE_MEMBER`（8.2.5）が `gen_addr(UNARY *)` を呼ぶ
2. `case NODE_UNARY '*'`（6.2.4.2）は `gen_expr(p)` を呼ぶ ──「`*p` のアドレスは `p` の値」
3. `%rax` = `p` の値（構造体の先頭アドレス）に、オフセットを足す

連結リストをたどる関数で、引数 `p`（`struct Node *`）の `p->next_node` を読むと、こうなる（`p` は `-8(%rbp)` に置かれている）。

```asm
  leaq -8(%rbp), %rax     # %rax = &p
  movq (%rax), %rax       # %rax = p（構造体のアドレス）
  addq $8, %rax           # %rax = &p->next_node（next_node のオフセットは 8）
  movq (%rax), %rax       # %rax = p->next_node（ポインタなので 8 バイト）
```

`p->val` はオフセット 0 なので、`addq` がなく `movl (%rax), %eax` で読む。

> **Alice**: `->` のために新しい case を書くと思ってた。
>
> **Bob**: 書かなくていい。`*` のアドレスは 6.2 で作ってあるし、`.` のアドレスはさっき作った。`->` は、その 2 つを並べただけなんだ。
>
> **Alice**: 新しい記号なのに、中身は全部知ってる部品なのね。

### そのほかの書き方

8.2.3 で、`[]`、`.`、`->` の左側を `primary` にした。`primary` には変数名のほかに、`( 式 )`、そして `[]`、`.`、`->` を付けた結果そのものも入る。だから、次の書き方も、何も足さずに書ける（`b` は `struct Buf b;`）。

| 書き方 | 意味 | なぜ動くか |
|--------|------|------------|
| `n[i].val` | 配列の要素のメンバ | `n[i]` は第6章からある `primary`。型は 8.2.4 の `[]` の修正で `struct Node` になる |
| `(*p).val` | `p->val` と同じ | `( 式 )` も `primary`。parser が `->` から作る木と、まったく同じ木になる |
| `p->next_node->val` | 次のノードの値 | `p->next_node` がまた `primary` になるので、続けて `->` を付けられる |
| `p->rb.y` | メンバの構造体のメンバ | 同じく、`p->rb` に続けて `.` を付けられる。オフセットを 2 回足す |
| `b.name[1]` | 配列のメンバの要素 | `b.name` に続けて `[]`。`b.name` は 8.2.5 で decay してアドレスになり、第6章の `NODE_INDEX` がそれをベースに要素のアドレスを求める |
| `(n + 1)->val` | ポインタ算術の結果のメンバ | `( 式 )` に `->`。`n + 1` は 8.3 節のポインタ算術 |
| `&s.x` | メンバのアドレス | `&` は `unary` の段、`.` は `primary` の段にあるので、`&(s.x)` と読まれる（8.2.5 の表） |

表紙の `rects.c` の `p->rb.y`（`struct Rect` の `rb` はオフセット 24、`struct Point` の `y` はオフセット 8）は、次のようになる（`p` は `-8(%rbp)`）。

```asm
  leaq -8(%rbp), %rax
  movq (%rax), %rax       # %rax = p（構造体のアドレス）
  addq $24, %rax          # %rax = &p->rb（rb のオフセットは 24）
  addq $8, %rax           # %rax = &p->rb.y（y のオフセットは 8）
  movl (%rax), %eax       # %eax = p->rb.y
```

`.` が 1 つ増えるたびに、`addq` が 1 行増えるだけだ。

## 8.2.7 書けないもの

tiny-c の構造体は、メンバを通して読み書きするか、アドレスを取るかのどちらかでしか使えない（第8章の表紙）。止まる例と、出るメッセージ、止める場所をまとめる（`n` は `struct Node n[3];`、`p` は `struct Node *p`、`b` は `struct Buf b;`）。

| 書き方 | メッセージ | 止める場所 |
|--------|------------|------------|
| `n[0] = n[1];`（構造体の代入） | `struct value is not supported (use s.x or &s)` | `value_size`（8.2.4） |
| `struct Node m = n[0];`（構造体の初期化子） | `struct value is not supported (use s.x or &s)` | `value_size`（8.2.4） |
| `p.val`（`p` がポインタ） | `left of .val is not a struct` | `member_of`（8.2.4） |
| `n[0].value`（ないメンバ） | `no member value in struct Node` | `find_member`（8.2.4） |
| `b.name = "hi";`（配列への代入） | `array cannot be assigned (assign to its elements)` | `value_size`（8.2.4） |
| `struct Node { int val; struct Node next_node; };` | `struct Node is not defined yet (use a pointer)` | `require_defined`（8.1.8） |
| `struct Node n;`（`Node` の定義より前） | `struct Node is not defined yet (use a pointer)` | `require_defined`（8.1.8） |
| `int sum(struct Node p)`（値渡し） | `struct parameter is not supported (pass a pointer): p` | `gen_func` |

値渡しの引数だけは、`gen_func` で引数を登録するときに別に確かめている。引数はレジスタで渡されるので、load / store を通らないからだ。

## 次へ

次の 8.3 節では、第7章まで止めていたポインタ算術を解禁する。

---

**次へ:** [8.3 ポインタ算術](03_ptr_arith.md)
