# 8.2 メンバへのアクセス — `.` と `->`

8.1 節では、構造体の **中** の並びを決めた。`struct Point` なら、`x` は先頭から 0 バイト目、`y` は 8 バイト目（オフセット）で、全体は 16 バイトだ。ここまでは、構造体がメモリのどこに置かれるかとは関係のない、構造体そのものの話だった。

この節では、その数字を使って `p.y` や `p->next_node` のアセンブリを出す。そのためには視点を切り替えて、**実行時に、構造体がメモリのどこに置かれているか** を考える。オフセットは「構造体の先頭から何バイト目か」しか教えてくれないので、まず構造体の先頭のアドレスが要るからだ。

## 8.2.1 構造体の変数は、スタックのどこにあるか

前の章までの 2 つのことを思い出しておく。

- **ローカル変数は、`%rbp` より下に置く**（3.2 節）。関数のローカル変数は、スタックフレームの中に `-8(%rbp)`、`-16(%rbp)`、…と下へ並ぶ。場所を決めるのは `add_local` で、型のサイズを 8 の倍数に切り上げた分だけ確保する。構造体の変数も同じで、`struct Point p;` なら 16 バイトを取る。`add_local` は第7章のままで、1 行も変えていない。変えたのは、`add_local` が呼ぶ `type_size` が構造体のサイズ（`st` の先の `size`、8.1.6）を返すようにしたところだけだ。
- **変数のアドレスは、`gen_addr` が `leaq` で求める**（6.2.4.1）。ローカル変数 `p` のアドレスは、`leaq -N(%rbp), %rax` の 1 命令で `%rax` に入る。代入は、左辺のアドレスをこうして求め、そこに値を書き込む（6.2.5.1）。

1 つ目の、スタックフレームの形を図で思い出しておく。

![一般的なスタックフレーム: 上から呼び出し元のフレーム、戻り番地（+8(%rbp)）、旧 %rbp（0(%rbp)、%rbp が指す）、ローカル変数（-8(%rbp)、-16(%rbp)、…、-N(%rbp)、%rsp が下端を指す）](images/fig-8-10.svg)

`main` の最初のローカル変数として `struct Point p;` を宣言すると、`p` は `%rbp` のすぐ下の 16 バイト、`-16(%rbp)` から `-1(%rbp)` に置かれる。`p` の先頭（= `p.x`）は `-16(%rbp)`、`p.y` はそこから 8 バイト先の `-8(%rbp)` だ。

![struct Point p のスタック上の位置: 構造体の中のオフセット 0 と 8 が、-16(%rbp) と -8(%rbp) に対応する。leaq -16(%rbp) で &p、addq $8 で &p.y](images/fig-8-11.svg)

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

ここから、このアセンブリを出せるように、tiny-c のソースに手を入れていく。足すのは **`.` と `->` の処理だけ** で、入力を読む側から、アセンブリを出す側へ、次の順に進める。

1. **8.2.3 文法** ── まず、`p.y` や `p->y` という書き方を、parser が読めるようにする。
2. **8.2.4 型** ── 次に、`p` がどの構造体かを調べて、`y` のオフセット（8）を引けるようにする。上のアセンブリの `addq $8` の 8 は、ここで手に入る。
3. **8.2.5 codegen** ── 最後に、手に入れたオフセットを使って、上のアセンブリを出す。
4. **8.2.6 確かめる** ── できあがったら、`n[i].val` や `p->next_node->val` のような、ほかの書き方も、足したコードだけで動くことを確かめる。

細かい規則や関数の名前は、それぞれの項で出てくる。今は、この 4 段の順番だけをつかんでおけばよい。

## 8.2.3 文法: `[]`、`.`、`->` を `primary` の後ろに付ける

### `primary` を思い出す

`primary` は、式のいちばん内側にある「ひとかたまりの値」を読む規則だ。第2章で数と `( 式 )` の 2 つから始め、章ごとに 1 行ずつ足してきた。第7章の時点では、次の 7 つになっている。

