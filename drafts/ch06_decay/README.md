# drafts/ch06_decay — 第6章の試作（配列の decay の説明と、要素サイズの書き方）

第6章の本文とソースの試作。目的は 2 つある。

1. **6.2.6.1（配列の decay）の書き直し**: **なぜ `gen_expr` がアドレスだけ求めて終われるのか** の説明と図を足す。答えの軸は「`gen_expr(IDENT a)` を呼ぶのは、いつも木の上の親のノードで、親がその値をアドレスとして使う」。これを `a[1]` でも見せるため、6.2.4.3 の `NODE_INDEX` は、ベースを常に `gen_expr(node->lhs)` で求める形に変えた（元は「配列名なら `gen_addr`、ポインタなら `gen_expr`」の場合分け）。こうすると、`a[1]` の `a` も decay の分岐を通り、親の `INDEX` がそのアドレスに足して自分の段で読む。第8章の `b.name[1]` は、この木の `IDENT a` が `MEMBER .name` に変わっただけになる。第8章（`drafts/ch08_struct/`）では配列の話を詳しく扱わず、配列のメンバの decay は「6.2.6.1 と同じ」と触れるだけにする。
2. **使われていない `elem_size` の削除**: 第6章・第7章の `ast.c` には `elem_size(t)`（`return t->base_size;` だけの関数）があるが、どこからも呼ばれていない。codegen は `t->base_size` を直接読む。本文では `elem_size` が関数名にも式の中の量の名前にも出てきて、紛らわしい。そこで第6章・第7章から関数を消し、本文の式は「要素サイズ」と言葉で書く（英語版では "element size"）。`elem_size` は、構造体で本当に必要になる第8章で、新しい関数として足す（`drafts/ch08_struct/` の 8.1.6）。

名前の書き方の決まり（全章に当てはめる）:

- コード書体（`` ` ` ``）で書くのは、コードに実在する識別子だけ。
- 式の中の量は言葉で書く（「要素サイズ」/ "element size"）。それが `t->base_size` であることは、本文で 1 度言う。
- 本文のコードの抜粋の変数名は、実際のコードと同じにする。
- アセンブリの中の仮の値は `$N`、`-N(%rbp)`。ほかの仮の名前（`off_a` など）は、本文で定義してから使う。

第3・5・7章への当てはめは、別の試作 `drafts/naming/` にある。

**本編にはまだ入れていない。** `docs/` と `steps/` は変更していない。

## ファイル

| ファイル | 内容 |
|----------|------|
| [01_types.md](01_types.md) | `docs/jp/ch06/01_types.md` のコピー。変えたのは、6.1.1 のヘルパー関数の一覧（`elem_size(t)` を消し、要素サイズは `t->base_size` を読むと書いた）と、6.1.5 の `var_decl(name="x", …)` という書き方（実在する `new_var_decl`、`NODE_VAR_DECL` と、そのフィールド `name`、`type`、`expr` で書き直した） |
| [02_lvalue.md](02_lvalue.md) | `docs/jp/ch06/02_lvalue.md` のコピー。変えたのは、6.2.3 の decay の定義の言い回し（「添字をつけずに使う」→「値として使う」）と表の `a[i]` の行（`elem_size` → 要素サイズ）、6.2.4.1 の表の `int *p` の行（`&p` で、指す先ではない）、6.2.4.2 の冒頭（`&p` から 1 回 load すると `*p` のアドレス）、6.2.4.3 のベースの求め方（コードと説明。式の `elem_size` も要素サイズに）、6.2.4.3 の後半（`*(p + i)` は「コンパイルエラーにする」とだけ書き、呼び出し経路の図（本編の fig-6-2）は外した。なぜエラーにするのか（`addl` で壊れる 2 つの理由）は 8.3.1 に任せた。「C 標準との対比」の具体値の例は 6.2.4.3 の本文に移した）、fig-6-1 の参照先、6.2.6.1 の前半（何をする case かを先に言い、decay で返すアドレスが `&a[0]` と同じことを配置の図で示した）、後半（「なぜアドレスだけで終われるのか」の小見出しから下） |
| [04_build.md](04_build.md) | `docs/jp/ch06/04_build.md` のコピー。変えたのは、6.4.3 の `ast.h` の抜粋（`int elem_size(Type *t);` を消した。コメントの `var_decl` を `new_var_decl` に） |
| [steps/ch06/](steps/ch06/) | `steps/ch06/`（`Makefile` と `src/`）のコピー。`codegen.c` の `gen_addr` の `NODE_INDEX` を `gen_expr(node->lhs);` の 1 行にし、`ast.c` / `ast.h` から `elem_size` を消した。コメントの `elem_size` も "element size" に |
| [steps/ch07/](steps/ch07/) | `steps/ch07/` の同じコピーに、同じ変更を入れたもの。第7章の本文は `NODE_INDEX` のコードも `elem_size` も載せていないので、本文の変更はない。第8章の試作は、この第7章を土台にする |
| [images/fig-6-1.svg](images/fig-6-1.svg) | 本編の fig-6-1（`a[i] = …` の呼び出し経路）の差し替え。`case NODE_INDEX` の下が `gen_addr(IDENT a)` から `gen_expr(IDENT a)`（decay で `&a[0]`）に変わった |
| [images/fig-6-2.svg](images/fig-6-2.svg) | `int a[3]` のスタック上の配置。`&a` と `&a[0]` が同じアドレス（-16(%rbp)）であること、`a` の中身 12 バイトは `%rax` に入らないこと。6.2.6.1 の前半、decay の段落の後ろに置く |
| [images/fig-6-3.svg](images/fig-6-3.svg) | `return a[1];` の木で、親の `INDEX` が `gen_expr(IDENT a)` を呼んで `&a[0]` を受け取り、アドレスとして使うところ。6.2.6.1 の「なぜアドレスだけで終われるのか」の冒頭に置く |
| [tools/gen_figs_ch06.py](tools/gen_figs_ch06.py) | 3 枚の図を作るスクリプト。fig-6-1 は `tools/diagrams/gen_trees.py` の描画関数を借りる |

