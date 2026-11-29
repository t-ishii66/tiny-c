# PTR_ARITH_PLAN — ポインタ算術（`p + i`）を第6章ではエラーにする計画

`PROBLEMS.md` の先頭の問題「ポインタと整数の `+` / `-` が 32 ビット演算で、アドレスの上位 32 ビットが消える」への対応をまとめた。**本文もソースもまだ変更していない。** ここに書いたソースの差分は、作業用のコピーに当てて動作を確かめたものである。

## 1. 方針

- **第6章・第7章では、ポインタ算術をコンパイルエラーにする**。`+` / `-` の片側がポインタか配列なら、`pointer arithmetic is not supported (use a[i])` と出して止める。要素へのアクセスは、今でも正しく動く `a[i]` / `p[i]` で書く。`for` や `&&` と同じ「意図的に削った機能」として扱う。
- **本文は最小限の修正にする**。今の本文は「`+` はバイト単位の加算になる」と書いているが、これは事実と違う（実際はアドレスが壊れて落ちる）。そこを「アドレスには使えないのでエラーにする」に直す。
- **ポインタ算術には第8章で正式に取り組む**。構造体と一緒に「型のサイズとアドレス計算」として扱う（7 節）。

以前の案（第6章でポインタ算術を実装する）は破棄した。その案の検証済みコードは、コミット `ed821d1` の `PTR_ARITH_PLAN.md` に残っている。

## 2. 作業量の見積もり: 約 2 時間

| 作業 | 対象 | 規模 | 目安 |
|------|------|------|------|
| ソース修正 | `steps/ch06/src/codegen.c`、`steps/ch07/src/codegen.c` | 各 +11 行、削除 0 行。両章とも同じ差分 | 15 分 |
| テスト | `test/test.sh` に `// error:` の対応を追加、`test/cases/06_ptr_arith_error.c`（新規） | +18 行、新規 1 ファイル | 20 分 |
| 本文（日本語） | `docs/jp/ch06/02_lvalue.md` の 3 か所、`docs/jp/ch06/00_overview.md` の 1 か所、`docs/jp/ch06/04_build.md` の 1 か所 | 段落の書き換え | 45 分 |
| 図 6-2 | `tools/diagrams/gen_trees.py` の定義を直して、日本語版・英語版を作り直す | 定義 5 行ほど | 10 分 |
| 機能一覧 | `README-jp.md`、`CLAUDE.md` の「意図的に除外」 | 各 1 行 | 5 分 |
| 確認 | Docker（x86-64 Linux）で `make test`、`check-github-render` | — | 20 分 |
| 英語版 | `docs/en/`、`README.md` | 翻訳パス（`doc-translator-ja-en`）に任せる | 待つだけ |

第7章の本文と `optimize.c` は変えない（4.3 節）。

## 3. いまの挙動

### 3.1 何が起きているか

`gen_expr` の `case NODE_BINARY` は、ch02 で書いた `int` 同士の `addl` / `subl` のままで、オペランドの型を見ていない。`*(p + 1)` をコンパイルすると、次のようになる。

```asm
  movl $1, %eax
  pushq %rax
  leaq -24(%rbp), %rax
  movq (%rax), %rax       # %rax = p（8 バイトのアドレス）
  popq %rcx
  addl %ecx, %eax         # 下位 32 ビットで足し、結果を %rax にゼロ拡張して書く
                          # → p の上位 32 ビット（0x00007ffd など）が消える
  movl (%rax), %eax       # 上位が消えたアドレスを読む
```

`addl` は「下位 32 ビットだけ計算して、上位はそのまま残す」のではない。x86-64 では、32 ビットレジスタ（`%eax`）に書くと、64 ビットレジスタ（`%rax`）の上位 32 ビットが必ず 0 になる（本文の 2.2.9 と 5.4.6 で説明済みの規則）。8 ビット・16 ビットのレジスタに書いたときは上位が残るので、32 ビットだけの動きである。

