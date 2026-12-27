![](../../images/play-appendix-a-node-tree.jpg)

# 付録A — AST のノード `struct Node`

codegen や最適化の関数は、どれも `Node *node` を受け取って木をたどる。`node->lhs` や `node->operand` を読むときに、その `node` がどんな形の木の根なのかが頭に浮かぶと、コードがぐっと読みやすくなる。

この付録では、とても短いコードから順に、パーサが作る木を図で示す。図を順に見ていけば、`Node` の使われ方がおおよそつかめる。扱うのは第6章で出そろった `struct Node` で、第7章と第8章でも変わらない。

## A.1 図の読み方

`struct Node` は、全種類のノードを 1 つの構造体で表す（理由は 1.4.3）。`ast.h` では、その前に `struct NodeList` が定義されている。

```c
struct NodeList {
    Node *node;           /* この要素のノード */
    NodeList *next;       /* 次の要素。最後なら NULL */
};

struct Node {
    NodeKind kind;        /* ノードの種類 */
    int int_val;
    int op;
    Node *lhs, *rhs;
    Node *operand;
    char *name;
    Node *body;
    Node *expr;
    Node *cond;
    Node *then_body;
    Node *else_body;
    NodeList *stmts;
    NodeList *params;
    NodeList *args;
    Type *type;
    char *str_val;
    int str_len;
};
```

フィールドは `kind` を除いて 17 個あるが、1 つのノードが使うのはそのうち 1〜3 個だけだ。どれを使うかは `kind` で決まる。コンストラクタは `calloc` でノードを確保して、使うフィールドにだけ値を入れるので、残りは 0（ポインタなら `NULL`）になる。

`stmts`、`params`、`args` の 3 つだけは、`Node` ではなく `NodeList` を指す。子の数がソースによって変わるので、`NodeList` の単方向リストにノードを並べる（A.2.6）。

図では、ノード 1 個を 1 つの箱で描く。

- 箱の上段が `kind`。その下に、**使っているフィールドだけ** を並べる。書いていないフィールドは 0 か `NULL` だ。
- ポインタのフィールドの ● から出る矢印が、そのフィールドが指す子ノード。
- 橙の文字は値。`type` は本当は `Type` 構造体へのポインタだが、図では型の名前で書く。

箱の色は、ノードの種類で分ける。緑の小さい箱は `Node` ではなく、リストをつなぐための構造体 `NodeList` だ（A.2.6）。

![図の色分け: 青の箱は文と関数（例 NODE_IF）、橙の箱は子を持つ式（例 NODE_BINARY）、灰の箱は子を持たない葉（例 NODE_IDENT）。node と next の 2 欄だけの緑の小さい箱は NodeList で、Node ではない。node からはノードへ、next からは次の NodeList へ矢印が出る。next の斜線は NULL](../../images/diagrams/jp/fig-A-1.svg)

> **Alice**: `Node` って欄が 20 個近くあるのに、どの箱もほとんど空っぽじゃない？
>
> **Bob**: 種類ごとに使う欄が違うんだ。数なら `int_val` だけ、`if` なら `cond` と `then_body` と `else_body`。
>
> **Alice**: 「該当者のみ記入」の申込書みたい。

## A.2 式

### A.2.1 数と変数

![42 は INT_LIT（int_val が 42）、x は IDENT（name が "x"）](../../images/diagrams/jp/fig-A-2.svg)

どちらも子を持たない、木の葉だ。

### A.2.2 文字と文字列

![文字 'a' は CHAR_LIT（int_val が 97）、文字列 "hi" は STRING_LIT（str_val が "hi"、str_len が 3）](../../images/diagrams/jp/fig-A-3.svg)

- 文字 `'a'` は、文字コードの 97 を `int_val` に持つ。`INT_LIT` と同じフィールドだ。
- 文字列は中身を `str_val` に、長さを `str_len` に持つ。長さは末尾の `\0` を含めて 3 になる。

### A.2.3 2 項演算