```yacc
/* tiny-c のソース（parser.y） ── 第7章の primary */
primary
    : INT_LIT                    /* 42        （2.1 節） */
    | CHAR_LIT                   /* 'a'       （6.1 節） */
    | STRING_LIT                 /* "hello"   （6.1 節） */
    | IDENT                      /* x         （3.1 節） */
    | IDENT '(' args ')'         /* f(1, 2)   （5.1 節） */
    | IDENT '[' expr ']'         /* a[i]      （6.1 節） */
    | '(' expr ')'               /* (2 + 3)   （2.1 節） */
    ;
```

たとえば `x + a[i] * f(1)` なら、`x`、`a[i]`、`f(1)` の 3 つが `primary` だ。`+` や `*` は、`primary` どうしをつなぐ外側の規則（`add_expr`、`mul_expr`）が読む。`primary` は、演算子に分解されない、それ自体で 1 つの値になる部品だと言える。

### `.` と `->` を足す

構造体のメンバ `p.y` や `p->y` も、それ自体で 1 つの値になる部品だ。`p.y + 1` なら、`p.y` がひとかたまりになってから `+ 1` される。だから、`primary` に入れる。

ただし、ほかの行と違うところが 1 つある。`.` や `->` の左側には、変数名だけでなく、`n[i]`（`n[i].val`）や `( 式 )`（`(*p).val`）、さらに別のメンバ（`p->rb.y`）も来る。どれも `primary` だ。そこで、**左側を `primary` にした規則** を 2 行足す。添字 `[]` の左側も、同じ理由で変数名（`IDENT`）から `primary` に広げる。

```yacc
/* tiny-c のソース（parser.y） ── 第8章の primary */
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

`.` の規則（`primary '.' IDENT`）のアクションは、`new_member_ref($1, $3)` を呼ぶ。`$1` は左側の `primary` が作ったノード、`$3` はメンバの名前だ。`new_member_ref` は、`kind` が `NODE_MEMBER` のノードを作り、左側のノードを `lhs` に、メンバの名前を `name` に入れて返す。

```c
/* tiny-c のソース（ast.c） */
Node *new_member_ref(Node *lhs, char *name) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_MEMBER;
    n->lhs = lhs;        /* 左側: s.x の s */
    n->name = name;      /* メンバの名前: s.x の x */
    return n;
}
```

`p.y` を読むと、まず `p` を `IDENT` の規則が `IDENT p` のノードにし、続く `.y` で、`.` の規則がそれを `lhs` に抱えた `MEMBER .y` のノードを作る。

![p.y を読むとできるノード: IDENT の規則が new_ident で IDENT p を作り、. の規則が new_member_ref でそれを lhs に持つ MEMBER .y（name = "y"）を作る](images/fig-8-12.svg)

図の `MEMBER .y` は、`kind` が `NODE_MEMBER` で `name` が `"y"` のノードだ（`--dump-ast` と同じ書き方で、`NODE_` を省いている）。

次の例は `(*p).x` だ。`p` が構造体へのポインタなら、`*p` はその指す先の構造体で、`.x` はそのメンバになる。`.` の左側が変数名ではなく `( 式 )` になっているところが、`p.y` と違う。

ここで、`*p` を読む規則を思い出しておく。`*` は `primary` ではなく、その 1 段外側の `unary` の規則にある（第2章で `-` のために作り、第4章で `!`、第6章で `&` と `*` を足した）。

```yacc
/* tiny-c のソース（parser.y） ── 第7章のまま */
unary
    : primary                               { $$ = $1; }                  /* primary は、そのまま unary にもなる */
    | '-' unary                             { $$ = new_unary('-', $2); }
    | '!' unary                             { $$ = new_unary('!', $2); }
    | '&' unary                             { $$ = new_unary('&', $2); }
    | '*' unary                             { $$ = new_unary('*', $2); }  /* *p は unary */
    ;