```
実行前   %rax = 0x00007ffd_e8a01230   (p)
         %rcx = 0x00000000_00000001   (1)
addl 後  %rax = 0x00000000_e8a01231   ← 上位の 0x00007ffd が消える
```

壊れ方は 2 つある。

1. **アドレスの上位 32 ビットが消える**（上のとおり）。`p + 0` でも落ちる。
2. **要素サイズを掛けていない**。`int *p` の `p + 1` は 4 バイト先を指すべきだが、1 しか足さない。

### 3.2 正しく動くもの・動かないもの

要素サイズは、`[]` 構文が知っているわけではない。宣言のときに `Type.base_size` に記録した値を、`gen_addr` の `case NODE_INDEX` が `expr_type` で読んでいる。`case NODE_BINARY` は読んでいない。違いは「配列かポインタか」ではなく、「`[]` で書くか `+` で書くか」である。

Docker（`gcc:13`、`linux/amd64`）で、今の ch06 を動かした結果:

| 書き方 | 今の挙動 | 結果 |
|--------|----------|------|
| `a[i]`、`p[i]` | 正しい（`movslq` → `imulq` → `addq`） | 期待どおり |
| `*(p + 1)` | 壊れる | Segmentation fault（終了コード 139） |
| `*(a + 1)`（配列に `+`） | 壊れる | Segmentation fault（終了コード 139） |
| `p - q` | 黙ってコンパイルする | 意味のない値 |

## 4. ソースコードの変更

### 4.1 `codegen.c`（ch06・ch07 共通）

ch06 と ch07 の `codegen.c` に、**同じ差分**を当てる。追加 11 行（空行を除く）、削除 0 行。下は ch06 の差分（ch07 では hunk の位置が `@@ -142,6 +142,11 @@` と `@@ -336,6 +341,13 @@` になる）。

```diff
@@ -108,6 +108,11 @@
 static void gen_expr(Node *node);
 static void gen_addr(Node *node);
 static void gen_stmt(Node *node);
+
+/* Pointers and arrays both act as an address. */
+static int is_addr_type(Type *t) {
+    return t && (t->is_pointer || t->is_array);
+}
 
 /* Type of an expression — needed for choosing load size and array decay.
    We track variable types in symbol tables; for derived expressions we
@@ -302,6 +307,13 @@
         return;
     }
     case NODE_BINARY:
+        /* Pointer arithmetic (p + i, p - q, ...) is left to chapter 8.
+           addl/subl are 32-bit and would cut off the upper half of an address. */
+        if ((node->op == '+' || node->op == '-') &&
+            (is_addr_type(expr_type(node->lhs)) || is_addr_type(expr_type(node->rhs)))) {
+            fprintf(stderr, "pointer arithmetic is not supported (use a[i])\n");
+            exit(1);
+        }
         gen_expr(node->rhs);
         emit_push();
         gen_expr(node->lhs);
```

- `p + i`、`i + p`、`p - i`、`p - q`、配列の `a + i` を、すべて止める。
- `int *p = a;`（`+` を使わない配列の decay）、`a[i]` / `p[i]`、`int` 同士の `+` / `-` は、今までどおり動く。
- `*(p + i) = x;` のような代入の左辺も止まる。`gen_addr` の `case NODE_UNARY '*'` が `gen_expr(p + i)` を呼ぶので、同じ `case NODE_BINARY` を通る。

### 4.2 `test/test.sh` ── エラーを確かめるテストに対応する

今の `test.sh` は「`tinyc` がコンパイルに成功すること」が前提で、「エラーになること」を確かめるテストを書けない。ケースの先頭に `// error: <メッセージ>` と書いたら、「`tinyc` が失敗し、stderr にそのメッセージが含まれること」を確かめるようにする。追加 18 行。

```diff
@@ (ファイル先頭のコメント)
 #   3. Compare exit code against `// expect: N` and stdout against `// output: TEXT`
