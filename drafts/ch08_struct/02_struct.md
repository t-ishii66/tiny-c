# 8.2 構造体の型を実装する

## 8.2.1 コンパイラは何を覚えておくか

8.1 節で決めた配置を、tiny-c に実装する。この節では、入力プログラムの `struct Node` と、それを覚えておく tiny-c のソースの `struct` が並ぶので、コードの 1 行目で、どちらかを確かめながら読んでほしい。

例は、`struct Node` の配列 `n` と、先頭を指すポインタ `p` だ。

```c
// 入力プログラム
struct Node { int val; struct Node *next; };

int main() {
    struct Node n[3];
    struct Node *p = &n[0];
    ...
}
```

この入力プログラムを実行すると、`n[3]` はスタックに 48 バイトの場所をとる。`n[0].next = &n[1];` のようにつないだところを描くと、次のようになる。プログラマが思い描くのは、この実行時の絵だ。

![実行時のメモリ: n[3] が 16 バイトずつ並び、n[0].next が n[1] を、n[1].next が n[2] を指す](images/fig-8-6.svg)

この絵どおりにメモリを読み書きするコードを出すには、コンパイラは「`struct Node` は 1 個 16 バイト」「`val` はオフセット 0、`next` はオフセット 8」を知っていなければならない。そこでコンパイラは、入力プログラムを読むと、`struct Node` の定義（どんなメンバが、どのオフセットにあるか）と、変数 `n`、`p` の型を、次の 3 つの構造体（`Type`、`Member`、`Struct`）で表して覚えておく。

```c
/* tiny-c のソース（ast.h） */
typedef struct Type Type;
struct Type {
    int is_pointer;
    int is_array;
    int base_size;     /* T のサイズ: 1 (char)、4 (int)。構造体なら使わない（0） */
    int array_size;
    Struct *st;        /* T が構造体ならその構造体、そうでなければ NULL（追加） */
};

typedef struct Member Member;
struct Member {
    char *name;
    Type *type;        /* メンバの型 */
    int offset;        /* 構造体の先頭からのバイト数 */
    Member *next;      /* 次のメンバ（宣言の順） */
};
struct Struct {
    char *name;
    Member *members;   /* 最初のメンバ */
    int size;          /* アラインメントの倍数に切り上げたサイズ */
    int align;         /* メンバのアラインメントの最大値 */
    Struct *next;      /* 構造体の表の次の要素 */
};
```

| 構造体 | 何を表すか | 例での中身 |
|--------|------------|------------|
| `Struct` | 構造体の定義 1 つ。名前、サイズ、アラインメント、メンバの並び | `struct Node` |
| `Member` | メンバ 1 つ。名前、型、オフセット。宣言の順に `next` でつながる | `val`、`next` |
| `Type` | 変数やメンバの型。第6章からあるもので、`st` を足した | `n`、`p`、`val`、`next` の型 |

`Member` の `next` 欄は、メンバを宣言の順につなぐためのもので、`struct Node` のメンバ `next` とは名前がたまたま同じなだけだ。

`tinyc` が入力プログラムを読み終えたとき、`tinyc` のメモリの中では、これらが次のようにつながっている。

![struct Node と変数 n、p が、コンパイラの中でどう表されるか](images/fig-8-7.svg)

この図の `Struct Node` の `size` の 16 と、2 つの `Member` の `offset` の 0 と 8 が、先ほどの実行時の絵の 16 と 0・8 そのものだ。codegen は、この数字からアドレスを計算する。たとえば `n[1].next` のアドレスは「`n` の先頭 + 1 × 16 + 8」で、実行時の絵のオフセット 24 になる。

図の読みどころは 2 つある。

**1. `Type` の `st` が `Struct` を指す。** 第6章の `Type` は「`int` か `char` か、ポインタか配列か」しか表せなかった。`st` が `Struct` を指していれば、「その型の中身は構造体だ」と分かる。`n` の型も `p` の型も、`st` で同じ `struct Node` を指している。構造体の型の `base_size` は 0 のままで、サイズは `st` の先の `size`（図の橙の 16）にだけある。

**2. `next` の型は、自分を含む構造体そのものを指す。** メンバ `next` の型は `struct Node *` なので、その `st` は `next` を含む `struct Node` 自身を指す（図の下を回る矢印）。

