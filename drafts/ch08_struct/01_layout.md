# 8.1 構造体の型とメモリ配置

## 8.1.1 メンバは 8 バイトの区画に並ぶ

表紙の `rects.c` の `struct Point` から始める。

```c
// 入力プログラム
struct Point { int x; int y; };
```

tiny-c は、メンバを宣言の順に、**8 バイトの区画** に 1 つずつ置く。第3章で、ローカル変数を `int` でも 8 バイトずつ置いたのと同じ割り切りだ（3.2.2）。

![struct Point のメモリ配置: x がオフセット 0〜3、y が 8〜11。4〜7 と 12〜15 は区画の余り](images/fig-8-1.svg)

- `x` のオフセットは 0、`y` のオフセットは 8
- `struct Point` のサイズは 16 バイト

構造体の先頭から各メンバまでのバイト数を **オフセット** と呼ぶ。`p.y` のアドレスは「`p` の先頭アドレス + 8」で求まる。`int` は 4 バイトなので、区画の後ろ半分（4〜7 と 12〜15）は使わない余りになる。

表紙の `struct Node`（`int val; struct Node *next_node;`）も同じで、`val` のオフセットは 0、`next_node` は 8、`struct Node` のサイズは 16 バイトだ。

8 バイトより大きいメンバには、区画を続けて割り当てる。配列のメンバで確かめる。

```c
// 入力プログラム
struct Buf { char tag; int vals[3]; char name[5]; };
```

![struct Buf のメモリ配置: tag がオフセット 0（1〜7 は余り）、vals が 8〜19（要素は 8、12、16 から 4 バイトずつ。20〜23 は余り）、name が 24〜28（要素は 1 バイトずつ。29〜31 は余り）。サイズは 32](images/fig-8-2.svg)

- `tag` は 1 バイトだが、区画を 1 つ使う。オフセットは 0
- `vals` は `int` 3 つで 12 バイト。区画を 2 つ続けて使い、オフセットは 8
- `name` は `char` 5 つで 5 バイト。区画を 1 つ使い、オフセットは 24
- `struct Buf` のサイズは 32 バイト

区画の境目に揃うのは、メンバの先頭だけだ。配列のメンバの中では、要素は要素のサイズで詰めて並ぶ。`vals` の要素は 4 バイトずつ 8、12、16 に、`name` の要素は 1 バイトずつ 24〜28 に並ぶ。第6章のローカル変数の配列（`int a[5]` は 20 バイトを 24 バイトに切り上げる。6.2.4.1）と同じ扱いだ。

構造体のメンバも、同じく区画を続けて使う。表紙の `struct Rect` で見る。

![struct Rect のメモリ配置: c がオフセット 0、lt が 8〜23、rb が 24〜39（どちらも struct Point）、next_node が 40〜47。サイズは 48](images/fig-8-3.svg)

16 バイトの `lt` と `rb` が、区画を 2 つずつ使う。オフセットは `c` が 0、`lt` が 8、`rb` が 24、`next_node` が 40 で、サイズは 48 バイトだ。

まとめると、tiny-c の構造体の配置は 2 つの約束で決まる。

1. メンバは、宣言の順に、8 バイトの区画に置く。8 バイトより大きいメンバは、区画を続けて使う。
2. 構造体のサイズは、使った区画の合計。

### Tips: アラインメント ── 揃えないと落ちることもある

本物の C コンパイラは、メンバを型ごとの区切りに揃えて置く。`int` は 4 の倍数、ポインタは 8 の倍数のアドレスだ。この区切りを **アラインメント** と呼ぶ。隙間が tiny-c より少なく済むので、gcc なら `struct Point` は 16 ではなく 8 バイトになる。

実は、アラインメントにはもう出会っている。第5章で、`call` の直前に `%rsp` を 16 の倍数に揃えないと、`printf` が落ちることを見た（5.2 節）。`printf` の中に、16 の倍数のアドレスでしか使えない命令があるからだ。揃え方は、守らないとプログラムが止まることもある約束なのだ。