+#
+# A case with `// error: MESSAGE` must instead fail to compile, printing MESSAGE.
@@
     expect_code=""
     expect_out=""
+    expect_err=""
     while IFS= read -r line; do
         case "$line" in
             "// expect: "*) expect_code="${line#// expect: }" ;;
             "// output: "*) expect_out="${line#// output: }" ;;
+            "// error: "*)  expect_err="${line#// error: }" ;;
         esac
     done < "$src"
 
+    # Error case: tinyc must fail and print the expected message.
+    if [ -n "$expect_err" ]; then
+        if "$TINYC" "$src" > /dev/null 2> "$TMP/$name.err"; then
+            printf "FAIL %-20s (tinyc should have failed)\n" "$name"
+            fail=$((fail+1))
+            fails+=("$name")
+        elif grep -qF -- "$expect_err" "$TMP/$name.err"; then
+            printf "PASS %-20s (error as expected)\n" "$name"
+            pass=$((pass+1))
+        else
+            printf "FAIL %-20s (wrong error: %s)\n" "$name" "$(cat "$TMP/$name.err")"
+            fail=$((fail+1))
+            fails+=("$name")
+        fi
+        continue
+    fi
+
     # Step 1: compile to asm. tinyc must succeed.
```

エラーのケースは実行しないので、Mac（arm64）でも SKIP にならず PASS / FAIL が出る。

### 4.3 `test/cases/06_ptr_arith_error.c`（新規）

```c
// error: pointer arithmetic is not supported
int main() {
    int a[3];
    int *p = a;
    a[1] = 7;
    return *(p + 1);
}
```

`make test` は ch07 のコンパイラ（最適化あり）で走るので、4.4 の例外に当たる `p + 0` はテストに使わない。

### 4.4 既知の例外: ch07 の最適化ありでは `p + 0` が通る

ch07 の代数的単純化（`x + 0 → x`、`0 + x → x`、`x - 0 → x`）は codegen より前に走るので、`p + 0` は codegen に届く前に `p` に置き換わり、エラーにならない。出力は `p` そのものなので、結果は正しい。`--no-opt` ではエラーになる。

害はないので、このままにする。`optimize.c` に型を見せてまで止める理由はない。

### 4.5 確かめたこと

作業用のコピー（`steps/ch06`、`steps/ch07`、`test/` を複製して 4.1〜4.3 を当てたもの）で確認した。

- **警告なしでビルドできる**（`-Wall`）。
- **既存のテストケースは、出力アセンブリが 1 行も変わらない**。`test/cases/01_*`〜`06_*` は ch06 で、全ケースは ch07 で（最適化あり・`--no-opt` の両方）、修正前後の `.s` を比べた。
- **止まるもの**: `*(p + 1)`、`*(1 + p)`、`*(p - 1)`、`p - q`、`*(a + 1)`、`*(s + 1)`（`char *s`）は、ch06・ch07（最適化あり・なし）のすべてでエラーになった。`p + 0` だけは ch07 の最適化ありで通った（4.4）。
- **通るもの**: `p[1] = 7; a[2] = 1; return a[1] + p[2] + s[1] - 98;` は ch06・ch07 ともコンパイルでき、Docker で期待値 8 を返した。
- **`test.sh`**: `06_ptr_arith_error.c` は `PASS (error as expected)` になった。わざと「エラーになるはずなのにコンパイルできる」ケースを置くと、`FAIL (tinyc should have failed)` になった。

## 5. 本文の変更（元の文章と改良案）

全体の方針は 3 つ。

- **問題の説明は 1 か所にまとめる**。「なぜ `addl` ではだめか」は 5.2（6.2.4.3 に至る経路）だけで説明し、ほかの箇所はそこを指す。
- **すでにある説明につなぐ**。32 ビットレジスタに書くと上位 32 ビットが 0 になる規則は、2.2.9 と 5.4.6 で説明済みである。5.4.6 を指して「`int` のときは便利だった規則が、アドレスでは裏目に出る」とする。第8章への伏線にもなる。
- **「第8章で扱う」と書く箇所は 2 つに絞る**（5.2 と 5.4）。第8章がまだないうちに本文を直すなら、この 2 か所を「この教材では扱わない」に読み替える。

| 節 | ファイル | 場所 | 変更の大きさ |
|----|----------|------|--------------|
| 5.1 | `ch06/02_lvalue.md` | 6.2.4.3 冒頭の箇条書き（169 行目） | 1 行 |
| 5.2 | `ch06/02_lvalue.md` | 6.2.4.3 に至る経路（214 行目） | 1 段落を差し替え（コード片つき） |
| 5.3 | `ch06/02_lvalue.md` | 図 6-2（212 行目の画像） | 図の下半分 |
| 5.4 | `ch06/02_lvalue.md` | C 標準との対比（216〜220 行目） | 1 段落を差し替え、「読者への課題」を削除 |
| 5.5 | `ch06/00_overview.md` | strlen の例のあと（131 行目） | 1 文を差し替え |
| 5.6 | `ch06/04_build.md` | 6.4.8 ここまでで作ったもの（368 行目） | 1 行 |
| 5.7 | `README-jp.md`、`CLAUDE.md` | 意図的に除外した機能 | 各 1 行 |

---

### 5.1 6.2.4.3 冒頭の箇条書き（`ch06/02_lvalue.md` 169 行目）

**元の文章**:

> - `*(p + i)` → `NODE_UNARY * → NODE_BINARY +` → **6.2.4.3 には来ない**（後述）

**改良案**:

> - `*(p + i)` → `NODE_UNARY * → NODE_BINARY +` → **6.2.4.3 には来ない**。tiny-c ではコンパイルエラーになる（後述）

**ねらい**: 経路が違うことは今後も変わらないので残す。「来ない」のあとどうなるかを、先に一言だけ言っておく。

---

### 5.2 6.2.4.3 に至る経路（`ch06/02_lvalue.md` 214 行目）

見出しと、図 6-1 / 6-2 までの段落（202〜212 行目）はそのまま残す。差し替えるのは図のあとの段落。

**元の文章**:

> 決定的な違いは **`NODE_BINARY '+'` の codegen** にある（`steps/ch06/src/codegen.c` の `case NODE_BINARY` 内）── tiny-c はここで型を見ずに `addl` を出すだけ。だから `*(p+i)` は「p のバイト + i」になり、要素サイズで進まない。一方 `a[i]` は `NODE_INDEX` 経由でこの 6.2.4.3 に来るので、ちゃんと `imulq $elem_size` でスケーリングされる。

**改良案**:

> 違いは、`*(p+i)` が **`NODE_BINARY '+'` の codegen** を通ることにある（`steps/ch06/src/codegen.c` の `case NODE_BINARY`）。ここは ch02 で書いた、`int` 同士を `addl` で足すコードである。これをアドレスに使うと、2 つの点で壊れる。
>
> 1. **アドレスの上位 32 ビットが消える**。`addl %ecx, %eax` は下位 32 ビットで足し、結果を `%rax` にゼロ拡張して書く（5.4.6 の規則）。`int` を扱うあいだは便利だったこの規則が、64 ビットのアドレスでは裏目に出る。`p = 0x00007ffd_e8a01230` に 1 を足すと `0x00000000_e8a01231` になり、まったく別の場所を指してしまう。
> 2. **要素サイズを掛けていない**。`int *p` なら `p + 1` は 4 バイト先を指すべきだが、`addl` は 1 しか足さない。
>
> どちらも、`a[i]` の `NODE_INDEX` と同じこと（`movslq` で 64 ビットに広げ、`imulq` で要素サイズを掛け、`addq` で足す）を `+` でもやれば直る。ただ、第6章ではそこまでやらず、`+` / `-` の片側がポインタか配列なら **コンパイルエラー** にする。
>
> ```c
> /* gen_expr の switch 内 ── ポインタの + / - はエラーにする */
> case NODE_BINARY:
>     if ((op が '+' か '-') && (lhs か rhs がポインタ・配列)) {
>         fprintf(stderr, "pointer arithmetic is not supported (use a[i])\n");
>         exit(1);
>     }
>     ...                     /* int 同士は ch02 からの addl / subl のまま */
> ```
>
> 黙って壊れたアドレスを作るより、コンパイルの時点で止めたほうがよい。要素へのアクセスは `a[i]` / `p[i]` で書けば足りる。ポインタ算術は第8章で、構造体と一緒にあらためて扱う。

**ねらい**: 元の文章の「p のバイト + i」は、1 バイトずれるだけに読める。実際は上位 32 ビットが消えて落ちるので、そこを正確に書いたうえで、エラーにする理由につなぐ。

---

### 5.3 図 6-2（`ch06/02_lvalue.md` 212 行目の画像）

**元の図**（`gen_expr(NODE_ASSIGN)` から下）:

```
gen_expr(NODE_ASSIGN)                入口
├─ gen_addr(node->lhs)               lhs = NODE_UNARY '*'
│  └─ case NODE_UNARY '*'            6.2.4.2 に到達（6.2.4.3 ではない！）
│     └─ gen_expr(operand)           operand = NODE_BINARY '+'
│        └─ case NODE_BINARY         6.2.4.3 にも 6.2.4.2 にも入らず、ただの addl
│           ├─ gen_expr(rhs = i)
│           ├─ gen_expr(lhs = p)
│           └─ addl %ecx, %eax       スケーリングなし！
└─ … store
```

**改良案**:

```
gen_expr(NODE_ASSIGN)                入口
└─ gen_addr(node->lhs)               lhs = NODE_UNARY '*'
   └─ case NODE_UNARY '*'            6.2.4.2 に到達（6.2.4.3 ではない！）
      └─ gen_expr(operand)           operand = NODE_BINARY '+'
         └─ case NODE_BINARY         片側がポインタ
            └─ コンパイルエラー       ポインタ算術は第8章で扱う