`Struct` は、定義された構造体ごとに 1 つずつ作り、`next` でつないだ表（構造体の表）にして `ast.c` に置く。parser が型 `struct Node` を読んだ時点で、名前から引けるようにするためだ。

## 8.2.2 lexer の追加

入力プログラムを読みながら 8.2.1 のデータ構造を作り上げる処理を、tiny-c のソースに書き足していく。順番は第1章と同じで、flex で記号を読めるようにし（8.2.2）、bison の文法規則で並びを読み（8.2.3）、そこから呼ぶ関数を `ast.c` に書く（8.2.4〜8.2.6）。

まずは flex で、構造体を書くための記号を読めるようにする。足すのは、キーワード 1 つと記号 2 つの 3 行だけだ。

```flex
/* tiny-c のソース（lexer.l） */
"struct"    { return STRUCT; }      /* 追加 */
"->"        { return ARROW; }       /* 追加 */
"."         { return '.'; }         /* 追加 */
```

`struct` は、`int` や `return` と同じく、識別子の規則 `[a-zA-Z_][a-zA-Z0-9_]*` より前に書く。長さが同じなら先に書いた規則が勝つので、`struct` が識別子として読まれずにすむ（第1章と同じ理由）。

`->` は `-` と `>` の 2 文字だが、flex は一番長く一致する規則を選ぶので、`"-"` の規則より `"->"` が勝つ。`p - >` のように間に空白があれば、`-` と `>` に分かれる。

`ARROW` と `.` を使うのはメンバへのアクセス（8.3 節）だが、lexer の変更はこの 3 行で全部なので、ここでまとめて足しておく。

## 8.2.3 文法の追加

lexer が `STRUCT` を返すようになったので、次は `parser.y` に文法規則を足す。ここで決めるのは、どんな並びを読んだときに、どの関数を呼ぶかだけだ。呼ぶ関数（`new_member`、`define_struct`、`get_struct`）の中身は、8.2.4 と 8.2.5 で `ast.c` に書く。

構造体の定義は、トップレベルに置く。

```yacc
/* tiny-c のソース（parser.y） */
top_level
    : func_def                              { $$ = $1; }
    ...
    | STRUCT IDENT '{' members '}' ';'      { define_struct($2, $4); $$ = NULL; }
    ;

members
    : /* empty */                           { $$ = NULL; }
    | type IDENT ';' members                { $$ = new_member($2, $1, $4); }
    | type IDENT '[' INT_LIT ']' ';' members { $$ = new_member($2, type_array($1, $4), $7); }
    ;
```

**構造体の定義はコードを生まないので、AST には残さない**（`$$ = NULL`。`top_levels` 側で読み飛ばす）。その代わり、定義を読み進めるあいだに、8.2.1 の図のデータ構造ができあがっていく。メンバ宣言を読むたびに `new_member` が `Member` を作り、`};` まで読んだら `define_struct` が `Struct Node` にメンバをつなぎ、オフセットとサイズを書き込む。

メンバの規則は、ローカル変数の宣言と同じく、ふつうの形（`int val;`）と配列の形（`struct Point pt[2];`）の 2 つがある。

型の規則には、`struct S` と `struct S *` を足す。

```yacc
/* tiny-c のソース（parser.y） */
type
    : INT                                   { $$ = type_int(); }
    ...
    | STRUCT IDENT                          { $$ = type_struct(get_struct($2)); }
    | STRUCT IDENT '*'                      { $$ = type_ptr_to(type_struct(get_struct($2))); }
    ;
```

`get_struct` は、名前で構造体の表を引く関数だ。型 `struct Node` の `st` は、こうして引いた `Struct Node` を指す。

`type_ptr_to` は「その型へのポインタ」を作る関数で、`st` も引き継ぐ。第6章の `type_ptr(4)` はサイズしか受け取らなかったので、構造体の情報を運べなかった。配列を作る `type_array` も、サイズではなく要素の型を受け取るように変えた。

## 8.2.4 構造体を作る ── `define_struct` でオフセットを決める

8.2.1 の図の姿は、次の 3 段階でできあがる。

