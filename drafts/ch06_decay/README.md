# drafts/ch06_decay — 6.2.6.1（配列の decay）の書き直しの試作

第6章 6.2 節（`docs/jp/ch06/02_lvalue.md`）の 6.2.6.1「`IDENT` を値として読む（配列の decay も）」に、**なぜ `gen_expr` がアドレスだけ求めて終われるのか** の説明と図を足した試作。

答えの軸は「`gen_expr(IDENT a)` を呼ぶのは、いつも木の上の親のノードで、親がその値をアドレスとして使う」。これを `a[1]` でも見せるため、6.2.4.3 の `NODE_INDEX` は、ベースを常に `gen_expr(node->lhs)` で求める形に変えた（元は「配列名なら `gen_addr`、ポインタなら `gen_expr`」の場合分け）。こうすると、`a[1]` の `a` も decay の分岐を通り、親の `INDEX` がそのアドレスに足して自分の段で読む。第8章の `b.name[1]` は、この木の `IDENT a` が `MEMBER .name` に変わっただけになる。

第8章（`drafts/ch08_struct/`）では配列の話を詳しく扱わず、配列のメンバの decay は「6.2.6.1 と同じ」と触れるだけにする。そのため、理屈は第6章で図を使って説明しておく。

**本編にはまだ入れていない。** `docs/` は変更していない。

## ファイル

| ファイル | 内容 |
|----------|------|
| [02_lvalue.md](02_lvalue.md) | `docs/jp/ch06/02_lvalue.md` のコピー。変えたのは、6.2.3 の decay の定義の言い回し（「添字をつけずに使う」→「値として使う」）、6.2.4.3 のベースの求め方（コードと説明）、fig-6-1 の参照先、6.2.6.1 の冒頭の段落、コードの直後の decay の一文、後半（「なぜアドレスだけで終われるのか」の小見出しから下） |
| [images/fig-6-1.svg](images/fig-6-1.svg) | 本編の fig-6-1（`a[i] = …` の呼び出し経路）の差し替え。`case NODE_INDEX` の下が `gen_addr(IDENT a)` から `gen_expr(IDENT a)`（decay で `&a[0]`）に変わった |
| [images/fig-6-3.svg](images/fig-6-3.svg) | `int a[3]` のスタック上の配置。`&a` と `&a[0]` が同じアドレス（-16(%rbp)）であること、`a` の中身 12 バイトは `%rax` に入らないこと |
| [images/fig-6-4.svg](images/fig-6-4.svg) | `int *p = a;` の呼び出し木。`gen_expr(IDENT a)` が `gen_addr` だけで返り、そのアドレスが `p` に入る。本編の fig-6-1・fig-6-2 と同じ描き方 |
| [images/fig-6-5.svg](images/fig-6-5.svg) | `a[1]` の AST。`INDEX` が根で、`gen_expr` はここに対して呼ばれ、最後に load する。`lhs` の `IDENT a` は、`INDEX` が `gen_expr` で値を求め、decay で `&a[0]` が返る（読まない）。`rhs` の `INT_LIT 1` は添字の値 |
| [tools/gen_figs_ch06.py](tools/gen_figs_ch06.py) | 4 枚の図を作るスクリプト。fig-6-1、fig-6-4、fig-6-5 は `tools/diagrams/gen_trees.py` の描画関数を借りる |

## 確かめたこと

- 本文のアセンブリ（`int *p = a;` と `return a[1];`）は、`NODE_INDEX` を直した `steps/ch06/src/` の写しをビルドした `tinyc` の実際の出力と一致する（コメントは足した）。
- `NODE_INDEX` を `gen_expr(node->lhs)` の 1 行にしても、出るアセンブリは変わらない。配列名の `gen_expr` は `gen_addr` を呼んで返るだけなので、元の場合分けと同じ命令になる。確かめた範囲:
  - 第6章: `steps/ch06/src/` の写しを直したものと元のものとで、`test/cases/01_*.c`〜`06_*.c` と、ローカル・グローバルの `int` / `char` 配列、ポインタの添字を混ぜた入力の出力が一致
  - 第8章の試作（`drafts/ch08_struct/src/`、同じ変更を入れた）: `drafts/ch08_struct/tests/*.c` と `test/cases/*.c` の全部で、最適化あり・`--no-opt` の両方の出力が変更前と一致

## 本編に入れるとき

- `02_lvalue.md` の差分（6.2.3、6.2.4.3、fig-6-1 の参照、6.2.6.1）を `docs/jp/ch06/02_lvalue.md` に移す。ほかの部分はコピー元と同じ。
- **ソースも直す**: `steps/ch06/src/codegen.c` と `steps/ch07/src/codegen.c` の `gen_addr` の `NODE_INDEX` で、ベースの場合分け（`if (base->kind == NODE_IDENT) { … } else { … }`）を `gen_expr(node->lhs);` の 1 行にする。`drafts/ch08_struct/src/codegen.c` は直してある。第7章の本文に `NODE_INDEX` のコードを載せている箇所があれば、そこも合わせる。
- fig-6-1 は、本編では `tools/diagrams/gen_trees.py` の定義（`jp` / `en`）を、この試作の fig-6-1 と同じ形に直して作り直す。
- 書き換えた範囲は、`<div style="background-color: …">` で囲み、始めと終わりに「【draft: ここから書き換え】」「【draft: ここまで】」の目印を入れてある（VS Code のプレビューでは黄色の背景になる。GitHub では `style` が外されて色は付かないが、目印は残る）。本編に移すときは、この `<div>` と目印の 2 行を外す。
- 図を `docs/images/diagrams/jp/` に移し、本文の参照を `images/fig-6-3.svg` から `../../images/diagrams/jp/fig-6-3.svg` に直す（fig-6-1、fig-6-4、fig-6-5 も同じ）。
- 英語版（`docs/en/ch06/02_lvalue.md` と `docs/images/diagrams/en/`）は、翻訳の段階で作る。fig-6-4 と fig-6-5 は木構造図なので、本編に入れるなら定義を `tools/diagrams/gen_trees.py` に移して `jp` / `en` の両方を生成するのがよい。
