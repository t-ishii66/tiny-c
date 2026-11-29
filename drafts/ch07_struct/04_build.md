# 7.4 完全形とビルド

ch07 の差分を ch06 との対比で並べる。最後に、構造体のプログラムを動かして、生成されたアセンブリを読む。

| ファイル | 追加 | 削除 |
|----------|------|------|
| `lexer.l` | 3 | 0 |
| `parser.y` | 31 | 10 |
| `ast.h` | 32 | 3 |
| `ast.c` | 105 | 5 |
| `codegen.c` | 152 | 43 |
| `main.c` / `Makefile` | 0 | 0 |

## 7.4.1 lexer.l — 1 キーワードと 2 記号

```flex
"struct"    { return STRUCT; }                                /* 追加 */
"->"        { return ARROW; }                                 /* 追加 */
"."         { return '.'; }                                   /* 追加 */
```

`->` は `-` と `>` の 2 文字だが、flex は一番長く一致する規則を選ぶので、`"-"` の規則より `"->"` が勝つ。`p - >` のように間に空白があれば、`-` と `>` に分かれる。

## 7.4.2 parser.y — 構造体の定義、型、後置演算子

```yacc
%union {
    ...
    Type *type;
    Member *member;                                           /* 追加 */
}

%token INT CHAR VOID RETURN IF ELSE WHILE STRUCT              /* STRUCT を追加 */
%token EQ_OP NE_OP LE_OP GE_OP ARROW                          /* ARROW を追加 */

%type <node> ... unary postfix primary param                  /* postfix を追加 */
%type <member> members                                        /* 追加 */
```

```yacc
top_levels
    : /* empty */                           { $$ = NULL; }
    | top_level top_levels                  { $$ = $1 ? new_node_list($1, $2) : $2; }   /* 変更: 構造体の定義は AST に残さない */
    ;

top_level
    : ...
    | type IDENT ';'                        { require_defined($1); $$ = new_global_var_decl($2, $1); }                  /* 変更 */
    | type IDENT '[' INT_LIT ']' ';'        { require_defined($1); $$ = new_global_var_decl($2, type_array($1, $4)); }  /* 変更 */
    | STRUCT IDENT '{' members '}' ';'      { define_struct($2, $4); $$ = NULL; }                  /* 追加 */
    ;

members                                                                                            /* 追加 */
    : /* empty */                           { $$ = NULL; }
    | type IDENT ';' members                { $$ = new_member($2, $1, $4); }
    | type IDENT '[' INT_LIT ']' ';' members { $$ = new_member($2, type_array($1, $4), $7); }
    ;

type
    : ...
    | STRUCT IDENT                          { $$ = type_struct(get_struct($2)); }                  /* 追加 */
    | STRUCT IDENT '*'                      { $$ = type_ptr_to(type_struct(get_struct($2))); }     /* 追加 */
    ;

stmt
    : ...
    | type IDENT '=' expr ';'               { require_defined($1); $$ = new_var_decl($2, $1, $4); }                     /* 変更 */
    | type IDENT '[' INT_LIT ']' ';'        { require_defined($1); $$ = new_var_decl($2, type_array($1, $4), NULL); }   /* 変更 */
    | type IDENT ';'                        {                                                                           /* 追加 */
        if (!$1->st || $1->is_pointer) yyerror("local variable needs an initializer");
        require_defined($1);
        $$ = new_var_decl($2, $1, NULL);
    }
    ...
    ;

unary
    : postfix                               { $$ = $1; }                                           /* 変更: primary → postfix */
    ...
    ;

postfix                                                                                            /* 追加 */
    : primary                               { $$ = $1; }
    | postfix '[' expr ']'                  { $$ = new_index($1, $3); }
    | postfix '.' IDENT                     { $$ = new_member_ref($1, $3); }
    | postfix ARROW IDENT                   { $$ = new_member_ref(new_unary('*', $1), $3); }
    ;

primary
    : ...
    /* IDENT '[' expr ']' は postfix に移したので削除 */
    ;
```

bison の衝突（conflict）は増えない。`%expect 1`（dangling-else）のままでよい。

## 7.4.3 ast.h / ast.c — 構造体の表と型の関数