1. **メンバを並べる**: `struct Node {` に続くメンバ宣言（`int val;`、`struct Node *next;`）を 1 つ読むたびに、`Member` を 1 つ作ってつなぐ。この時点では名前と型だけで、**オフセットはまだ決まっていない**。
2. **配置を決める**: `};` まで読んだら `define_struct` を呼ぶ。`define_struct` は `get_struct` で `Struct` を引き（なければ作り）、各メンバのオフセットと、構造体のサイズ・アラインメントを決めて書き込む。
3. **型から指す**: そのあと `struct Node n[3];` や `struct Node *p` を読むと、その `Type` を作り、`st` に `struct Node` を入れる。サイズは写さない。

段階 1 と 3 は、読んだ内容をデータ構造に記録するだけだ。新しく考えることがあるのは段階 2 だけで、8.1 節のアラインメントの規則をそのままコードにする。

```c
/* tiny-c のソース（ast.c） */
static int align_of(Type *t) {
    if (t->is_pointer) return 8;         /* 規則 1: ポインタ 8 */
    if (t->st) return t->st->align;      /* 構造体: メンバの最大値（その配列も） */
    return t->base_size;                 /* 規則 1: char 1、int 4（その配列も） */
}

static int align_up(int n, int a) { return (n + a - 1) / a * a; }

void define_struct(char *name, Member *members) {
    Struct *st = get_struct(name);
    ...
    int offset = 0, align = 1;
    for (Member *m = members; m; m = m->next) {
        int a = align_of(m->type);
        offset = align_up(offset, a);    /* 規則 2: アラインメントの倍数まで進める */
        m->offset = offset;
        offset += type_size(m->type);
        if (a > align) align = a;        /* 規則 3: 構造体のアラインメントは最大値 */
    }
    st->members = members;
    st->align = align;
    st->size = align_up(offset, align);  /* 規則 3: サイズを切り上げる */
    ...
}
```

### `align_up` のしくみ

`align_up(n, a)` は、「`n` 以上で、いちばん小さい `a` の倍数」を返す。8.1 節の規則 2（アラインメントの倍数まで進める）も規則 3（サイズを切り上げる）も、この関数 1 つで書ける。

式 `(n + a - 1) / a * a` は、2 段に分けて読む。

1. **`/ a * a` だけなら、`a` の倍数への切り捨て**。C の整数の割り算は小数点以下を捨てるので、`9 / 4 * 4` は `2 * 4` = 8 になる。数直線を `a` ごとの帯に区切って見ると、「いる帯の左端に戻る」動きだ。
2. **先に `a - 1` を足すと、切り捨てが切り上げに変わる**。

`a` = 4 のときを数直線で見る。

![align_up(n, 4) の計算: 3 を足してから、4 の倍数に切り捨てる](images/fig-8-8.svg)

図のとおり、1 は 3 を足すとちょうど 4 になる。6 は 3 を足すと 9 になり、9 がいる帯（8〜11）の左端の 8 に戻る。もとから倍数の 4 は、3 を足しても 7 で次の帯に届かないので、4 のまま変わらない。

**足すのが `a` ではなく `a - 1` なのは、もとから倍数のときに、次の倍数まで進めてしまわないためだ**。`a` を足すと、`align_up(4, 4)` が (4 + 4) / 4 * 4 = 8 になり、置ける場所を 1 つ飛ばしてしまう。

`struct Node { int val; struct Node *next; }` をたどると:

| メンバ | 進める前の `offset` | `a` | 置き場所 | 置いたあとの `offset` |
|--------|---------------------|-----|----------|-----------------------|
| `val` | 0 | 4 | 0 | 4 |
| `next` | 4 | 8 | 8 | 16 |

最後に `align_up(16, 8)` = 16 がサイズになる。

`struct Rect` の `pt` のような配列のメンバも、同じコードで済む。`align_of` は配列でも要素のアラインメントを返し（8.1.4）、`type_size` は配列全体のサイズ（要素数 × 要素サイズ）を返すからだ。

ところが、構造体の名前は、定義が終わる前に出てくることがある。`struct Node *next` のように自分の定義の中で使う場合や、後ろで定義される構造体を先に使う場合だ。8.2.5 と 8.2.6 では、そうした場合をどう扱うかを決める。結論から言うと、**ポインタなら定義の前でも使ってよく、値として置くなら定義済みでなければならない**。

## 8.2.5 定義より前の構造体を指すポインタ ── `struct Node *next`

```c
// 入力プログラム
struct Node { int val; struct Node *next; };
```

`next` の型 `struct Node *` を読んでいる時点では、`struct Node` の定義はまだ終わっていない。サイズも分からない。