![1 + 2 は BINARY。op が '+'、lhs が INT_LIT 1、rhs が INT_LIT 2](../../images/diagrams/jp/fig-A-4.svg)

子が 2 つあるので、`lhs`（左）と `rhs`（右）を使う。演算子は `op` に入る。

演算子が増えると、木が深くなる。

![1 + 2 \* 3 は、'+' の rhs に '\*' の BINARY がぶら下がる。(1 + 2) \* 3 は、'\*' の lhs に '+' の BINARY がぶら下がる](../../images/diagrams/jp/fig-A-5.svg)

先に計算するほうが、木の下にある。優先順位は木の形で表されていて、`( )` はノードにならない。

### A.2.4 単項演算

![-x、&x、\*p はどれも UNARY。op がそれぞれ '-'、'&'、'\*' で、operand が IDENT を指す](../../images/diagrams/jp/fig-A-6.svg)

子が 1 つなので、`lhs` ではなく `operand` を使う。3 つは `op` だけが違う。

`*p` の `'*'` は、A.2.3 の掛け算の `'*'` と同じ文字だ。`kind` が `BINARY` なら掛け算、`UNARY` なら間接参照で、`kind` を見て初めて区別できる。

### A.2.5 代入と添字

![x = 1 は ASSIGN（lhs が IDENT x、rhs が INT_LIT 1）、a[i] は INDEX（lhs が IDENT a、rhs が IDENT i）](../../images/diagrams/jp/fig-A-7.svg)

どちらも、`BINARY` と同じ `lhs` と `rhs` を使う。中身の意味は種類で変わる。

- `ASSIGN`：`lhs` が代入先、`rhs` が代入する値。
- `INDEX`：`lhs` がベース、`rhs` が添字。`lhs` はいつも `IDENT` だ。文法が `IDENT '[' expr ']'` の形しか受け付けないため。

### A.2.6 関数呼び出し

![f(1, x) は CALL。name が "f"、args が NodeList の鎖で INT_LIT 1、IDENT x を指す。f() では args が NULL](../../images/diagrams/jp/fig-A-8.svg)

実引数の数は呼び出しごとに違うので、`Node` に直接は持たせず、`NodeList`（A.1）の鎖にする。

図の `[node | next]` 1 個が、`NodeList` 1 個だ。`NodeList` は `kind` を持たず、リストをつなぐためだけにある。`f(1, x)` では、`Node` が 3 個（`CALL`、`INT_LIT`、`IDENT`）と、`NodeList` が 2 個できる。

鎖はソースに書いた順に並ぶ。実引数がない `f()` では、`args` そのものが `NULL` になる。

## A.3 文

### A.3.1 式文と return

![x = 1; は EXPR_STMT の expr が ASSIGN を指す。return 42; は RETURN の expr が INT_LIT 42 を指す。return; の expr は NULL](../../images/diagrams/jp/fig-A-9.svg)

- 式に `;` を付けた文は、`EXPR_STMT` が式を `expr` で包む。
- `RETURN` も、返す値を `expr` に持つ。`return;` なら `NULL` だ。

### A.3.2 変数宣言

![int x = 1; は VAR_DECL（name "x"、type int、expr は INT_LIT 1）。int a[5]; は VAR_DECL（name "a"、type int[5]、expr は NULL）](../../images/diagrams/jp/fig-A-10.svg)

初期化子は `expr` に入る。配列の宣言は初期化子を書けないので、`expr` が `NULL` になる。

### A.3.3 ブロック

![{ x = 1; return x; } は BLOCK。stmts が NodeList の鎖を指し、EXPR_STMT と RETURN が順に並ぶ。{ } の stmts は NULL](../../images/diagrams/jp/fig-A-11.svg)

文の並びも、`stmts` から `NodeList` の鎖でたどる。鎖をたどるコードは、どこでも同じ形だ（`gen_stmt` の `NODE_BLOCK`）。

```c
for (NodeList *l = node->stmts; l; l = l->next)
    gen_stmt(l->node);       /* l->node が 1 つの文 */
```