## 確かめたこと

- 本文のアセンブリ（`return a[1];`）は、`steps/ch06/` の試作をビルドした `tinyc` の実際の出力と一致する（コメントは足した）。
- 試作の `steps/ch06/` と `steps/ch07/` は警告なしでビルドでき、出るアセンブリは本編の `steps/` と変わらない。配列名の `gen_expr` は `gen_addr` を呼んで返るだけなので、元の場合分けと同じ命令になる。`elem_size` はどこからも呼ばれていなかった。比べた範囲（151 回のコンパイルで、出力・終了コード・エラーメッセージがすべて一致）:
  - 第6章: `test/cases/01_*.c`〜`06_*.c` と `drafts/ch08_struct/tests/*.c`
  - 第7章: `test/cases/01_*.c`〜`07_*.c` と `drafts/ch08_struct/tests/*.c`、最適化あり・`--no-opt` の両方

## 本編に入れるとき

- `01_types.md`、`02_lvalue.md`、`04_build.md` の書き換えた範囲を、`docs/jp/ch06/` の同じファイルに移す。ほかの部分はコピー元と同じ。
- `steps/ch06/src/` と `steps/ch07/src/` を、この試作の同じディレクトリで置き換える（`Makefile` は変えていない）。
- fig-6-1 は、本編では `tools/diagrams/gen_trees.py` の定義（`jp` / `en`）を、この試作の fig-6-1 と同じ形に直して作り直す。
- 本編の fig-6-2（`*(p + i) = …` の呼び出し経路）は使わなくなる。`tools/diagrams/gen_trees.py` からその定義を消し、`docs/images/diagrams/jp/fig-6-2.svg` と `en/fig-6-2.svg` を、この試作の fig-6-2（`int a[3]` の配置）で置き換える。fig-6-3 は本編にない番号なので、新しく足す。図の番号は、本文に出てくる順にしてある。
- 書き換えた範囲は、`<div style="background-color: …">` で囲み、始めと終わりに「【draft: ここから書き換え】」「【draft: ここまで】」の目印を入れてある（VS Code のプレビューでは黄色の背景になる。GitHub では `style` が外されて色は付かないが、目印は残る）。本編に移すときは、この `<div>` と目印の 2 行を外す。
- 図を `docs/images/diagrams/jp/` に移し、本文の参照を `images/fig-6-2.svg` から `../../images/diagrams/jp/fig-6-2.svg` に直す（fig-6-1、fig-6-3 も同じ）。写した本文のほかの画像（`../../images/…`）は、試作の場所からはリンクが切れているが、本編に戻せば正しい。
- 英語版（`docs/en/ch06/` と `docs/images/diagrams/en/`）は、翻訳の段階で作る。式の中の要素サイズは "element size" と訳す。fig-6-2 と fig-6-3 は手描きの SVG なので、文言を `t(ja, en)` で切り替えられるようにする。
- 第8章の試作の差分の行数（`drafts/ch08_struct/README.md` と 8.4 節）は、この試作の第7章を土台に数えてある。本編で第7章を置き換えれば、そのまま正しい。