そこで `get_struct` は、名前で構造体の表を引き、**見つかればそれを返し、見つからなければ中身が空の構造体を作って表に登録してから返す**。

```c
/* tiny-c のソース（ast.c） */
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

**① `struct Node *next;` まで読んだとき**: 型 `struct Node *` を読んだところで、parser が `get_struct("Node")` を呼ぶ。表に `Node` はまだないので、中身が空の `Struct Node`（メンバなし、サイズ 0）を作って表に登録する。`next` の型の `st` は、いま作った空の `Struct Node` を指す。続けて `next;` まで読むと、メンバ `next` の `Member` ができる。この時点で、メンバ `val` と `next` は `Member` としてできているが、まだどの `Struct` にも属しておらず、オフセットも決まっていない。

**② `};` まで読んだとき**: parser が `define_struct("Node", メンバの並び)` を呼ぶ。`define_struct` の最初の `get_struct("Node")` は、① で作った空の `Struct Node` を見つけて返す。新しくは作らない。`define_struct` はメンバのオフセットを決め、その同じ `Struct Node` に、メンバ・アラインメント（8）・サイズ（16）を書き込む。

![struct Node の定義を読むあいだに、Struct Node がどう作られ、埋まるか](images/fig-8-9.svg)

`next` の型の `st` は、① からずっと同じオブジェクトを指している。だから ② のあとは、`next` の型から見ても、`Struct Node` は「メンバあり、サイズ 16」だ。

自分の名前が定義の中に出てこない構造体（`struct Point` など）では、① は起きない。② の `get_struct("Point")` が表に何も見つけず、その場で作って返す。どちらの場合も `get_struct` が「あれば返し、なければ作る」ので、`define_struct` は同じコードで済む。

### サイズは、使うときに `Struct` から読む

構造体へのポインタを使うコードでは、構造体のサイズが必要になることがある。たとえば `struct Node *` 型のポインタ `p` に対して `p + 1` と書くと、`p` は 1 バイトではなく構造体 1 個分、つまり 16 バイト進まなければならない。

このサイズをどこから取るかは、型によって分かれる。

- **構造体以外の型**（`int *`、`char *` など）: `Type` の `base_size` から取る
- **構造体の型**（`struct Node *` など）: `st` が指す `Struct` 自身の `size` から取る

![T のサイズをどこから取るか: 構造体以外は Type の base_size、構造体は st が指す Struct の size](images/fig-8-10.svg)

構造体だけ別にしているのは、① で見たとおり、`struct Node *` 型は `struct Node` の定義が終わる前にも作られるからだ。その時点の `Struct Node` はサイズ 0 なので、型を作るときにサイズを `Type` に写してしまうと、0 のまま残る。サイズを `Struct` から読むのはそれを使う式をコンパイルするとき（codegen）で、その時点ではファイル全体を読み終えているので、`st->size` は 16 になっている。

この振り分けをするのが、要素のサイズを返す関数 `elem_size` だ。`a[i]` の添字の計算も、ポインタ算術の `p + 1`（8.4 節）も、構造体の変数や配列が占めるバイト数（`type_size`）も、要素のサイズはこの関数から読む。

```c
/* tiny-c のソース（ast.c） ── T、T*、T[n] の T のサイズ */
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

## 8.2.6 構造体を値として置く ── 定義済みでなければならない

ポインタなら、指す先の構造体がまだ定義されていなくてもよい。ポインタそのもののサイズは中身によらず 8 バイトなので、配置を決めるときには困らないし、指す先のサイズは使うときに読めばよいからだ。

構造体そのもの（値）を置く場合は、そうはいかない。「値として置く」とは、ポインタを介さずに、構造体の中身がまるごとその場所を占める置き方のことだ。

```c
// 入力プログラム
struct Point { int x; int y; };                                   // 8 バイト
struct Rect { char c; struct Point pt[2]; struct Rect *next; };   // メンバ: Rect の中に Point が 2 つ並ぶ

struct Point origin;                            // グローバル変数: .bss に 8 バイト

int main() {
    struct Point p;                             // ローカル変数: スタックに 8 バイト
    struct Point a[3];                          // 配列の要素: スタックに 8 × 3 = 24 バイト
    struct Point *q = &p;                       // これはポインタ。値として置くのではない
    ...
}
```