### A.3.4 if

![if (x) return 1; は IF。cond が IDENT x、then_body が RETURN、else_body は NULL。else があると else_body が 2 つ目の RETURN を指す](../../images/diagrams/jp/fig-A-12.svg)

`cond` が条件、`then_body` と `else_body` が分かれた先の文だ。`else` がなければ `else_body` が `NULL` になる。

### A.3.5 while

![while (n) n = n - 1; は WHILE。cond が IDENT n、body が EXPR_STMT（その下に ASSIGN と BINARY '-'）](../../images/diagrams/jp/fig-A-13.svg)

`cond` は `IF` と同じ。繰り返す文は `body` に入る。本体を `{ }` で囲めば、`body` が `BLOCK` を指す。

## A.4 関数とプログラム

### A.4.1 関数定義

![int f(int a, char \*s) { return a; } は FUNC_DEF。name が "f"、params が NodeList の鎖で IDENT a（type int）と IDENT s（type char \*）、body が BLOCK で、その stmts に RETURN（expr が IDENT a）](../../images/diagrams/jp/fig-A-14.svg)

- 仮引数は、`type` を持つ `IDENT` の鎖になる。`IDENT` が `type` を持つのは、仮引数のときだけだ。
- `body` は、いつも `BLOCK` を指す。パーサが `{ ... }` の中身を `new_block` で包んでから渡すため。
- 戻り値の型（ここでは `int`）は、パーサが読み捨てるので、どこにも残らない。

### A.4.2 プログラム全体

![int g; int main() { return g; } は PROGRAM。stmts が NodeList を経て GLOBAL_VAR_DECL g と FUNC_DEF main を指す。main の params は NULL](../../images/diagrams/jp/fig-A-15.svg)

木の根は、いつも `PROGRAM` だ。

- `stmts` には、文ではなく、グローバル変数と関数が並ぶ。リストを入れるフィールドとして `stmts` を使い回している。
- グローバル変数は `GLOBAL_VAR_DECL` で、初期化子がないので `name` と `type` だけを持つ。
- 仮引数のない `main()` では、`params` が `NULL` になる。

## A.5 組み合わせる

ここまでの部品を組み合わせると、どんなソースの木も描ける。

![x = a[i] + \*p; の木: EXPR_STMT の expr が ASSIGN。ASSIGN の lhs は IDENT x、rhs は BINARY '+'。BINARY の lhs は INDEX（lhs が IDENT a、rhs が IDENT i）、rhs は UNARY '\*'（operand が IDENT p）](../../images/diagrams/jp/fig-A-16.svg)

![int fact(int n) { if (n < 2) return 1; return n * fact(n - 1); } の木: FUNC_DEF の params が IDENT n、body が BLOCK。BLOCK の stmts に IF と RETURN が並ぶ。IF の cond は BINARY '<'、then_body は RETURN 1。2 つ目の RETURN の expr は BINARY '*' で、その rhs が CALL fact、args に BINARY '-' が 1 つ](../../images/diagrams/jp/fig-A-17.svg)

## A.6 一覧

ノード 18 種類と、それぞれが使うフィールド。「章」は、その種類が初めて出てくる章。