```

コンパイルはそこで止まるので、`… store` の枝は消す。

**作り方**: `tools/diagrams/gen_trees.py` の 310 行目からの `fig-6-2.svg` の定義を、次のように変える。そのあと `python3 tools/diagrams/gen_trees.py jp` と `en` を実行する。`PLAN.md` の図一覧にある ASCII 版（図 6-2）も、そろえるなら同じ形に直す。

```python
# 6-2: call path for *(p + i) = ...
compose('fig-6-2.svg', [outline_panel(
    N('gen_stmt(EXPR_STMT)', children=[
        N('gen_expr(NODE_ASSIGN)', 'op', note=t('入口', 'entry'), children=[
            N('gen_addr(node->lhs)', note="lhs = NODE_UNARY '*'", children=[
                N("case NODE_UNARY '*'", note=t('6.2.4.2 に到達（6.2.4.3 ではない！）', 'reaches 6.2.4.2 (not 6.2.4.3!)'), children=[
                    N('gen_expr(operand)', note="operand = NODE_BINARY '+'", children=[
                        N('case NODE_BINARY', note=t('片側がポインタ', 'one side is a pointer'), children=[
                            N('error: pointer arithmetic', 'hot', note=t('ポインタ算術は第8章で扱う', 'pointer arithmetic comes in chapter 8')),
                        ]),
                    ]),
                ]),
            ]),
        ]),
    ]), note_x=360)])