```

`primary` は `unary` になれるが、逆はできない。だから `*p` は `unary` で、そのままでは `.` の左側（`primary`）に置けない。括弧で囲むと、`primary` の `'(' expr ')'` の規則で、`(*p)` 全体が `primary` になる。括弧が要るのはこのためだ。

今ある規則は、`(*p).x` を次の順に読む。

1. `p` を読むと、`IDENT` の規則が `new_ident("p")` で `IDENT p` のノードを作る。
2. `*p` を読むと、`unary` の `'*' unary` の規則が `new_unary('*', p)` で `UNARY *` のノードを作る。子は `IDENT p` だ。
3. `( )` を読み終えると、`primary` の `'(' expr ')'` の規則が `$$ = $2` で、中身の `UNARY *` をそのまま渡す。括弧のノードは作らないが、ここで `(*p)` 全体が `primary` になる。
4. `.x` を読むと、上で足した `primary '.' IDENT` の規則が `new_member_ref(…, "x")` で `MEMBER .x` のノードを作る。子は `UNARY *` だ。

![(*p).x を読むとできるノード: new_ident で IDENT p、new_unary で UNARY *、new_member_ref でそれを lhs に持つ MEMBER .x ができる。( ) はノードを作らない](images/fig-8-13.svg)

`.` の左側（`lhs`）には、`IDENT p` ではなく `UNARY *` のノードが入る。`.` の規則の左側を `primary` にしたので、このように左側には、`primary` であれば何が来てもよい。

括弧を付けずに `*p.x` と書くと、先に `p` が `primary` になって `.x` が付き、そのあとで `'*' unary` の規則が `*` を付けるので、`*(p.x)` と読まれる（`p` がポインタならエラー）。「`.` は単項の `*` より強い」という C の優先順位は、`primary` と `unary` の段の違いから、こうして自然に出てくる。

### `->` は `(*p).x` と同じ木を作る

C では、`p->x` と `(*p).x` は同じ意味だ。だから、`p->x` を読んだときにも、上と同じ木を作ればよい。上の 2 と 4 で呼ばれた 2 つの関数を、`->` の規則のアクションの中で続けて呼ぶ。

```yacc
/* tiny-c のソース（parser.y） ── 上の primary の規則のうち、-> の行 */
    | primary ARROW IDENT                   { $$ = new_member_ref(new_unary('*', $1), $3); }    /* p->x は (*p).x */
