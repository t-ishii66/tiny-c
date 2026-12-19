# drafts/naming — 名前の書き方をそろえる試作（第3・5・7章）

本文に、コードに実在しない名前がコード書体で出てくる箇所を直す試作。決まりは次のとおりで、第6章への当てはめは `drafts/ch06_decay/` にある（`elem_size` の削除も含む）。

- コード書体（`` ` ` ``）で書くのは、コードに実在する識別子だけ。
- 式の中の量は言葉で書く（「要素サイズ」/ "element size"）。
- 本文のコードの抜粋の変数名は、実際のコードと同じにする。
- アセンブリの中の仮の値は `$N`、`-N(%rbp)`。ほかの仮の名前（`off_a` など）は、本文で定義してから使う。

**本編にはまだ入れていない。** `docs/` は変更していない。ソースの変更はない。

## ファイル

| ファイル | 直したところ |
|----------|-------------|
| [ch03/00_overview.md](ch03/00_overview.md) | 「第2章との差分」の表の `parser.y` の行と、節の構成の表の 3.1 の行。`var_decl`、`expr_stmt` を `parser.y` の規則名のように書いていたが、そういう規則はない（変数宣言も式文も `stmt` の選択肢）。実在する `stmt`、`assign`、`primary` と、言葉の「変数宣言」「式文」で書き直した |
| [ch05/03_frame.md](ch05/03_frame.md) | プロローグの図の `subq $aligned_frame_size, %rsp` を `subq $N, %rsp` に（`aligned_frame_size` という変数はない）。`gen_func` の抜粋の変数 `aligned` を、実際のコードと同じ `aligned_frame` に（`frame_size = 0` の例の `aligned = 0` も）。`var_decl` を「変数宣言」（コードを指すところは `NODE_VAR_DECL`）に（4 か所） |
| [ch05/05_build.md](ch05/05_build.md) | 「主な変更」の `subq $aligned_frame, %rsp` を `subq $N, %rsp` に、`var_decl` を「変数宣言（`NODE_VAR_DECL`）」に。`codegen.c` の完全形の `aligned` を `aligned_frame` に（2 行） |
| [ch07/02_backpatch.md](ch07/02_backpatch.md) | 7.2.1 の疑似コードの `aligned(frame_size)` を、実際の式 `(frame_size + 15) & ~15` に（`aligned` という関数はない） |

直さなかったもの: `-off(%rbp)`（`codegen.c` の変数 `off` そのもの）、`off_a` / `off_b`（3.2 節で定義してから使っている）、第1章の `ret_stmt`（bison の書き方を示す例の文法の中で、規則として定義している）、入力プログラムの中の名前。

## 本編に入れるとき

- 書き換えた範囲を `docs/jp/` の同じファイルに移す。範囲は `<div style="background-color: …">` と「【draft: ここから書き換え】」「【draft: ここまで】」の目印で囲んである。移すときは、この `<div>` と目印の 2 行を外す。
- 写した本文の画像やリンク（`../../images/…` など）は、試作の場所からはリンクが切れているが、本編に戻せば正しい。
- 英語版（`docs/en/`）は、翻訳の段階で直す。