tiny-c の 8 バイトの区画は、`char` の 1、`int` の 4、ポインタの 8 の、どの区切りの倍数にもなっている。だから型ごとに置き方を変えなくても、構造体の先頭が 8 の倍数の番地にあれば、メンバは自然に揃う。ローカル変数はもともと 8 の倍数の番地に置かれ、グローバル変数もこの章で `.align 8` を付けて 8 の倍数の番地から置くようにした（8.4.4）。隙間は本物より増えるが、約束は 1 つで済む。

> **Alice**: 揃えないと落ちるなんて、行儀が悪いと怒られるのね。
>
> **Bob**: CPU はけっこう几帳面なんだ。tiny-c は、いちばん大きい 8 に全部揃えて、文句を言わせないことにしたわけ。

## 8.1.2 コンパイラは何を覚えておくか

ここからは、コンパイラの実装の話に移る。入力プログラムの `struct Node` と、それを覚えておく tiny-c のソースの `struct` が並ぶので、コードの 1 行目で、どちらかを確かめながら読んでほしい。

例は、`struct Node` の配列 `n` と、先頭を指すポインタ `p` だ。

```c
// 入力プログラム
struct Node { int val; struct Node *next_node; };

int main() {
    struct Node n[3];
    struct Node *p = &n[0];
    ...
}
```

この入力プログラムを実行すると、`n[3]` はスタックに 48 バイトの場所をとる。`n[0].next_node = &n[1];` のようにつないだところを描くと、次のようになる。プログラマが思い描くのは、この実行時の絵だ。

![実行時のメモリ: n[3] が 16 バイトずつ並び、n[0].next_node が n[1] を、n[1].next_node が n[2] を指す](images/fig-8-4.svg)