`ast.h` には、7.1.3 の `Type.st`、`Struct`、`Member` と、`NODE_MEMBER` を足す。関数の宣言は次のとおり。

```c
/* 型を作る関数 */
Type *type_array(Type *base, int n);    /* T[n]（変更: 要素の型を受け取る） */
Type *type_struct(Struct *st);          /* struct S（追加） */
Type *type_ptr_to(Type *base);          /* T*（追加: 構造体の情報も引き継ぐ） */
Type *type_base(Type *t);               /* T* や T[n] から T を取り出す（追加） */

/* 構造体の表（parser が埋める）── すべて追加 */
Struct *get_struct(char *name);               /* 引く。なければ空の構造体を作る */
void define_struct(char *name, Member *members);
void require_defined(Type *t);                /* 値として置く構造体が未定義ならエラー（追加） */
int elem_size(Type *t);                       /* T のサイズ。構造体なら st->size（変更） */
Member *find_member(Struct *st, char *name);
Member *new_member(char *name, Type *type, Member *next);

Node *new_member_ref(Node *lhs, char *name);  /* NODE_MEMBER（追加） */
```

`ast.c` の追加の大半は、7.1.4 の `define_struct` と、7.1.5 の `get_struct`、`elem_size`、`require_defined` である。`type_struct` は `base_size` を設定しない（構造体のサイズは `st->size` だけにある）。`type_size` も `elem_size` を通すので、構造体の変数や配列の大きさは `st->size` から決まる。`--dump-ast` も `MEMBER .x` と `struct S*` を表示するようにした。

## 7.4.4 codegen.c — 3 つの変更

`codegen.c` の変更は、目的で 3 つに分かれる。

| 目的 | 中身 | 説明 |
|------|------|------|
| 構造体 | `NODE_MEMBER` の `gen_addr` / `gen_expr` / `expr_type`、`member_of`、`value_size`（構造体と配列の代入を止める）、配列のメンバの decay、値渡しの引数のエラー | 7.2 |
| ポインタ算術 | `gen_ptr_arith`、`gen_ptr_diff`、`expr_type` の `NODE_BINARY` | 7.3.3、7.3.4 |
| 64 ビットの比較 | `emit_compare` に `cmpq`、`emit_cmp_zero`（`if` / `while` / `!`） | 7.3.5 |

削除の 39 行は、`expr_type` の `&` / `*` / `[]`（`type_ptr_to` と `type_base` を使う形に書き直した）、load / store のサイズを `value_size` にまとめた箇所、比較の `cmpl` を `emit_compare` / `emit_cmp_zero` に置き換えた箇所である。

完全版は `steps/ch07/src/codegen.c`。

## 7.4.5 main.c / Makefile — 変更なし

## 7.4.6 ビルドして動かす

```bash
$ make
$ ./tinyc point.c > point.s && gcc -o point point.s && ./point; echo $?
25
$ ./tinyc list.c > list.s && gcc -o list list.s && ./list; echo $?
6
$ ./tinyc rect.c > rect.s && gcc -o rect rect.s && ./rect
box 12
$ ./tinyc buf.c > buf.s && gcc -o buf buf.s && ./buf
hi 60 16 24
```

（`point.c`、`list.c`、`rect.c`、`buf.c` は第7章の表紙のコード）

### 構造体の配列とポインタ算術

```c
struct S { char c; int n; char *s; };

int main() {
    struct S a[2];
    a[1].c = 'A';
    a[1].n = 7;
    a[1].s = "hi";
    struct S *p = &a[1];
    return (p - a) * 100 + p->n + p->s[1] - 'i' + (a + 1)->c - 'A';
}
```

```bash
$ ./tinyc layout.c > layout.s && gcc -o layout layout.s && ./layout; echo $?
107
```

`p - a` が 1（要素）、`p->n` が 7、`p->s[1]` が `'i'`、`(a + 1)->c` が `'A'` なので、1 × 100 + 7 + 0 + 0 = 107。`p->s[1]` は、7.2.4 の `postfix` 規則がなければ書けない。

### エラーになる例

```bash
$ ./tinyc assign.c
struct value is not supported (use s.x or &s)
```

（`assign.c` は `struct P a; struct P b; a = b;` を含むプログラム。ほかの例は 7.2.6 の表のとおり）

## 7.4.7 生成されたアセンブリを読む