| 分類     | `node->kind`           | 使うフィールド                         | 図    | 章 |
| -------- | ------------------------ | -------------------------------------- | ----- | -- |
| 式       | `NODE_INT_LIT`         | `int_val`                            | A.2.1 | 1  |
|          | `NODE_IDENT`           | `name`（仮引数なら `type` も）     | A.2.1 | 3  |
|          | `NODE_CHAR_LIT`        | `int_val`                            | A.2.2 | 6  |
|          | `NODE_STRING_LIT`      | `str_val`, `str_len`               | A.2.2 | 6  |
|          | `NODE_BINARY`          | `op`, `lhs`, `rhs`               | A.2.3 | 2  |
|          | `NODE_UNARY`           | `op`, `operand`                    | A.2.4 | 2  |
|          | `NODE_ASSIGN`          | `lhs`, `rhs`                       | A.2.5 | 3  |
|          | `NODE_INDEX`           | `lhs`, `rhs`                       | A.2.5 | 6  |
|          | `NODE_CALL`            | `name`, `args`                     | A.2.6 | 5  |
| 文       | `NODE_EXPR_STMT`       | `expr`                               | A.3.1 | 3  |
|          | `NODE_RETURN`          | `expr`                               | A.3.1 | 1  |
|          | `NODE_VAR_DECL`        | `name`, `type`, `expr`           | A.3.2 | 3  |
|          | `NODE_BLOCK`           | `stmts`                              | A.3.3 | 1  |
|          | `NODE_IF`              | `cond`, `then_body`, `else_body` | A.3.4 | 4  |
|          | `NODE_WHILE`           | `cond`, `body`                     | A.3.5 | 4  |
| 関数など | `NODE_FUNC_DEF`        | `name`, `params`, `body`         | A.4.1 | 1  |
|          | `NODE_GLOBAL_VAR_DECL` | `name`, `type`                     | A.4.2 | 6  |
|          | `NODE_PROGRAM`         | `stmts`                              | A.4.2 | 5  |

途中の章で加わったフィールドもある。`VAR_DECL` の `type` は第6章から（それまでの変数は `int` だけ）、`FUNC_DEF` の `params` は第5章から。

同じフィールドを、いくつもの種類が別の意味で使っている。`lhs` は、`BINARY` なら左オペランド、`ASSIGN` なら代入先、`INDEX` ならベースだ。フィールド名だけでは中身が決まらないので、codegen はまず `switch (node->kind)` で種類を決めてから、フィールドを読む。

式のノードは `type` を持たない。式の型が要るときは、codegen の `expr_type` が、変数名からシンボルテーブルを引くか、式の形から求める（6.1.10）。

## A.7 codegen の関数が受け取るノードの種類（`kind`）

codegen の関数は、それぞれ受け取るノードの種類、つまり `struct Node` の `kind` の値が決まっている。どの関数の中にいるかで、`node` がどの種類か見当がつく。

| 関数       | 受け取る `node->kind`                                                                                                                                 | それ以外が来たら           |
| ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------- |
| `codegen`  | `NODE_PROGRAM`（`stmts` を回して `NODE_GLOBAL_VAR_DECL` と `NODE_FUNC_DEF` を処理）                                                                 | ─                          |
| `gen_func` | `NODE_FUNC_DEF`                                                                                                                                       | ─                          |
| `gen_stmt` | `NODE_RETURN`, `NODE_VAR_DECL`, `NODE_EXPR_STMT`, `NODE_BLOCK`, `NODE_IF`, `NODE_WHILE`                                                               | `unknown stmt` で止まる    |
| `gen_expr` | `NODE_INT_LIT`, `NODE_CHAR_LIT`, `NODE_STRING_LIT`, `NODE_IDENT`, `NODE_ASSIGN`, `NODE_UNARY`, `NODE_INDEX`, `NODE_BINARY`, `NODE_CALL`              | `unknown expr` で止まる    |
| `gen_addr` | `NODE_IDENT`, `NODE_UNARY`（`op` が `'*'` のときだけ）, `NODE_INDEX`                                                                                  | `not an lvalue` で止まる   |

`gen_stmt` に来るのは A.3 の文、`gen_expr` に来るのは A.2 の式だ。`gen_addr` に来るのは、式のうちでも場所（lvalue）を持つ 3 種類だけだ（6.2.4）。たとえば `gen_addr` の中で `node->operand` を読んでいたら、`node` は A.2.4 の `*p` の形で、`operand` が `p` の部分木だ。

最適化の `optimize.c` も、同じように `switch (node->kind)` で種類ごとに子をたどる（7.1 節）。

---

**次へ:** [付録B — シンボルテーブル `LVar` と型 `Type`](b_symtab.md)