この絵どおりにメモリを読み書きするコードを出すには、コンパイラは「`struct Node` は 1 個 16 バイト」「`val` はオフセット 0、`next_node` はオフセット 8」を知っていなければならない。そこでコンパイラは、入力プログラムを読むと、`struct Node` の定義（どんなメンバが、どのオフセットにあるか）と、変数 `n`、`p` の型を、次の 3 つの構造体（`Type`、`Member`、`Struct`）で表して覚えておく。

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
    int size;          /* 使った区画の合計（8 の倍数） */
    Struct *next;      /* 構造体の表の次の要素 */
};
```

| tiny-c のソースの構造体 | 何を覚えるか | 入力プログラムの `struct Node` なら |
|--------------------------|--------------|------------------------------------|
| `Struct` | 構造体の定義 1 つ（名前、サイズ、メンバの並び） | `struct Node` の定義を覚える（名前 `"Node"`、サイズ 16、メンバ `val` と `next_node`） |
| `Member` | メンバ 1 つ（名前、型、オフセット）。メンバどうしは、宣言の順に `Member` の `next` 欄でつなぐ | `struct Node` のメンバを 1 つずつ覚える（`val` はオフセット 0、`next_node` は 8 で、`Member` が 2 つ） |
| `Type` | 変数やメンバの型。第6章からあるもので、構造体を指す `st` を足した | 変数 `n`、`p` と、メンバ `val`、`next_node` の型を覚える |

`tinyc` が入力プログラムを読み終えたとき、`tinyc` のメモリの中では、これらが次のようにつながっている。

![struct Node と変数 n、p が、コンパイラの中でどう表されるか](images/fig-8-5.svg)

この図の `Struct Node` の `size` の 16 と、2 つの `Member` の `offset` の 0 と 8 が、先ほどの実行時の絵の 16 と 0・8 そのものだ。codegen は、この数字からアドレスを計算する。たとえば `n[1].next_node` のアドレスは「`n` の先頭 + 1 × 16 + 8」で、実行時の絵のオフセット 24 になる。

図の読みどころは 2 つある。

**1. `Type` の `st` が `Struct` を指す。** 第6章の `Type` は「`int` か `char` か、ポインタか配列か」しか表せなかった。`st` が `Struct` を指していれば、「その型の中身は構造体だ」と分かる。`n` の型も `p` の型も、`st` で同じ `struct Node` を指している。構造体の型の `base_size` は 0 のままで、サイズは `st` の先の `size`（図の橙の 16）にだけある。

**2. `next_node` の型は、自分を含む構造体そのものを指す。** メンバ `next_node` の型は `struct Node *` なので、その `st` は `next_node` を含む `struct Node` 自身を指す（図の下を回る矢印）。

`Struct` は、定義された構造体ごとに 1 つずつ作り、`next` でつないだ表（構造体の表）にして `ast.c` に置く。表の先頭は、`ast.c` の変数 `structs` が指す（図の上の `structs`）。parser が型 `struct Node` を読んだ時点で、名前から引けるようにするためだ。

## 8.1.3 lexer の追加

入力プログラムを読みながら 8.1.2 のデータ構造を作り上げる処理を、tiny-c のソースに書き足していく。順番は第1章と同じで、この項で flex に記号を足し、8.1.4 で bison の文法規則を足し、そこから呼ぶ関数を 8.1.5〜8.1.8 で `ast.c` に書く。

まずは flex で、構造体を書くための記号を読めるようにする。足すのは、キーワード 1 つと記号 2 つの 3 行だけだ。

```flex
/* tiny-c のソース（lexer.l） */
"struct"    { return STRUCT; }      /* 追加 */
"->"        { return ARROW; }       /* 追加 */
"."         { return '.'; }         /* 追加 */
```

`struct` は、`int` や `return` と同じく、識別子の規則 `[a-zA-Z_][a-zA-Z0-9_]*` より前に書く。長さが同じなら先に書いた規則が勝つので、`struct` が識別子として読まれずにすむ（第1章と同じ理由）。

`->` は `-` と `>` の 2 文字だが、flex は一番長く一致する規則を選ぶので、`"-"` の規則より `"->"` が勝つ。`p - >` のように間に空白があれば、`-` と `>` に分かれる。

`ARROW` と `.` を使うのはメンバへのアクセス（8.2 節）だが、lexer の変更はこの 3 行で全部なので、ここでまとめて足しておく。

## 8.1.4 文法の追加

lexer が `STRUCT` を返すようになったので、次は `parser.y` に文法規則を足す。ここで決めるのは、どんな並びを読んだときに、どの関数を呼ぶかだけだ。呼ぶ関数（`new_member`、`define_struct`、`get_struct`）の中身は、8.1.5 と 8.1.6 で `ast.c` に書く。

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

**構造体の定義はコードを生まないので、AST には残さない**（`$$ = NULL`。`top_levels` 側で読み飛ばす）。その代わり、定義を読み進めるあいだに、8.1.2 の図のデータ構造ができあがっていく。`}` まで読むと `new_member` がメンバの `Member` を作り、`};` まで読んだら `define_struct` が `Struct Node` にメンバをつなぎ、オフセットとサイズを書き込む。その順番は、8.1.5〜8.1.7 で図にして追う。

メンバの規則は、ローカル変数の宣言と同じく、ふつうの形（`int val;`）と配列の形（`int vals[3];`）の 2 つがある。配列のメンバの型は `type_array` で作るので、配置を決める `define_struct`（8.1.6）には手を入れなくてよい。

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

`type_struct` と `type_ptr_to` は、この章で足した型を作る関数だ。配列を作る `type_array` も、あわせて直した。

```c
/* tiny-c のソース（ast.c） */
Type *type_struct(Struct *st) {          /* struct S（追加） */
    Type *t = calloc(1, sizeof(Type));
    t->st = st;                          /* 構造体を指すだけ。base_size は 0 のまま */
    return t;
}