```

`p` から `new_unary('*', p)` で `UNARY *` を作り、それを左側にして `new_member_ref(…, "x")` で `MEMBER .x` を作る。呼ぶ関数が同じで、括弧はもともと木に残らないので、`(*p).x` と `p->x` からは、まったく同じ木ができる。

![(*p).x と p->x は同じ木になる: どちらも MEMBER .x の下に UNARY *、その下に IDENT p](images/fig-8-14.svg)

添字の規則は、第6章では `IDENT '[' expr ']'` で、`[]` は変数名の直後にしか付かなかった。左側を `primary` に広げると、`b.name[1]`（配列のメンバの要素）や `p->s[1]`（ポインタのメンバの指す先）のように、メンバの後ろにも `[]` を付けられる。作るノードは第6章と同じ `NODE_INDEX` だ。第6章の `NODE_INDEX` の codegen は、左側が変数名でなければ `gen_expr` でベースのアドレスを求めるように、もともと書いてある（6.2.4.3）ので、変えなくてよい（要素サイズを `elem_size` で読むようにしたのは 8.1.6）。

こうして、**`[]`、`.`、`->` の 3 つは、どれも `primary` の後ろに付き、結果がまた `primary` になる**。だから、続けていくつでも付けられる（8.2.6）。

## 8.2.4 型: `.` の左側がどの構造体かを知る

8.2.2 の `addq $8` を出すには、`y` のオフセットが要る。オフセットは `Struct` の中の `Member` にあるので（8.1.2）、`.` の左側がどの構造体なのかを、型から知る必要がある。そのために `expr_type` に `NODE_MEMBER` を足す。

```c
/* tiny-c のソース（codegen.c） */
static Type *expr_type(Node *node) {
    switch (node->kind) {
    ...
    case NODE_MEMBER:                                     /* 追加 */
        return member_of(node)->type;                     /* s.x の型は、メンバ x の型 */
    ...
    }
}
```

`s.x` の型は、メンバ `x` の型だ。そのメンバを引くのが、新しく足した `member_of` だ。

```c
/* tiny-c のソース（codegen.c） ── s.x の x を引く。左側は構造体でなければならない（ポインタは不可） */
static Member *member_of(Node *node) {
    Type *t = expr_type(node->lhs);                       /* 左側 s の型 */
    if (!t->st || t->is_pointer || t->is_array) {
        fprintf(stderr, "left of .%s is not a struct\n", node->name);
        exit(1);
    }
    return find_member(t->st, node->name);                /* st の先の Struct から、名前でメンバを引く */
}
```

`member_of` は、左側の型を `expr_type` で求め、その `st` から `Struct` をたどって、名前でメンバを引く。`find_member` は、見つからなければ `no member ... in struct ...` で止まる。

既存のコードで 1 か所だけ直すところがある。`*` と `[]` の型の推論だ。第7章では、`*p` や `a[i]` の型を「サイズだけを持つ新しい `Type`」として作り直していたので、構造体の情報（`st`）が落ちてしまう。これでは、`p->x`（= `(*p).x`）や `n[i].val` で、`.` の左側が構造体だと分からない。そこで、型をそのまま引き継ぐように直す。

```c
/* tiny-c のソース（codegen.c） */
static Type *expr_type(Node *node) {
    switch (node->kind) {
    ...
    /* 第7章までの NODE_UNARY:
     *     if (node->op == '&') {
     *         Type *inner = expr_type(node->operand);
     *         return type_ptr(inner ? inner->base_size : 4);   ← サイズだけ渡して作り直す。st が落ちる
     *     }
     *     if (node->op == '*') {
     *         Type *inner = expr_type(node->operand);
     *         Type *t = calloc(1, sizeof(Type));
     *         t->base_size = inner ? inner->base_size : 4;     ← サイズだけ写す。st が落ちる
     *         return t;
     *     }
     *     return type_int();
     */
    case NODE_UNARY:                                      /* 変更 */
        if (node->op == '&')
            return type_ptr_to(expr_type(node->operand)); /* T → T* */
        if (node->op == '*')
            return type_base(expr_type(node->operand));   /* T* → T */
        return type_int();
    /* 第7章までの NODE_INDEX:
     *     Type *base = expr_type(node->lhs);
     *     Type *t = calloc(1, sizeof(Type));
     *     t->base_size = base ? base->base_size : 4;       ← サイズだけ写す。st が落ちる
     *     return t;
     */
    case NODE_INDEX:                                      /* 変更 */
        return type_base(expr_type(node->lhs));           /* T[N] や T* → T */
    case NODE_MEMBER:                                     /* 追加（上で見たもの） */
        return member_of(node)->type;
    ...
    }
}
```

`type_ptr_to(T)` は「T へのポインタ」の型を作る関数（8.1.4）、`type_base(T)` はその逆で、`T*` や `T[N]` から T を取り出す関数だ。`type_base` は、ここで新しく足した。

```c
/* tiny-c のソース（ast.c） */
Type *type_base(Type *t) {               /* T* や T[n] → T（追加） */
    Type *b = calloc(1, sizeof(Type));   /* is_pointer も is_array も 0 の型を作り */
    b->base_size = t->base_size;         /* 要素のサイズと */
    b->st = t->st;                       /* 構造体の情報を写す */
    return b;
}
```

`is_pointer` と `is_array` を外し、`base_size` と `st` だけを残す。`p` が `struct Node *` なら、`type_base` は `st` が `Struct Node` を指す型を返すので、`*p` が構造体だと分かる。第7章のコード（上のコメント）との違いは、`st` を写す 1 行だけだ。

`struct Node *p;` のとき、`p`、`*p`、`(*p).val` に対して `expr_type` が返す型を並べると、次のようになる。

![expr_type が返す型: p の型と *p の型は、どちらも st で同じ Struct Node を指す。member_of がそこから val を引き、(*p).val の型は int（base_size 4）になる。第7章では *p の型の st が NULL になり、val を引けなかった](images/fig-8-15.svg)

上の段が第8章だ。`type_base` は `is_pointer` を 1 から 0 にするだけで、`st` はそのまま運ぶ。だから `*p` の型も、`p` の型と同じ `Struct Node` を指す。`member_of` はそこから `val` を引き、その型（`int`）を `(*p).val` の型として返す。下の段は第7章で、`*p` の型を作り直すときに `st` が落ちるので、`.val` の左側がどの構造体なのか分からなかった。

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
/* tiny-c のソース（codegen.c） ── lvalue 側。node のアドレスを %rax に置く */
static void gen_addr(Node *node) {
    switch (node->kind) {
    ...
    case NODE_MEMBER: {                                   /* 追加 */
        Member *m = member_of(node);                      /* x のオフセットを引く */
        gen_addr(node->lhs);                              /* %rax = &s */
        if (m->offset != 0)
            fprintf(out, "  addq $%d, %%rax\n", m->offset);   /* %rax = &s + offset */
        return;
    }
    ...
    }
}
```

