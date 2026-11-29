# 第7章 — 構造体とポインタ算術

## はじめに

第7章で **構造体** を導入する。あわせて、第6章で後回しにした **ポインタ算術**（`p + i`）にも正式に取り組む。この章が終わると、次のような連結リストが書ける。

```c
struct Node { int val; struct Node *next; };

int sum(struct Node *p) {
    int s = 0;
    while (p != 0) {
        s = s + p->val;
        p = p->next;
    }
    return s;
}

int main() {
    struct Node n[3];
    n[0].val = 1; n[0].next = &n[1];
    n[1].val = 2; n[1].next = &n[2];
    n[2].val = 3; n[2].next = 0;
    return sum(&n[0]);   // 6
}
```

新しく覚える構文は `struct`、`.`、`->` の 3 つだけである。ところが、これを動かすには「型にはサイズがある」「アドレスは 64 ビットで計算する」という 2 つのことを、第6章より一段ていねいに扱う必要がある。この章の本当のテーマは、そちらにある。

## ch06 との差分

| ファイル | 変更 |
|---------|------|
| `lexer.l` | `struct` キーワード、`->` と `.` の 2 記号を追加 |
| `parser.y` | 構造体の定義（配列のメンバも）、`struct S` / `struct S *` 型、構造体のローカル変数（初期化子なし）、後置演算子の規則 `postfix`（`a[i]`、`s.x`、`p->x`） |
| `ast.h` / `ast.c` | `Type` に構造体へのリンク `st` を追加、`Struct` / `Member` 構造体、メンバの配置を決める `define_struct`、`NODE_MEMBER` |
| `codegen.c` | `NODE_MEMBER` の `gen_addr` / `gen_expr`、**ポインタ算術**（`gen_ptr_arith` / `gen_ptr_diff`）、**ポインタの比較を 64 ビットに**、構造体を丸ごと読み書きする式はエラーにする |
| `main.c` / `Makefile` | 変更なし |

追加はおよそ 300 行、削除は 50 行。`codegen.c` の追加 152 行のうち、およそ 70 行がポインタ算術、20 行がポインタの比較で、残りが構造体である。

## まず動かしてみる

### 点

```c
struct Point { int x; int y; };

int main() {
    struct Point p;
    p.x = 3;
    p.y = 4;
    return p.x * p.x + p.y * p.y;   // 25
}
```

```bash
$ ./tinyc point.c > point.s && gcc -o point point.s && ./point; echo $?
25
```

構造体のローカル変数は、配列と同じく初期化子なしで宣言する（`struct Point p;`）。中身はメンバごとに代入する。

### 連結リスト

「はじめに」のコード。`sum` は `p->val` と `p->next` だけで書ける。

```bash
$ ./tinyc list.c > list.s && gcc -o list list.s && ./list; echo $?
6
```

### 構造体の中の構造体

```c
struct Point { int x; int y; };
struct Rect { struct Point lt; struct Point rb; char *name; };

struct Rect r;

int area(struct Rect *p) {
    return (p->rb.x - p->lt.x) * (p->rb.y - p->lt.y);
}

int main() {
    r.lt.x = 1; r.lt.y = 2;
    r.rb.x = 4; r.rb.y = 6;
    r.name = "box";
    printf("%s %d\n", r.name, area(&r));
    return 0;
}
```

```bash
$ ./tinyc rect.c > rect.s && gcc -o rect rect.s && ./rect
box 12
```

グローバル変数 `r` も構造体にできる。構造体は関数に値で渡せないので、`&r` でアドレスを渡し、受け取った側は `p->rb.x` のように `->` でたどる。

### 配列を持つ構造体

```c
struct Buf { char tag; int vals[3]; char name[5]; };

int sum(struct Buf *p) {
    int s = 0;
    int i = 0;
    while (i < 3) {
        s = s + p->vals[i];
        i = i + 1;
    }
    return s;
}

int main() {
    struct Buf a[2];
    a[1].vals[0] = 10;
    a[1].vals[1] = 20;
    *(a[1].vals + 2) = 30;
    a[1].name[0] = 'h';
    a[1].name[1] = 'i';
    a[1].name[2] = 0;
    printf("%s %d %d %d\n", a[1].name, sum(&a[1]), a[1].name - &a[1].tag, &a[1].tag - &a[0].tag);
    return 0;
}
```

```bash
$ ./tinyc buf.c > buf.s && gcc -o buf buf.s && ./buf
hi 60 16 24
```

メンバに配列も置ける。`p->vals[i]` で要素を読み、`a[1].name` は文字列として `printf` に渡せる。最後の 2 つの数は、`name` のオフセット（16）と構造体のサイズ（24）を、ポインタの引き算で確かめたものである（7.1.2）。

## この章で扱わないもの

構造体は、削れるところを大きく削っている。

| 扱わないもの | 代わりにどう書くか |
|--------------|--------------------|
| 構造体の代入 `a = b;` | メンバごとに代入する |
| 構造体の値渡し・戻り値 | ポインタを渡す（`f(&s)`） |
| 初期化子 `struct P p = {1, 2};` | 宣言してからメンバに代入する |
| `sizeof`、`union`、`typedef`、無名構造体 | なし |

どれも「構造体を丸ごと 1 つの値として扱う」機能か、構文を増やすだけの機能である。構造体を丸ごと読み書きしようとする式は、黙って間違ったコードを出さず、コンパイルエラーにする（7.2.6）。

## AST の新しい形

`sum` の `s = s + p->val;` は、次の AST になる。

```
EXPR_STMT
  ASSIGN
    IDENT s
    BINARY +
      IDENT s
      MEMBER .val
        UNARY *
          IDENT p
```

新しいノードは `MEMBER` だけである。`p->val` は `MEMBER .val` の下に `UNARY *` が立つ形、つまり `(*p).val` として表される。`->` 専用のノードはない（7.2.3）。

## 節の構成

| 節 | 内容 |
|--------|------|
| [7.1](01_layout.md) | 構造体の型とメモリ配置 — メンバのオフセット、アラインメント、`Type` の拡張 |
| [7.2](02_member.md) | メンバへのアクセス — `s.x` は「アドレス + オフセット」、`p->x` は `(*p).x` |
| [7.3](03_ptr_arith.md) | ポインタ算術 — 第6章の宿題、64 ビットのアドレス計算、`p - q`、ポインタの比較 |
| [7.4](04_build.md) | 全ファイルの差分、ビルドと実行、生成アセンブリを読む |

## 次へ

7.1 節（`01_layout.md`）では、構造体がメモリ上でどう並ぶかを見る。メンバは宣言の順に並ぶが、隙間なく詰まるとは限らない。

---

**次へ:** [7.1 構造体の型とメモリ配置](01_layout.md)