Type *type_ptr_to(Type *base) {          /* T → T*（追加） */
    Type *t = type_ptr(base->base_size); /* 第6章からある type_ptr でポインタ型を作り */
    t->st = base->st;                    /* st も引き継ぐ */
    return t;
}

Type *type_array(Type *base, int n) {    /* T → T[n]（変更: 第6章は type_array(int base_size, int n)） */
    Type *t = calloc(1, sizeof(Type));
    t->is_array = 1;
    t->base_size = base->base_size;
    t->st = base->st;                    /* 追加: st も引き継ぐ */
    t->array_size = n;
    return t;
}
```

`type_struct` は、`st` に構造体を入れるだけの型を作る。構造体のサイズは `Type` には写さず、使うときに `st` の先から読む（8.1.6 の後半）。

`type_ptr_to` は「その型へのポインタ」を作る。第6章の `type_ptr(4)` はサイズしか受け取らなかったので、構造体の情報を運べなかった。そこで、型そのものを受け取り、`base_size` と一緒に `st` も引き継ぐ。`type_array` も同じ理由で、サイズではなく要素の型を受け取るように変えた。3 つとも、**`base_size` と一緒に `st` も運ぶ** という同じ考え方で書いている。

## 8.1.5 メンバを読む ── `get_struct` は、なければ空の構造体を作る

ここからは、8.1.2 の入力プログラムを先頭から読み進めながら、8.1.2 の図がどの順でできあがっていくかを見る。図はどれも 8.1.2 の図と同じ配置で描き、その時点までにできたものだけを載せる。新しくできた箱には「新」、値が書き込まれた箱には「更新」の印を付ける。

| どこまで読んだか | 起きること | 項 |
|------------------|------------|----|
| `struct Node { int val; struct Node *next_node; };` の `}` まで | メンバの `Member` と型ができる。`Struct Node` は空のまま | 8.1.5 |
| 同じ行の最後の `;` まで | `define_struct` がオフセットとサイズを決める | 8.1.6 |
| `struct Node n[3];` と `struct Node *p = &n[0];` まで | 変数の型ができ、8.1.2 の図が完成する | 8.1.7 |

最初は、構造体の定義のメンバだ。

```c
// 入力プログラム
struct Node { int val; struct Node *next_node; };
```

`next_node` の型 `struct Node *` を読んでいる時点では、`struct Node` の定義はまだ終わっていない。サイズも分からない。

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

構造体の表は、`ast.c` の変数 `structs` を先頭にした連結リストだ。新しく作った構造体は、最後の 2 行（`s->next = structs; structs = s;`）で表の先頭につなぐ。`struct Node` はこのプログラムで最初の構造体なので、`structs` は `Struct Node` を指し、その `next` は NULL になる。

メンバの `Member` を作る `new_member` が呼ばれるのは、`}` が見えた時点だ。8.1.4 の `members` の規則は右再帰（`type IDENT ';' members`）なので、parser は `}` を見てメンバの並びの終わりを知り、後ろのメンバから順に `Member` を作って前へつなぐ。できあがる並びは宣言の順になる。`define_struct` は、そのあと `};` を読み終えてから呼ばれる（8.1.6）。

読んだところと、呼ばれる関数、できるものを並べると、次のようになる。

| 読んだところ | 呼ばれる関数 | できるもの |
|--------------|--------------|------------|
| `int`（`val` の型） | `type_int()` | `val` の型（`base_size` 4） |
| `struct Node *`（`next_node` の型） | `get_struct("Node")` → `type_struct` → `type_ptr_to` | 空の `Struct Node`（表にないので作られ、`structs` が指す表の先頭につながる。`size` 0、`members` NULL）と、それを `st` で指す `next_node` の型（`is_pointer` 1） |
| `}`（次に来ると分かった時点） | `new_member("next_node", …)`、`new_member("val", …)` の順 | `Member` が 2 つ。`val` の `next` 欄が `next_node` の `Member` を指す。`offset` はまだ決まっていない |

![} まで読んだとき: Member val と next_node（offset は ?）、それぞれの型、空の Struct Node ができた](images/fig-8-6.svg)

`next_node` の型の `st` は、まだ空の `Struct Node` を指している。中身はこのあと `define_struct` が書き込むので、今は空のまま指しておけばよい。

## 8.1.6 `};` で配置を決める ── `define_struct`

`};` まで読むと、parser が `define_struct("Node", メンバの並び)` を呼ぶ。8.1.1 の 2 つの約束を、そのままコードにした関数だ。

```c
/* tiny-c のソース（ast.c） */
int round_up_8(int n) { return (n + 7) & ~7; }      /* 8 の倍数に切り上げる */