`gen_addr(node->lhs)` で構造体の先頭アドレスを求め、**オフセットを `addq` で足す**。オフセットが 0 のメンバ（先頭のメンバ）なら、足し算も要らない。これが 8.2.2 の 1、2 行目だ。

`gen_addr` の引数 `node` は、AST のノード 1 つだ。ただし、ノードは子を指しているので、`node` を渡すことは、そのノードを根とする木をまるごと渡すことになる。8.2.3 の `(*p).val` なら、`node` は `MEMBER .val` のノードで、`node->lhs` はその下の `UNARY *` から始まる部分木（`*p`）だ。

![gen_addr(node) に (*p).val を渡したとき: node は MEMBER .val のノード（木の根）、node->lhs は UNARY * から下の部分木（*p）。中で member_of が val（offset 0）を引き、gen_addr(node->lhs) で %rax = p、offset が 0 なので addq は出さない](images/fig-8-16.svg)

`gen_addr(node->lhs)` は、`*p` のアドレスを求める。それは第6章の `NODE_UNARY '*'` の case（6.2.4.2）がそのまま引き受け、「`*p` のアドレスは `p` の値」として `%rax` に `p` を入れる。`gen_addr` は、`node->lhs` が `IDENT` でも `UNARY *` でも `INDEX` でも、そのノードの種類の case に任せるだけで、中身を気にしない。`p.y`、`(*p).val`、`n[i].val` を、同じ `case NODE_MEMBER` で扱えるのはこのためだ。

次は、`p.y` を値として読むほうだ。8.2.2 の `p.y = 4;` は代入なので、`p.y` のアドレスがあれば足りた。`return p.y;` のように値として使うときは、そのアドレスから中身を読まなければならない。ここで、第6章の 6.2 節の結論を振り返っておく。

> **振り返り: rvalue = lvalue + load（6.2 節）**
>
> 式には、それが指す **場所**（lvalue、アドレス）と、そこに入っている **値**（rvalue）の 2 つの顔がある。tiny-c では、アドレスを求めるのが `gen_addr`、値を求めるのが `gen_expr` だ。そして値を求めるコードは、多くの場合、アドレスを求めるコードの後ろに、そこから読む命令（load）を 1 つ足しただけになる。
>
> | 式 | `gen_addr`（アドレス） | `gen_expr`（値） |
> |----|------------------------|------------------|
> | `x` | `leaq -8(%rbp), %rax` | 左の 1 行 ＋ `movl (%rax), %eax` |
> | `a[i]` | `&a[0] + i × 要素サイズ` を計算 | 左の計算 ＋ `movl (%rax), %eax` |
>
> これが「rvalue = lvalue + load」だ。

`p.y` も、この形にそのまま乗る。`gen_expr` は、`gen_addr` で `&p.y` を求め（8.2.2 の 1、2 行目）、そのあとに load を 1 段乗せるだけだ。

```c
/* tiny-c のソース（codegen.c） ── rvalue 側。node の値を %eax/%rax に置く */
static void gen_expr(Node *node) {
    switch (node->kind) {
    ...
    case NODE_MEMBER:                                     /* 追加 */
        gen_addr(node);                                   /* %rax = メンバのアドレス（p.y なら &p.y） */
        if (expr_type(node)->is_array)
            return;                                       /* 配列のメンバは、アドレスのまま（decay） */
        emit_load(value_size(expr_type(node)));           /* メンバの型のサイズで読む */
        return;
    ...
    }
}
```

