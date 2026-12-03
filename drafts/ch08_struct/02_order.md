# 8.2 定義の順序と文法

8.1 節で、構造体の定義を読み終えたときにメンバのオフセットとサイズを決める `define_struct` ができた。ところが、構造体の名前は、定義が終わる前に出てくることがある。連結リストの `struct Node *next` のように自分の定義の中で使う場合や、後ろで定義される構造体を先に使う場合だ。この節では、そうした場合をどう扱うかを決める。結論から言うと、**ポインタなら定義の前でも使ってよく、値として置くなら定義済みでなければならない**。最後に、構造体を読むための文法を足す。

## 8.2.1 定義より前の構造体を指すポインタ ── `struct Node *next`

```c
struct Node { int val; struct Node *next; };
```

`next` の型 `struct Node *` を読んでいる時点では、`struct Node` の定義はまだ終わっていない。サイズも分からない。

そこで `get_struct` は、名前で構造体の表を引き、**見つかればそれを返し、見つからなければ中身が空の構造体を作って表に登録してから返す**。

```c
/* ast.c */
Struct *get_struct(char *name) {
    for (Struct *s = structs; s; s = s->next)
        if (strcmp(s->name, name) == 0) return s;
    Struct *s = calloc(1, sizeof(Struct));   /* まだ定義されていない（サイズ 0） */
    s->name = name;
    s->next = structs;
    structs = s;
    return s;
}
```

`get_struct` は、`struct Node` の定義を読むあいだに 2 回呼ばれる。1 回目は `next` の型を作るとき、2 回目は `define_struct` の最初だ。2 回とも同じ名前 `"Node"` で引くので、**2 回目は 1 回目に作った構造体がそのまま返ってくる**。

**① `struct Node *next;` まで読んだとき**: 型 `struct Node *` を読んだところで、parser が `get_struct("Node")` を呼ぶ（型の文法は 8.2.3）。表に `Node` はまだないので、中身が空の `Struct Node`（メンバなし、サイズ 0）を作って表に登録する。`next` の型の `st` は、いま作った空の `Struct Node` を指す。続けて `next;` まで読むと、メンバ `next` の `Member` ができる。この時点で、メンバ `val` と `next` は `Member` としてできているが、まだどの `Struct` にも属しておらず、オフセットも決まっていない。

**② `};` まで読んだとき**: parser が `define_struct("Node", メンバの並び)` を呼ぶ。`define_struct` の最初の `get_struct("Node")` は、① で作った空の `Struct Node` を見つけて返す。新しくは作らない。`define_struct` はメンバのオフセットを決め、その同じ `Struct Node` に、メンバ・アラインメント（8）・サイズ（16）を書き込む。

![struct Node の定義を読むあいだに、Struct Node がどう作られ、埋まるか](images/fig-8-6.svg)

| 時点 | `Struct Node` | `next` の型の `st` |
|------|---------------|--------------------|
| ① `struct Node *next;` まで読む | 作る（メンバなし、サイズ 0） | いま作った `Struct Node` を指す |
| ② `};` まで読む | 同じオブジェクトに、メンバとサイズ 16 を書き込む | 同じオブジェクトを指したまま |

`next` の型の `st` は、① からずっと同じオブジェクトを指している。だから ② のあとは、`next` の型から見ても、`Struct Node` は「メンバあり、サイズ 16」だ。

自分の名前が定義の中に出てこない構造体（`struct Point { int x; int y; };` など）では、① は起きない。② の `get_struct("Point")` が表に何も見つけず、その場で作って返す。どちらの場合も `get_struct` が「あれば返し、なければ作る」ので、`define_struct` は同じコードで済む。

### サイズは、使うときに `Struct` から読む

構造体へのポインタを使うコードでは、構造体のサイズが必要になることがある。たとえば `struct Node *` 型のポインタ `p` に対して `p + 1` と書くと、`p` は 1 バイトではなく構造体 1 個分、つまり 16 バイト進まなければならない。

このサイズをどこから取るかは、型によって分かれる。