void define_struct(char *name, Member *members) {
    Struct *st = get_struct(name);
    ...
    int offset = 0;
    for (Member *m = members; m; m = m->next) {
        m->offset = offset;                         /* 約束 1: 宣言の順に置く */
        offset += round_up_8(type_size(m->type));   /* 約束 1: 区画を使う */
    }
    st->members = members;
    st->size = offset;                              /* 約束 2: 使った区画の合計 */
    ...
}
```

`type_size` は第6章（6.1 節）からある関数で、その型の値がまるごと占めるバイト数を返す。`int` なら 4、ポインタなら 8、配列なら 要素サイズ × 要素数 だ。この章では、構造体のサイズも返せるように少し修正している（この項の後半で見る）。

`round_up_8` は、ローカル変数の場所を確保する `add_local` が第6章から使ってきた関数だ。`codegen.c` から `ast.c` に移して、構造体のメンバでも同じ切り上げを使う。式 `(n + 7) & ~7` は、5.3 節でフレームを 16 の倍数に切り上げた `(frame_size + 15) & ~15` と同じ形だ。

この章に出てくるメンバの大きさで、数直線に描くと次のようになる。7 を足してから、8 の倍数に切り捨てる。

![round_up_8 の具体例: 1→8、4→8、8→8、12→16、32→32。7 を足してから 8 の倍数に切り捨てる](images/fig-8-7.svg)

`define_struct` の先頭の `get_struct("Node")` は、8.1.5 で作った空の `Struct Node` を見つけて返す。新しくは作らない。だから `define_struct` は、`next_node` の型の `st` が指している、その箱に書き込むことになる。

ループの中の変数の値を、回ごとに追うと次のようになる。

| 回 | `m` | `type_size(m->type)` | `m->offset` に入る値 | ループのあとの `offset` |
|----|-----|----------------------|----------------------|-------------------------|
| 1 | `val` の `Member` | 4 | 0 | 8 |
| 2 | `next_node` の `Member` | 8 | 8 | 16 |

ループを抜けると、`st->members` にメンバの並びが、`st->size` に `offset` の 16 が入る。

![}; まで読み、define_struct を呼んだあと: offset 0 と 8、size 16 が書き込まれ、Struct Node から members がつながった](images/fig-8-8.svg)

`next_node` の型の `st` は、8.1.5 からずっと同じ箱を指している。だから今は、`next_node` の型から見ても、`Struct Node` は「メンバあり、サイズ 16」だ。

自分の名前が定義の中に出てこない構造体（`struct Point` など）では、8.1.5 の空の構造体は作られない。`define_struct` の `get_struct("Point")` が表に何も見つけず、その場で作って返す。どちらの場合も `get_struct` が「あれば返し、なければ作る」ので、`define_struct` は同じコードで済む。

`struct Rect` の `lt` のような構造体のメンバも、`int vals[3]` のような配列のメンバも、同じコードで済む。`lt` の `type_size` は `struct Point` の 16 バイトなので区画 2 つぶん、`vals` は 12 バイトなので、切り上げて区画 2 つぶん進む。

### サイズは、使うときに `Struct` から読む

構造体へのポインタを使うコードでは、構造体のサイズが必要になることがある。たとえば `struct Node *` 型のポインタ `p` に対して `p + 1` と書くと、`p` は 1 バイトではなく構造体 1 個分、つまり 16 バイト進まなければならない。

このサイズをどこから取るかは、型によって分かれる。

- **構造体以外の型**（`int *`、`char *` など）: `Type` の `base_size` から取る
- **構造体の型**（`struct Node *` など）: `st` が指す `Struct` 自身の `size` から取る

![T のサイズをどこから取るか: 構造体以外は Type の base_size、構造体は st が指す Struct の size](images/fig-8-9.svg)

構造体だけ別にしているのは、8.1.5 で見たとおり、`struct Node *` 型は `struct Node` の定義が終わる前にも作られるからだ。その時点の `Struct Node` はサイズ 0 なので、型を作るときにサイズを `Type` に写してしまうと、0 のまま残る。サイズを `Struct` から読むのはそれを使う式をコンパイルするとき（codegen）で、その時点ではファイル全体を読み終えているので、`st->size` は 16 になっている。

だから、定義の途中の構造体を指すポインタを、特別扱いする必要はない。後で定義される別の構造体へのポインタ（2 つの構造体が互いを指す場合も含む）も、同じ理由で書ける。

第7章までは、要素サイズは `base_size` そのものだったので、`a[i]` の codegen（6.2.4.3）も `t->base_size` を直接読んでいた。構造体の型が入ると、この振り分けが要る。そこで、要素サイズを返す関数 `elem_size` を新しく作る。`a[i]` の添字の計算も、ポインタ算術の `p + 1`（8.3 節）も、構造体の変数や配列が占めるバイト数（`type_size`）も、要素サイズはこの関数から読む。

```c
/* tiny-c のソース（ast.c） ── T、T*、T[n] の T のサイズ（追加） */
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