途中の `if` は、配列のメンバのためにある。

`struct Buf { int len; char name[8]; }` の `name` は、8 個の `char` を並べた配列だ。では、`b.name` を値として読んだら、何が返るべきか。C の約束では、配列は式の中で **先頭要素のアドレス** に変わる。これを **decay** と呼ぶ（6.2.6.1）。`b.name` の値は、「`name` に入っている 8 文字」ではなく、「`b.name[0]` のアドレス」だ。

ここで、配列のアドレスと、その先頭要素のアドレスは同じ値になる。配列は要素を隙間なく並べたものなので、`b.name` の先頭は、そのまま `b.name[0]` の先頭でもある。だから、`gen_addr(node)` で求めた `&b.name` が、そのまま答えの「`b.name[0]` のアドレス」になる。あとは load をせずに返せばよい。これが `if` の中身だ。

これは、第6章の配列の変数とまったく同じ扱いだ。

```c
/* tiny-c のソース（codegen.c） ── 第6章からある gen_expr の NODE_IDENT */
static void gen_expr(Node *node) {
    switch (node->kind) {
    ...
    case NODE_IDENT: {
        LVar *v = find_var(node->name);
        ...
        if (v->type && v->type->is_array) {
            gen_addr(node);               /* 配列の変数は、アドレスのまま（decay） */
            return;
        }
        gen_addr(node);
        emit_load(value_size(v->type));
        return;
    }
    ...
```

`int a[3];` の `a` を値として読むと、第6章から `&a[0]` が返っていた。配列のメンバでも同じことをしているだけだ。

### `b.name[1]` の `[1]` はどう処理されるか

では、`b.name[1]` のように、decay した `b.name` に添字を付けたときは、どう動くのか。ただの変数 `x` なら `gen_expr` に load があるのに、`b.name` では load しない。`[1]` の部分は何か違う処理をするのだろうか。

結論から言うと、違う処理はしていない。`[1]` も「rvalue = lvalue + load」のとおりに処理され、**load は `[1]`（`INDEX`）の段で 1 回だけ** 行われる。`b.name` の段で load しないのは、そこが「値」ではなく、`[1]` の **ベースのアドレス** として使われるからだ。

`return b.name[1];` の `b.name[1]` を AST にすると、`INDEX` が根で、その左側が `MEMBER .name` になる。

![b.name[1] の AST: INDEX が根で、lhs が MEMBER .name（その下に IDENT b）、rhs が INT_LIT 1](images/fig-8-17.svg)

`return` は値が欲しいので、`gen_expr` をこの木の根 `INDEX` に対して呼ぶ。そこから先の呼び出しは、次のように進む。

![b.name[1] の gen_expr の呼び出し木: gen_expr(INDEX) が gen_addr(INDEX) を呼び、その中で gen_expr(MEMBER .name) が gen_addr(MEMBER .name) でアドレスを求め、配列なので load せずに返る。添字を足して &b.name[1] を求め、最後に emit_load で 1 回だけ読む](images/fig-8-18.svg)

1. **`gen_expr(INDEX)`**: 6.2.6.3 の `NODE_INDEX` は、`gen_addr(node)` で `&b.name[1]` を求めてから、`emit_load` で読む。「rvalue = lvalue + load」の形そのものだ。
2. **`gen_addr(INDEX)`**: 6.2.4.3 の `NODE_INDEX` は、「ベースのアドレス + 添字 × 要素サイズ」を計算する。左側が変数名ではないので、ベースは `gen_expr(node->lhs)` で求める。
3. **`gen_expr(MEMBER .name)`**: 8.2.5 の `NODE_MEMBER` の case だ。`gen_addr` で `&b.name` を求め、配列なので `if` で load せずに返る。これで `%rax` に、ベースとして欲しかった `b.name[0]` のアドレスが入る。
4. 戻った `gen_addr(INDEX)` が、添字 1 × 要素サイズ 1 を足して、`%rax` = `&b.name[1]` にする。
5. 戻った `gen_expr(INDEX)` が、最後に `emit_load` で 1 バイト読む。

