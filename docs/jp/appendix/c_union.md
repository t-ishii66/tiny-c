# 付録C — `%union` と値スタック

`parser.y` のアクションには `$$ = new_var_decl($2, $1, $4);` のような行が並ぶ。`$1` や `$2` には、あるときは `Type *`、あるときは `char *`、あるときは `Node *` が入っている。それを決めているのが `%union` だ。

この付録では、とても短いコードごとに、レキサが渡す値と、パーサがアクションを実行する瞬間の `$1`、`$2`、…、`$$` を図で示す。扱うのは第7章の最終形（`steps/ch07/src/`）だ。基本の説明は 1.2.4（`yylval`）と 1.3.3〜1.3.4（`$1`、`%union`）にある。

## C.1 `%union` は共用体

```c
%union {
    int int_val;
    char *name;
    struct { char *s; int n; } str;
    Node *node;
    NodeList *list;
    Type *type;
}
```

bison は、これを C の共用体 `YYSTYPE` にして `parser.tab.h` に書き出す。レキサとパーサが値を受け渡す変数 `yylval` も、この型だ。

![YYSTYPE のメモリ配置。int_val（4 バイト）、name・node・list・type（各 8 バイト）、str（s 8 バイト + n 4 バイト + 詰め物 4 バイト）が、どれも 0 バイト目から重なる。大きさは一番大きい str に合わせて 16 バイト](../../images/diagrams/jp/fig-C-1.svg)

- 構造体と違い、メンバーは全部 **同じ場所** に重なる。入れられる値は 1 度に 1 つだ。
- どのメンバーで読むかは、`%token` と `%type` の `<…>` で決まる。`%token <name> IDENT` と書けば、`IDENT` の値は `name` で読む。
- `<…>` のないトークン（`INT`、`'='`、`';'` など）は、値を持たない。

## C.2 レキサが値を渡す

![int x = 42; をレキサが読むと、トークン INT、IDENT、'='、INT_LIT、';' が出る。IDENT は yylval.name が strdup した "x" を指し、INT_LIT は yylval.int_val が 42。ほかの 3 つは値なし](../../images/diagrams/jp/fig-C-2.svg)

レキサは、トークンの種類を `return` する前に、値を `yylval` に入れておく。

```c
[0-9]+                  { yylval.int_val = atoi(yytext); return INT_LIT; }
[a-zA-Z_][a-zA-Z0-9_]*  { yylval.name = strdup(yytext); return IDENT; }
```

`IDENT` で `strdup` するのは、`yytext` が次のトークンを読むと上書きされるからだ。コピーした文字列は、このあと `Node` の `name` にそのまま入る。

## C.3 値スタックと `$1`〜`$$`

パーサは、読んだ記号を 1 つずつスタックに積み、それと並べて記号の値も積んでいく。この値の列が **値スタック** だ。規則の右辺がそろうと、右辺の記号の値が、そのまま `$1`、`$2`、… になる。

![int x = 42; で規則 stmt : type IDENT '=' expr ';' がそろった瞬間。$1（type）は Type を、$2（IDENT）は文字列 "x" を、$4（expr）は NODE_INT_LIT 42 を指す。$3 と $5 は値なし。アクション $$ = new_var_decl($2, $1, $4) が作る NODE_VAR_DECL の name、type、expr は、同じ "x"、Type、NODE_INT_LIT を指す](../../images/diagrams/jp/fig-C-3.svg)

- `$1` の `Type` は、規則 `type : INT` のアクション `$$ = type_int();` が先に作って積んだものだ。
- `$4` の `expr` は、`42` が `primary`（`$$ = new_int_lit($1);`）になり、`unary`、`mul_expr`、…、`expr` と `$$ = $1;` で同じポインタを受け渡してきたものだ。
- `$2` は、bison が生成するコードでは「値スタックの該当する位置の `.name`」に置き換わる。メンバー名を書かなくてよいのは、`%token <name> IDENT` を書いたからだ。
- `$3` や `$5` を使うと、値の型がないので bison がエラーにする。

アクションが終わると、右辺の 5 個の値はスタックから降ろされ、代わりに `$$`（新しい `NODE_VAR_DECL`）が `stmt` の値として 1 個積まれる。図のとおり、`$$` は右辺の値をコピーせず、同じものを指すだけだ。

## C.4 関数定義

![int f(int a) { return a; } で規則 func_def がそろった瞬間。$1 は Type（使わずに捨てる）、$2 は "f"、$4 は NodeList を経て NODE_IDENT a（type int）、$7 は NodeList を経て NODE_RETURN（expr が NODE_IDENT a）。$3、$5、$6、$8 は値なし。アクションは $$ = new_func_def($2, $4, new_block($7))](../../images/diagrams/jp/fig-C-4.svg)

- 右辺は 8 個あるが、値を持つのは `$1`、`$2`、`$4`、`$7` の 4 個だけだ。アクションの番号が飛び飛びなのは、このためだ。
- `$1`（戻り値の型）は、アクションで使わない。tiny-c の `FUNC_DEF` は戻り値の型を持たない（付録A の A.4.1）。
- `$4` と `$7` は `list` メンバー、つまり `NodeList *` だ。`$7` は `new_block` で `NODE_BLOCK` に包んでから渡す。

## C.5 文字列リテラル

![文字列リテラル "hi"。レキサが入れた yylval.str の s と、アクションが作る NODE_STRING_LIT の str_val が、レキサが malloc した同じバッファ h、i、\0 を指す。n と str_len は 3](../../images/diagrams/jp/fig-C-5.svg)

文字列リテラルだけは、値が 2 つ（中身と長さ）ある。そこで `str` メンバーを小さな構造体にして、アクションでは `$1.s`、`$1.n` と中のフィールドまで書く。

- レキサは前後の `"` を外し、`\n` などのエスケープを 1 文字に直して、`malloc` したバッファに書く（6.1.2）。
- `n` は最後の `\0` を含めた長さだ。`"hi"` なら 3 になる。
- アクションはバッファをコピーせず、ポインタを `str_val` に入れる。codegen の文字列リテラルの表 `StrLit` の `str` も、同じバッファを指す（付録B の B.6）。

## C.6 一覧

| メンバー | C の型 | 使う記号 | 値を入れる場所 | 章 |
| --- | --- | --- | --- | --- |
| `int_val` | `int` | `INT_LIT`、`CHAR_LIT` | レキサ | 1（`CHAR_LIT` は 6） |
| `name` | `char *` | `IDENT` | レキサ（`strdup`） | 1 |
| `str` | `struct { char *s; int n; }` | `STRING_LIT` | レキサ | 6 |
| `node` | `Node *` | `top_level`、`func_def`、`stmt`、`expr`、`assign`、`equality`、`relational`、`add_expr`、`mul_expr`、`unary`、`primary`、`param` | パーサのアクション | 1 |
| `list` | `NodeList *` | `top_levels`、`stmts`、`params`、`param_list`、`args`、`arg_list` | パーサのアクション | 1 |
| `type` | `Type *` | `type` | パーサのアクション | 6 |

値を持たない記号は、キーワード（`INT`、`CHAR`、`VOID`、`RETURN`、`IF`、`ELSE`、`WHILE`）、2 文字の演算子（`EQ_OP`、`NE_OP`、`LE_OP`、`GE_OP`）、1 文字のトークン（`'+'`、`'('`、`';'` など）だ。

---

**次へ:** [トップページに戻る](../../../README-jp.md)