`point.c` の `main`（先頭の `.text` / `.globl` の行と、最後の暗黙の `return 0` は省いた）。`p` はスタックの `-8(%rbp)` から 8 バイトで、`p.x` が `-8(%rbp)`、`p.y` が `-4(%rbp)` にある。

```asm
main:
  pushq %rbp
  movq %rsp, %rbp
  subq $16, %rsp          # p の 8 バイト → 16 にそろえる

  leaq -8(%rbp), %rax     # p.x = 3
  pushq %rax              #   &p.x = &p（オフセット 0 なので addq なし）
  movl $3, %eax
  popq %rcx
  movl %eax, (%rcx)

  leaq -8(%rbp), %rax     # p.y = 4
  addq $4, %rax           #   &p.y = &p + 4
  pushq %rax
  movl $4, %eax
  popq %rcx
  movl %eax, (%rcx)

  leaq -8(%rbp), %rax     # p.y * p.y（右辺から）
  addq $4, %rax
  movl (%rax), %eax
  pushq %rax
  leaq -8(%rbp), %rax
  addq $4, %rax
  movl (%rax), %eax
  popq %rcx
  imull %ecx, %eax
  pushq %rax

  leaq -8(%rbp), %rax     # p.x * p.x
  movl (%rax), %eax
  pushq %rax
  leaq -8(%rbp), %rax
  movl (%rax), %eax
  popq %rcx
  imull %ecx, %eax

  popq %rcx               # p.x*p.x + p.y*p.y
  addl %ecx, %eax
  leave
  ret
```

（実際の出力には、空行と `#` のコメントはない。読みやすさのために足した）

構造体だからといって、特別な命令は出てこない。メンバのアクセスは `leaq`（構造体の先頭）と `addq $オフセット` だけで、読み書きは第6章と同じ `movl` である。

ただし、無駄も目立つ。`p.y` のアドレスは `-4(%rbp)` と決まっているのに、毎回 `leaq -8(%rbp), %rax` と `addq $4, %rax` の 2 命令で求めている。`pushq` / `popq` の組も多い。これを減らすのが次の章の話になる。

## 7.4.8 ここまでで作ったもの

- **構造体**: 定義、ローカル変数・グローバル変数、構造体へのポインタ、構造体の配列、構造体の中の構造体、配列のメンバ、自分を指すポインタ（連結リスト）
- **メンバへのアクセス**: `s.x`、`p->x`、`a[i].x`、`p->s[1]`、`p->vals[i]`
- **ポインタ算術**: `p + i`、`i + p`、`p - i`、`p - q`。要素サイズでスケーリングし、64 ビットで計算する
- **ポインタの比較**: `p == q`、`p != 0`、`if (p)` を 64 ビットで比べる

言語の機能は、ここで一区切りになる。

## まとめ

- 構造体のメンバは宣言の順に並び、各メンバは自分のアラインメントの倍数に置かれる。構造体のサイズはアラインメントの倍数に切り上げる。
- `Type` に、構造体を指す `st` を足した。構造体の型はサイズを持たず、サイズは `st->size` の 1 か所にだけある。要素サイズは `elem_size` で読むので、`a[i]` のスケーリングも構造体の配列でそのまま動く。定義の途中の構造体を指すポインタ（連結リストの `next`）も、特別扱いなしに書ける。
- `s.x` のアドレスは `&s + オフセット`。`p->x` は parser で `(*p).x` に書き換えるので、専用のコードは要らない。
- 構造体を丸ごと 1 つの値として読み書きする式は、`value_size` でエラーにする。
- ポインタ算術は `NODE_INDEX` の写しで、`movslq` → `imulq $要素サイズ` → `addq`。`p - q` は `subq` → `cqto` → `idivq`。
- アドレスは 64 ビット。`addl` / `cmpl` ではなく、`addq` / `cmpq` を使う。5.4.6 のゼロ拡張の規則は、`int` には便利だが、アドレスでは上位 32 ビットを消してしまう。

## 次へ

第8章では、ここまでで作ったコンパイラの出力を良くする。7.4.7 で見た無駄な命令の一部を、コンパイラ自身に減らさせる。

---

**次へ:** [第8章 — 最適化とバックパッチ](../ch08/00_overview.md)