ただの変数と並べると、違いがはっきりする。

| 式 | 値（`gen_expr`）の作り方 | load の回数と場所 |
|----|--------------------------|-------------------|
| `x` | `gen_addr(x)` ＋ load | 1 回（`x` の段） |
| `b.name[1]` | `gen_addr(b.name[1])` ＋ load | 1 回（`[1]` の段） |
| └ その中の `b.name` | `gen_addr(b.name)` だけ | 0 回（ベースのアドレスとして使う） |

`x` も `b.name[1]` も、外から見れば「アドレスを求めて 1 回読む」という同じ形だ。違うのは、`b.name[1]` では、アドレスを求める途中で `b.name` が出てくることだけだ。そこで欲しいのは「`name` の中身」ではなく「`name` がある場所」なので、読まない。これは第6章の `int a[3];` の `a[1]` と同じ構造で、そこでもベースの `a` はアドレスのまま使い、最後に `[1]` の段で 1 回だけ読んでいた。

出てくるアセンブリと、呼び出しの対応は次のとおりだ（`b` は `-16(%rbp)` から 16 バイト、`name` のオフセットは 8）。

```asm
  leaq -16(%rbp), %rax    # 3. gen_addr(MEMBER .name): %rax = &b
  addq $8, %rax           #    %rax = &b.name（= &b.name[0]）。配列なので load せずに返る
  pushq %rax              # 2. gen_addr(INDEX): ベースを退避
  movl $1, %eax           #    添字 1
  movslq %eax, %rax       #    要素サイズは 1（char）なので、imulq はない
  popq %rcx
  addq %rcx, %rax         # 4. %rax = &b.name[1]
  movsbl (%rax), %eax     # 5. gen_expr(INDEX) の emit_load: b.name[1] を 1 バイト読む
```

load（`movsbl`）は最後の 1 行だけだ。`b.name + 1` や `printf("%s", b.name)` でも同じで、どれも `b.name` の値として先頭要素のアドレスを受け取り、それをアドレスとして使う。「配列の値は、先頭要素のアドレス」という約束の上に、すべてが乗っている。

もし `if` がなくて load してしまうと、`name` の先頭 8 バイト（`'h'`、`'i'`、`0`、… という文字の並び）を 1 つのアドレスとして読み込み、でたらめな場所をベースにしてしまう。そもそも `value_size` は配列を受け付けない（8.2.4）ので、`if` は `emit_load(value_size(…))` の手前で返る必要がある。

逆に、配列のメンバへの代入 `b.name = "hi";` は、`NODE_ASSIGN` が `value_size` に配列の型を渡すので、そこで止まる（8.2.4）。配列は「読むと先頭要素のアドレスになり、丸ごとは書き込めない」。これも C と同じだ。

代入 `p.y = 4;`（8.2.2）のほうは、**新しいコードが 1 行も要らない**。6.2.5 の `NODE_ASSIGN` は左辺を `gen_addr` に任せているので、`gen_addr` に `NODE_MEMBER` を足した時点で、`p.y` は代入の左辺にも書けるようになっている。`&p.y` も同じ理由で動く。

| 書き方 | 経路 | 結果 |
|--------|------|------|
| `p.y = 4;`（lvalue） | `NODE_ASSIGN` → `gen_addr(MEMBER)` | `&p + 8` に store |
| `return p.y;`（rvalue） | `gen_expr(MEMBER)` → `gen_addr(MEMBER)` + load | `&p + 8` から load |
| `&p.y` | `UNARY &` → `gen_addr(MEMBER)` | `&p + 8` そのもの |

足したコードは、これで全部だ。

## 8.2.6 ほかの書き方は、既存の仕組みで動く

8.2.3〜8.2.5 で足したのは `.` と `->` の処理だけだが、それで書けるようになる式は、`s.x` と `p->x` にとどまらない。

### `p->x` ── `*` は第6章のまま

8.2.3 で見たとおり、`p->x` は parser が `(*p).x` と同じ木にする。`p->val` を `gen_addr` に渡すと、次の順に呼ばれる。