`pt`、`origin`、`p`、`a` は、どれも `struct Point` の中身をその場所に持つ。`q` だけはポインタなので、持っているのは 8 バイトのアドレスで、`struct Point` の中身ではない。

値として置くときは、メンバならオフセットを決めるとき、ローカル変数ならスタックの場所を確保するとき、グローバル変数なら `.zero N` を出すときに、**その場で** サイズが要る。上の例なら、`Rect` の `next` のオフセット（24）も、`a` が確保するスタックの大きさ（24）も、`struct Point` のサイズ 8 が分からないと決まらない。そこで、値として置く構造体は、定義済みでなければならない、という規則を設ける。

```c
/* tiny-c のソース（ast.c） ── 値として置く構造体（メンバ、変数、配列の要素）は定義済みであること */
void require_defined(Type *t) {
    if (t->st && !t->is_pointer && !t->st->members) {
        fprintf(stderr, "struct %s is not defined yet (use a pointer)\n", t->st->name);
        exit(1);
    }
}
```

`!t->st->members`（メンバがまだない）が「まだ定義されていない」の印だ。

呼ぶのは、値として置く場所を決める 2 か所だ。1 つ目はメンバで、`define_struct` がメンバを並べるループの先頭で呼ぶ（8.2.4 のコードに 1 行足す）。

```c
/* tiny-c のソース（ast.c） ── define_struct のループ */
    for (Member *m = members; m; m = m->next) {
        require_defined(m->type);        /* 追加: 値として置く構造体は定義済みであること */
        int a = align_of(m->type);
        ...
```

2 つ目は変数で、parser が変数の宣言を読んだその時点で呼ぶ。グローバル変数の 2 つの規則と、ローカル変数の 3 つの規則の先頭だ。

```yacc
/* tiny-c のソース（parser.y） */
top_level
    ...
    | type IDENT ';'                        { require_defined($1); $$ = new_global_var_decl($2, $1); }
    | type IDENT '[' INT_LIT ']' ';'        { require_defined($1); $$ = new_global_var_decl($2, type_array($1, $4)); }
    ...

stmt
    ...
    | type IDENT '=' expr ';'               { require_defined($1); $$ = new_var_decl($2, $1, $4); }
    | type IDENT '[' INT_LIT ']' ';'        { require_defined($1); $$ = new_var_decl($2, type_array($1, $4), NULL); }
    | type IDENT ';'                        {
        /* 初期化子なしで宣言できるのは構造体だけ（配列と同じ扱い） */
        if (!$1->st || $1->is_pointer) yyerror("local variable needs an initializer");
        require_defined($1);
        $$ = new_var_decl($2, $1, NULL);
    }
```

ローカル変数の 3 つ目の規則（`type IDENT ';'`）は、この章で足したものだ。tiny-c はローカル変数に初期化子を必須にしているが、構造体には初期化子の構文（`{1, 2}`）がない。そこで配列と同じく、構造体だけは初期化子なしを認める。`int x;` は今までどおりエラーになる。

宣言を通ったあとのスタック上の場所の確保は、第6章の `add_local` がそのまま使える。`type_size` が構造体のサイズを返すので、8 の倍数に切り上げた分だけフレームを広げる。

`require_defined` で、次の 2 つがエラーになる。

| 書き方 | なぜエラーか |
|--------|--------------|
| `struct Node { int val; struct Node next; };`（`*` の書き忘れ） | `next` を置く時点で、`Node` はまだ定義の途中 |
| `struct Node n;` が `struct Node { ... };` より前にある | `n` を宣言する時点で、`Node` はまだ定義されていない |

1 つ目は、そもそも成り立たない書き方だ。自分の中に自分を置くと、サイズが決まらない（自分のサイズを決めるのに、自分のサイズが要る）。`*` を付けてポインタにすれば書ける。

この規則がないと、まだ定義されていない構造体は `get_struct` が作った空の構造体（サイズ 0）のまま置かれ、間違ったコードを黙って出してしまう。

メンバのない構造体 `struct E { };` も、`define_struct` でエラーにする（C の規格でも書けない）。メンバがないと「定義済み」の印が立たないからでもある。

## 次へ

次の 8.3 節では、決めたオフセットを使って `s.x` と `p->x` のコードを生成する。

---

**次へ:** [8.3 メンバへのアクセス](03_member.md)