```

---

### 5.4 C 標準との対比（`ch06/02_lvalue.md` 216〜220 行目）

**元の文章**:

> C 標準では `+` のポインタ算術が型に応じてスケーリングするので、`a[i] ≡ *(a + i) ≡ *(p + i)` が成立する。tiny-c は `NODE_INDEX`（`[]` 構文）でしかスケーリングを実装していないので、`*(a + i)` や `*(p + i)` のように `+` を経由する書き方はバイト単位の加算になり標準と挙動が違う。要素アクセスは `a[i]` / `p[i]` 構文を使うこと。
>
> > **読者への課題**: `+` のスケーリングを実装するなら、`case NODE_BINARY '+'` で lhs / rhs の型を見てポインタ側に応じて `imulq $base_size` を挟むだけ。

**改良案**:

> C 標準では `+` のポインタ算術が型に応じてスケーリングするので、`a[i] ≡ *(a + i) ≡ *(p + i)` が成立する。第6章の tiny-c が対応するのは左端の `a[i]`（`[]` 構文）だけで、`+` を使う `*(a + i)` や `*(p + i)` はコンパイルエラーになる。ポインタ同士の差 `p - q` も同じくエラーになる。第8章では `+` / `-` にも要素サイズを使うようにして、右の 2 つも成り立たせる。

**ねらい**: 元の文章の「バイト単位の加算になり」を、実際の挙動（エラー）に直す。元の「読者への課題」は消す。ポインタ算術は第8章で本文として正式に扱うので、課題として読者に残す理由がない。`expr_type` も直す必要がある、という実装上の注意は第8章の本文で書く（7 節）。

---

### 5.5 第6章の表紙、strlen の例のあと（`ch06/00_overview.md` 131 行目）

**元の文章**:

> `s[n]` は char 単位で 1 バイトずつ読み出す（ポインタ算術が型に依存することを内部でちゃんと処理している）。

**改良案**:

> `s[n]` は char 単位で 1 バイトずつ読み出す。`s` の型が `char *` なので、添字 `n` に掛ける要素サイズが 1 になる（`int *` なら 4）。ただし、これは `[]` で書いたときの話で、`*(s + n)` と書くとコンパイルエラーになる（6.2.4.3）。

**ねらい**: 元の文章の「ポインタ算術が型に依存することを内部でちゃんと処理している」は、`+` で書いても動くと読める。`[]` に限った話だとはっきりさせる。

---

### 5.6 6.4.8 ここまでで作ったもの（`ch06/04_build.md` 368 行目）

**元の文章**:

> - ポインタ操作（`&` `*` `[]`）

**改良案**:

> - ポインタ操作（`&` `*` `[]`。`+` / `-` によるポインタ算術はエラーにする）

**ねらい**: 第6章の到達点の一覧で、できないことを一言添える。省いてもよい。

---

### 5.7 意図的に除外した機能（`README-jp.md` 94 行目、`CLAUDE.md` 101 行目からの一覧）

**元の文章**（`README-jp.md`）:

> 意図的に除外した機能: `for`, `switch`, `&&`, `||`, 構造体, float, プリプロセッサ, etc.

**改良案**:

> 意図的に除外した機能: `for`, `switch`, `&&`, `||`, 構造体, ポインタ算術（`p + i`。`a[i]` で書く）, float, プリプロセッサ, etc.

**`CLAUDE.md`**: 「非対応（意図的に除外）」の箇条に、次の 1 行を足す。

> - ポインタ算術（`p + i`、`p - q` など。添字 `a[i]` で代替。第8章で扱う予定）

**ねらい**: 第8章で構造体と一緒に入れたら、この 2 か所から「構造体」「ポインタ算術」をまとめて外す。

---

### 5.8 変えなくてよいところ

- `docs/jp/ch06/02_lvalue.md` 202〜212 行目（6.2.4.3 に至る経路の見出し、図 6-1 / 6-2 の前置き）── 経路の説明は今後も正しい。
- `docs/jp/ch06/02_lvalue.md` 194 行目「lhs も **配列名でもポインタでもよい**。`Type` 構造体（`ast.h`）の `base_size` フィールドが…」── `[]` の説明として正しい。
- 2.2.9 と 5.4.6 のゼロ拡張の説明 ── 正しい。第6章からは指すだけにする。
- `addl` が出てくる第2〜5章・第7章の箇所 ── どれも `int` 同士の足し算の説明で、ポインタは関係しない。
- `docs/jp/ch07/` ── 7.5.1 は ch06 からの差分（バックパッチとスコープ）だけを載せているので、ch06 のエラー判定はそのまま引き継がれる。4.4 の `p + 0` の例外は、本文に書くほどのことではない。
- 本文のサンプルとテストケース ── `+` / `-` でポインタを扱っている箇所はない（`int` 同士の計算だけ）。エラーにしても壊れるものはない。

### 5.9 英語版

`docs/en/ch06/02_lvalue.md`、`docs/en/ch06/00_overview.md`、`docs/en/ch06/04_build.md`、`README.md` は、日本語版を直したあと翻訳パスで更新する。図 6-2 の英語版は、5.3 の `gen_trees.py en` でできる。

## 6. あわせて直すもの

- **`PROBLEMS.md` の先頭の項目**: 直し方の案が「`+` / `-` を 64 ビット化してスケーリングする」になっているので、この計画（第6章ではエラー、第8章で実装）に合わせて書き換える。チェックリストの「`test/cases/06_*.c` に `*(p + 1)` / `*(a + 2)` / `p - 1` のテストを追加する」も、`06_ptr_arith_error.c` に置き換える。

## 7. 第8章へ引き継ぐこと

第8章（構造体）でポインタ算術を実装するときに、以前の案で分かったことを残しておく。コードは `ed821d1` の `PTR_ARITH_PLAN.md` にあり、x86-64 Linux で動作を確かめてある。

- **実装は `NODE_INDEX` の写し**。`case NODE_BINARY` のエラーを、`movslq` → `imulq $base_size` → `addq`（`-` なら `subq`）に置き換える。片側がポインタなら、左右どちらでもよい（`p + i` と `i + p`）。
- **`expr_type` も直す**。`NODE_BINARY` が常に `int` を返すままだと、`*(s + 1)`（`char *s`）が 4 バイト読みになる。`p ± i` はポインタ型、`p - q` は `int` を返す。`p - q` の判定を `p - i` より先に置かないと、`(p - q) * 10` が壊れる。
- **`p - q` はバイト差 ÷ 要素サイズ**。`subq` → `cqto` → `idivq`。`sarq` でなく `idivq` にするのは、構造体のサイズ（12、20 など）が 2 のべき乗とは限らないからで、2.2.6 の `cdq` + `idivl` の 64 ビット版として説明できる。
- **`base_size` の役割が分かれる**。今は「load するサイズ」と「要素サイズ」を兼ねているが、構造体では要素サイズが 12 でも、構造体を丸ごと load することはない。どう分けるかは第8章の設計で決める。
- **メンバへのアクセスも同じ教訓**。`p->x` / `s.x` は「アドレス + 定数オフセット」なので、64 ビットで足す。
- **ポインタの比較と真偽判定も 64 ビットにする**。`p == q`、`p < q` は `emit_compare` の `cmpl`、`if (p)`、`!p` は `cmpl $0, %eax` で、下位 32 ビットしか見ていない。どちらも、オペランドがポインタなら `cmpq` を出せば直る。第6章のエラー判定は `+` / `-` だけなので、こちらは今も黙って 32 ビットで比べている。
- **テスト**: `ed821d1` の `06_ptr_arith.c`（期待値 73）と `06_ptr_diff.c`（期待値 54）を `08_*.c` として使える。`06_ptr_arith_error.c` は第8章で消すか、第7章までの `tinyc` 用として残すかを決める（`make test` は最終形の `tinyc` でしか走らない）。