`define_struct` で使った `type_size` も、この `elem_size` を通すように修正した。第7章までは `base_size` を直接読んでいたが、構造体の型の `base_size` は 0 なので、そのままでは `struct Node n[3];` のサイズが 0 × 3 = 0 になってしまう。

```c
/* tiny-c のソース（ast.c） ── その型の値がまるごと占めるバイト数 */
int type_size(Type *t) {
    if (!t) return 8;
    if (t->is_pointer) return 8;
    if (t->is_array) return elem_size(t) * t->array_size;   /* 変更: base_size → elem_size */
    return elem_size(t);                                    /* 変更: base_size → elem_size */
}
```

これで、`struct Node` なら 16、`struct Node n[3];` なら 16 × 3 = 48 が返る。`int` や `char` の型は、`elem_size` がこれまでどおり `base_size` を返すので、第7章と同じ値になる。

`a[i]` のアドレスを求める `gen_addr` の `NODE_INDEX`（6.2.4.3）も、`int es = t->base_size;` を `int es = elem_size(t);` に変えた。これで、構造体の配列の `n[1]` も 16 バイト先を指す。

## 8.1.7 変数を宣言する ── 8.1.2 の図ができあがる

構造体の定義のあとは、`main` の中の変数の宣言だ。

```c
// 入力プログラム
int main() {
    struct Node n[3];
    struct Node *p = &n[0];
    ...
}
```

| 読んだところ | 呼ばれる関数 | できるもの |
|--------------|--------------|------------|
| `struct Node`（`n` の型） | `get_struct("Node")`（定義済みの `Struct Node` を返す）→ `type_struct` | `st` が `Struct Node` を指す型 |
| `n[3];` | `type_array(…, 3)` | `n` の型（`is_array` 1、`array_size` 3。`st` はそのまま） |
| `struct Node *`（`p` の型） | `get_struct("Node")` → `type_struct` → `type_ptr_to` | `p` の型（`is_pointer` 1。`st` はそのまま） |