![p->val の gen_addr の呼び出し経路: gen_addr(MEMBER .val) が gen_addr(UNARY *) を呼び、それが gen_expr(IDENT p) を呼ぶ。最後にオフセットを足す](images/fig-8-19.svg)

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
| `&p.y` | メンバのアドレス | `&` は `unary` の段、`.` は `primary` の段にあるので、`&(p.y)` と読まれる（8.2.5 の表） |

表紙の `rects.c` の `p->rb.y`（`struct Rect` の `rb` はオフセット 24、`struct Point` の `y` はオフセット 8）は、次のようになる（`p` は `-8(%rbp)`）。

```asm
  leaq -8(%rbp), %rax
  movq (%rax), %rax       # %rax = p（構造体のアドレス）
  addq $24, %rax          # %rax = &p->rb（rb のオフセットは 24）
  addq $8, %rax           # %rax = &p->rb.y（y のオフセットは 8）
  movl (%rax), %eax       # %eax = p->rb.y
```

`.` が 1 つ増えるたびに、`addq` が 1 行増えるだけだ。

### 参考: 入り組んだ式も、同じ形の繰り返し

どこまで入り組ませても、やることは変わらない。わざと込み入らせた例で確かめる。

```c
// 入力プログラム
struct Q { int q; };
struct A { int pad; struct Q *a; };
struct P { int tag; struct A s[4]; };

int get(struct P *p) {
    return p->s[3].a->q;
}
```

`p` が指す `struct P` の、配列のメンバ `s` の 4 番目の要素の、ポインタのメンバ `a` が指す `struct Q` の、メンバ `q` の値だ。parser は `->` を `(*…).` に書き換えるので、AST には `.`（`MEMBER`）、`*`（`UNARY *`）、`[]`（`INDEX`）しか出てこない。

![p->s[3].a->q の AST: MEMBER .q の下に UNARY *、MEMBER .a、INDEX、MEMBER .s、UNARY *、IDENT p と重なる。. と [] はアドレスの足し算、-> から作った UNARY * と最後の値で load](images/fig-8-20.svg)

`gen_expr` は、この木の上から「アドレスを求めて、値が要るなら読む」を繰り返す。使う規則は 2 つだけだ。

1. **rvalue = lvalue + load**（8.2.5 の振り返り）: 値が要るところでは、アドレスを求めてから読む。
2. **`*x` のアドレスは `x` の値**（6.2.4.2）: `gen_addr` は `UNARY *` を見ると、`x` を `gen_expr` で値として求める。

出てくるアセンブリは、次のとおりだ（`p` は `-8(%rbp)`）。

```asm
  leaq -8(%rbp), %rax
  movq (%rax), %rax       # load: p の値（1 つめの -> で、p をアドレスとして使う）
  addq $8, %rax           # &p->s（s のオフセット 8）。配列なので load しない
  pushq %rax
  movl $3, %eax
  movslq %eax, %rax
  imulq $16, %rax         # [3]: × 要素サイズ 16（struct A）
  popq %rcx
  addq %rcx, %rax         # &p->s[3]
  addq $8, %rax           # &p->s[3].a（a のオフセット 8）
  movq (%rax), %rax       # load: a の値（2 つめの -> で、a をアドレスとして使う）
                          # .q はオフセット 0 なので addq なし
  movl (%rax), %eax       # load: 最後に q の値を読む
```

| 書き方 | 出る命令 |
|--------|----------|
| `.` | `addq $オフセット`（足すだけ） |
| `[i]` | 添字の計算（足すだけ） |
| `->` の左側 | 値が要るので load が 1 回（`*x` のアドレスは `x` の値） |
| 式全体の値 | 最後に load が 1 回 |

load（`movq` / `movl (%rax)`）は 3 回で、ちょうど `->` の 2 つぶんと、最後の 1 回だ。例外は配列で、値として読んでもアドレスのまま（decay）なので、`.s` のあとには load が出ない。8.2.5 の `gen_expr` の `if (expr_type(node)->is_array) return;` が、この例外を受け持つ。

## 次へ

次の 8.3 節では、第7章まで止めていたポインタ算術を解禁する。

---

**次へ:** [8.3 ポインタ算術](03_ptr_arith.md)
