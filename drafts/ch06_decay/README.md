# drafts/ch06_decay — 6.2.6.1（配列の decay）の書き直しの試作

第6章 6.2 節（`docs/jp/ch06/02_lvalue.md`）の 6.2.6.1「`IDENT` を値として読む（配列の decay も）」に、**なぜ `gen_expr` がアドレスだけ求めて終われるのか** の説明と図を足した試作。

第8章（`drafts/ch08_struct/`）では配列の話を詳しく扱わず、配列のメンバの decay は「6.2.6.1 と同じ」と触れるだけにする。そのため、理屈は第6章で図を使って説明しておく。

**本編にはまだ入れていない。** `docs/` は変更していない。

## ファイル

| ファイル | 内容 |
|----------|------|
| [02_lvalue.md](02_lvalue.md) | `docs/jp/ch06/02_lvalue.md` のコピー。変えたのは 6.2.6.1 の後半だけ（「なぜアドレスだけで終われるのか」の小見出しから下） |
| [images/fig-6-3.svg](images/fig-6-3.svg) | `int a[3]` のスタック上の配置。`&a` と `&a[0]` が同じアドレス（-16(%rbp)）であること、`a` の中身 12 バイトは `%rax` に入らないこと |
| [images/fig-6-4.svg](images/fig-6-4.svg) | `int *p = a;` の呼び出し木。`gen_expr(IDENT a)` が `gen_addr` だけで返り、そのアドレスが `p` に入る。本編の fig-6-1・fig-6-2 と同じ描き方 |
| [images/fig-6-5.svg](images/fig-6-5.svg) | `a[1]` の AST。`INDEX` が根で、`gen_expr` はここに対して呼ばれ、最後に load する。`lhs` の `IDENT a` はベースのアドレス `&a[0]` を渡すだけ、`rhs` の `INT_LIT 1` は添字の値 |
| [tools/gen_figs_ch06.py](tools/gen_figs_ch06.py) | 3 枚の図を作るスクリプト。fig-6-4 と fig-6-5 は `tools/diagrams/gen_trees.py` の描画関数を借りる |

## 確かめたこと

- 本文のアセンブリ（`int *p = a;`）は、`steps/ch06/src/` をビルドした `tinyc` の実際の出力と一致する（コメントは足した）。

## 本編に入れるとき

- `02_lvalue.md` の 6.2.6.1 の差分を `docs/jp/ch06/02_lvalue.md` に移す。ほかの部分はコピー元と同じ。
- 書き換えた範囲は、`<div style="background-color: …">` で囲み、始めと終わりに「【draft: ここから書き換え】」「【draft: ここまで】」の目印を入れてある（VS Code のプレビューでは黄色の背景になる。GitHub では `style` が外されて色は付かないが、目印は残る）。本編に移すときは、この `<div>` と目印の 2 行を外す。
- 図を `docs/images/diagrams/jp/` に移し、本文の参照を `images/fig-6-3.svg` から `../../images/diagrams/jp/fig-6-3.svg` に直す（fig-6-4、fig-6-5 も同じ）。
- 英語版（`docs/en/ch06/02_lvalue.md` と `docs/images/diagrams/en/`）は、翻訳の段階で作る。fig-6-4 と fig-6-5 は木構造図なので、本編に入れるなら定義を `tools/diagrams/gen_trees.py` に移して `jp` / `en` の両方を生成するのがよい。