![n と p の宣言まで読んだあと: n の型と p の型が加わり、8.1.2 の図ができあがった](images/fig-8-10.svg)

これで、8.1.2 の図と同じものができあがった。`n` の型も `p` の型も `base_size` は 0 のままで、サイズは `st` の先の `Struct Node` の `size`（16）にだけある。

`p` は、`next_node` と同じく `struct Node` へのポインタだ。一方 `n` は、`struct Node` そのものを 3 つ並べて置く変数で、置くためには `struct Node` のサイズが要る。この違いが大事になるのは、構造体の定義より前で変数を宣言したときだ。次の 8.1.8 で見る。

## 8.1.8 構造体を値として置く ── 定義済みでなければならない

ポインタなら、指す先の構造体がまだ定義されていなくてもよい。ポインタそのもののサイズは中身によらず 8 バイトなので、配置を決めるときには困らないし、指す先のサイズは使うときに読めばよいからだ。

構造体そのもの（値）を置く場合は、そうはいかない。「値として置く」とは、ポインタを介さずに、構造体の中身がまるごとその場所を占める置き方のことだ。

```c
// 入力プログラム
struct Point { int x; int y; };                                                   // 16 バイト
struct Rect { char c; struct Point lt; struct Point rb; struct Rect *next_node; };   // メンバ: Rect の中に Point が 2 つ

struct Point origin;                            // グローバル変数: .bss に 16 バイト

int main() {
    struct Point p;                             // ローカル変数: スタックに 16 バイト
    struct Point a[3];                          // 配列の要素: スタックに 16 × 3 = 48 バイト
    struct Point *q = &p;                       // これはポインタ。値として置くのではない
    ...
}
```

`lt`、`rb`、`origin`、`p`、`a` は、どれも `struct Point` の中身をその場所に持つ。`q` だけはポインタなので、持っているのは 8 バイトのアドレスで、`struct Point` の中身ではない。

値として置くときは、メンバならオフセットを決めるとき、ローカル変数ならスタックの場所を確保するとき、グローバル変数なら `.zero N` を出すときに、**その場で** サイズが要る。上の例なら、`Rect` の `next_node` のオフセット（40）も、`a` が確保するスタックの大きさ（48）も、`struct Point` のサイズ 16 が分からないと決まらない。そこで、値として置く構造体は、定義済みでなければならない、という規則を設ける。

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

呼ぶのは、値として置く場所を決める 2 か所だ。1 つ目はメンバで、`define_struct` がメンバを並べるループの先頭で呼ぶ（8.1.6 のコードに 1 行足す）。

```c
/* tiny-c のソース（ast.c） ── define_struct のループ */
    for (Member *m = members; m; m = m->next) {
        require_defined(m->type);                   /* 追加: 値として置く構造体は定義済みであること */
        m->offset = offset;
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
| `struct Node { int val; struct Node next_node; };`（`*` の書き忘れ） | `next_node` を置く時点で、`Node` はまだ定義の途中 |
| `struct Node n;` が `struct Node { ... };` より前にある | `n` を宣言する時点で、`Node` はまだ定義されていない |

1 つ目は、そもそも成り立たない書き方だ。自分の中に自分を置くと、サイズが決まらない（自分のサイズを決めるのに、自分のサイズが要る）。`*` を付けてポインタにすれば書ける。

この規則がないと、まだ定義されていない構造体は `get_struct` が作った空の構造体（サイズ 0）のまま置かれ、間違ったコードを黙って出してしまう。

メンバのない構造体 `struct E { };` も、`define_struct` でエラーにする（C の規格でも書けない）。メンバがないと「定義済み」の印が立たないからでもある。

## 次へ

次の 8.2 節では、決めたオフセットを使って `s.x` と `p->x` のコードを生成する。

---

**次へ:** [8.2 メンバへのアクセス](02_member.md)