- **構造体以外の型**（`int *`、`char *` など）: `Type` の `base_size` から取る
- **構造体の型**（`struct Node *` など）: `st` が指す `Struct` 自身の `size` から取る

![T のサイズをどこから取るか: 構造体以外は Type の base_size、構造体は st が指す Struct の size](images/fig-8-7.svg)

構造体だけ別にしているのは、① で見たとおり、`struct Node *` 型は `struct Node` の定義が終わる前にも作られるからだ。その時点の `Struct Node` はサイズ 0 なので、型を作るときにサイズを `Type` に写してしまうと、0 のまま残る。サイズを `Struct` から読むのはそれを使う式をコンパイルするとき（codegen）で、その時点ではファイル全体を読み終えているから、`struct Node` の定義も終わっている。`elem_size` が `st->size` を読めば、16 が得られる。

```c
/* ast.c ── T、T*、T[n] の T のサイズ */
int elem_size(Type *t) {
    if (t->st) {
        if (!t->st->members) {             /* 最後まで定義されなかった */
            fprintf(stderr, "struct %s is not defined yet\n", t->st->name);
            exit(1);
        }
        return t->st->size;                /* 構造体のサイズは、ここだけにある */
    }
    return t->base_size;                   /* char 1、int 4 */
}
```

最後まで定義されない構造体へのポインタで `p + 1` を書いたときだけ、エラーになる。

定義の途中の構造体を指すポインタを、特別扱いする必要はない。後で定義される別の構造体へのポインタ（2 つの構造体が互いを指す場合も含む）も、同じ理由で書ける。

## 8.2.2 値として置く構造体は、定義済みでなければならない

ポインタなら、指す先の構造体がまだ定義されていなくてもよい。ポインタそのもののサイズは中身によらず 8 バイトなので、配置を決めるときには困らないし、指す先のサイズは使うときに読めばよいからだ。

構造体そのもの（値）を置く場合は、そうはいかない。「値として置く」とは、ポインタを介さずに、構造体の中身がまるごとその場所を占める置き方のことだ。

```c
struct Point { int x; int y; };                 /* 8 バイト */

struct Rect { struct Point lt; struct Point rb; };   /* メンバ: Rect の中に Point が 2 つ並ぶ */
struct Point origin;                            /* グローバル変数: .bss に 8 バイト */

int main() {
    struct Point p;                             /* ローカル変数: スタックに 8 バイト */
    struct Point a[3];                          /* 配列の要素: スタックに 8 × 3 = 24 バイト */
    struct Point *q = &p;                       /* これはポインタ。値として置くのではない */
    ...
}
```

`lt`、`origin`、`p`、`a` は、どれも `struct Point` の 8 バイトをその場所に持つ。`q` だけはポインタなので、持っているのは 8 バイトのアドレスで、`struct Point` の中身ではない。

値として置くときは、メンバならオフセットを決めるとき、ローカル変数ならスタックの場所を確保するとき、グローバル変数なら `.zero N` を出すときに、**その場で** サイズが要る。上の例なら、`Rect` の `rb` のオフセット（8）も、`a` が確保するスタックの大きさ（24）も、`struct Point` のサイズ 8 が分からないと決まらない。そこで、値として置く構造体は、定義済みでなければならない、という規則を設ける。

```c
/* ast.c ── 値として置く構造体（メンバ、変数、配列の要素）は定義済みであること */
void require_defined(Type *t) {
    if (t->st && !t->is_pointer && !t->st->members) {
        fprintf(stderr, "struct %s is not defined yet (use a pointer)\n", t->st->name);
        exit(1);
    }
}
```

`!t->st->members`（メンバがまだない）が「まだ定義されていない」の印だ。`define_struct` はメンバを並べるループの先頭でこれを呼び、parser は変数の宣言を読むたびに呼ぶ（8.2.3）。

この規則で、次の 2 つがエラーになる。

| 書き方 | なぜエラーか |
|--------|--------------|
| `struct P { int x; struct P inner; };` | `inner` を置く時点で、`P` はまだ定義の途中 |
| `struct Q q;` が `struct Q { ... };` より前にある | `q` を宣言する時点で、`Q` はまだ定義されていない |

1 つ目は、そもそも成り立たない書き方だ。自分の中に自分を置くと、サイズが決まらない（自分のサイズを決めるのに、自分のサイズが要る）。ポインタにすれば（`struct P *inner;`）書ける。

この規則がないと、まだ定義されていない構造体は `get_struct` が作った空の構造体（サイズ 0）のまま置かれ、間違ったコードを黙って出してしまう。

メンバのない構造体 `struct E { };` も、`define_struct` でエラーにする（C の規格でも書けない）。メンバがないと「定義済み」の印が立たないからでもある。

## 8.2.3 文法の追加

構造体の定義は、トップレベルに置く。

```yacc
top_level
    : func_def                              { $$ = $1; }
    | type IDENT ';'                        { require_defined($1); $$ = new_global_var_decl($2, $1); }
    | type IDENT '[' INT_LIT ']' ';'        { require_defined($1); $$ = new_global_var_decl($2, type_array($1, $4)); }
    | STRUCT IDENT '{' members '}' ';'      { define_struct($2, $4); $$ = NULL; }
    ;

members
    : /* empty */                           { $$ = NULL; }
    | type IDENT ';' members                { $$ = new_member($2, $1, $4); }
    | type IDENT '[' INT_LIT ']' ';' members { $$ = new_member($2, type_array($1, $4), $7); }
    ;
```

**構造体の定義はコードを生まないので、AST には残さない**（`$$ = NULL`。`top_levels` 側で読み飛ばす）。定義の中身は `define_struct` がその場で構造体の表に登録し、変数やメンバの型（`Type` の `st`）を通して codegen から参照される。

メンバの規則は、ローカル変数の宣言と同じく、ふつうの形（`int val;`）と配列の形（`char name[5];`）の 2 つがある。配列のメンバの型は `type_array` で作るので、配置を決める `define_struct` には手を入れなくてよい。`align_of` は配列でも `base_size`（要素のサイズ）か `st->align` を返し、`type_size` は配列全体のサイズ（要素数 × 要素サイズ）を返すからだ。

型の規則に `struct S` と `struct S *` を足す。

```yacc
type
    : INT                                   { $$ = type_int(); }
    ...
    | STRUCT IDENT                          { $$ = type_struct(get_struct($2)); }
    | STRUCT IDENT '*'                      { $$ = type_ptr_to(type_struct(get_struct($2))); }
    ;
```

`type_ptr_to` は「その型へのポインタ」を作る関数で、`st` も引き継ぐ。第6章の `type_ptr(4)` はサイズしか受け取らなかったので、構造体の情報を運べなかった。配列を作る `type_array` も、サイズではなく要素の型を受け取るように変えた。

最後に、構造体のローカル変数は初期化子なしで宣言できるようにする。

```yacc
stmt
    ...
    | type IDENT ';'                        {
        /* 初期化子なしで宣言できるのは構造体だけ（配列と同じ扱い） */
        if (!$1->st || $1->is_pointer) yyerror("local variable needs an initializer");
        require_defined($1);
        $$ = new_var_decl($2, $1, NULL);
    }
```

tiny-c はローカル変数に初期化子を必須にしている。構造体には初期化子の構文（`{1, 2}`）がないので、配列と同じく初期化子なしを認める。`int x;` は今までどおりエラーになる。

変数を宣言する規則（グローバル変数の 2 つ、ローカル変数の 3 つ）は、どれも先頭で `require_defined` を呼ぶ（8.2.2）。宣言を読んだその時点で調べるので、ファイルの後ろで定義される構造体を値として置く変数も、正しく止まる。ポインタの変数や引数（`struct B *p`）は、構造体が後ろで定義されてもかまわない。

スタック上の場所の確保は、第6章の `add_local` がそのまま使える。`type_size` が構造体のサイズを返すので、8 の倍数に切り上げた分だけフレームを広げる。

## 次へ

次の 8.3 節では、決めたオフセットを使って `s.x` と `p->x` のコードを生成する。

---

**次へ:** [8.3 メンバへのアクセス](03_member.md)
