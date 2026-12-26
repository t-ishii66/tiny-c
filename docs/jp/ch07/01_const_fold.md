# 7.1 AST レベル最適化（定数畳み込み + 代数的単純化）

![](../../images/play-ch07-01-butterflies.png)

最適化の第一弾は **AST レベル**。パースが終わって AST が出来上がった直後、codegen に渡る前に「明らかに無駄な構造」を畳み込む。

## 7.1.1 定数畳み込み (Constant folding)

二項演算の両子が定数なら、その演算結果を **コンパイル時に計算** して、単一の定数ノードに置き換える。

![定数畳み込み: 2 + 3 → 5](../../images/diagrams/jp/fig-7-2.svg)

入れ子があっても再帰的に効く:

![定数畳み込み: 2 + 3 * 4 → 14](../../images/diagrams/jp/fig-7-3.svg)

子を先に最適化（畳み込み）してから親を見ることで、深いネストも一発で全部畳まれる。

対応する演算子は `+ - * / %` の算術と `< > <= >= == !=` の比較。比較は `0` か `1` の `int` を返す（C の規約通り）。実コードはこう:

```c
if (is_int_lit(L) && is_int_lit(R)) {
    int a = L->int_val, b = R->int_val, r = 0;
    switch (node->op) {
    case '+': r = a + b; break;
    case '-': r = a - b; break;
    case '*': r = a * b; break;
    case '/': if (b == 0) return node; r = a / b; break;
    case '%': if (b == 0) return node; r = a % b; break;
    case '<':   r = (a <  b); break;
    case '>':   r = (a >  b); break;
    case OP_LE: r = (a <= b); break;
    case OP_GE: r = (a >= b); break;
    case OP_EQ: r = (a == b); break;
    case OP_NE: r = (a != b); break;
    default: return node;
    }
    return new_int_lit(r);
}
```

`L` / `R` は `node->lhs` / `node->rhs` のエイリアス（7.1.4 で見る）。ゼロ除算は畳み込まず元の AST を返す ── 実行時未定義動作だが、コンパイラが落ちるよりは asm に残してリンク/実行時の判断に任せる。

## 7.1.2 代数的単純化 (Algebraic simplification)

片側だけが特定の定数のときに、計算なしで簡単な形に書き換える:

| 式 | 単純化 | 根拠 |
|----|-------|------|
| `0 + x`、`x + 0` | `x` | 加法単位元 |
| `x - 0` | `x` | 減法単位元 |
| `1 * x`、`x * 1` | `x` | 乗法単位元 |
| `0 * x`、`x * 0` | `0` | 乗法零元 |
| `x / 1` | `x` | 除法単位元 |

実コードは表の各行と素直に対応する。`is_int_lit_val(node, n)` は「`node` が値 `n` の整数リテラルか」を判定するヘルパ:

```c
switch (node->op) {
case '+':
    if (is_int_lit_val(L, 0)) return R;       /* 0 + x → x */
    if (is_int_lit_val(R, 0)) return L;       /* x + 0 → x */
    break;
case '-':
    if (is_int_lit_val(R, 0)) return L;       /* x - 0 → x */
    break;
case '*':
    if (is_int_lit_val(L, 1)) return R;       /* 1 * x → x */
    if (is_int_lit_val(R, 1)) return L;       /* x * 1 → x */
    if (is_int_lit_val(L, 0) || is_int_lit_val(R, 0))
        return new_int_lit(0);                /* 0 * x → 0, x * 0 → 0 */
    break;
case '/':
    if (is_int_lit_val(R, 1)) return L;       /* x / 1 → x */
    break;
}
```

注意点:

- `0 - x` を `-x` には**しない**（単項演算子ノードを生成する手間に対してメリットが薄い）。
- `x - x → 0` も**しない**（変数を捨てるので意味解析が必要、間違うとバグの元）。
- 浮動小数の単純化は罠が多いが、tiny-c は int しか扱わないので関係ない。

## 7.1.3 単項演算子も対象

`-(定数)` や `!(定数)` も畳み込む:

```c
case NODE_UNARY: {
    node->operand = optimize_ast(node->operand);
    Node *X = node->operand;
    if (is_int_lit(X)) {
        switch (node->op) {
        case '-': return new_int_lit(-X->int_val);
        case '!': return new_int_lit(!X->int_val);
        }
    }
    return node;
}
```

`!0` は `1`、`!1` は `0`、`-(5)` は `-5`、など。ループ条件 `while (!0)` のような書き方が `while (1)` に化け、その後さらに第4章の codegen が無限ループとして処理する。

## 7.1.4 `optimize_ast` の構造

```c
Node *optimize_ast(Node *node) {
    if (!node) return NULL;
    switch (node->kind) {
    case NODE_BINARY: {
        node->lhs = optimize_ast(node->lhs);
        node->rhs = optimize_ast(node->rhs);
        Node *L = node->lhs, *R = node->rhs;
        /* ここで代数的単純化と定数畳み込みを試みる */
        ...
        return node;
    }
    case NODE_UNARY:
        node->operand = optimize_ast(node->operand);
        ...
        return node;
    case NODE_BLOCK:
        for (NodeList *l = node->stmts; l; l = l->next)
            l->node = optimize_ast(l->node);
        return node;
    /* ... 同様に他のノード型を再帰 ... */
    }
}
```

**要点**:

- `Node *` を受け取って `Node *` を返す。**置き換え** が起きるので戻り値が違うことがある。
- 子を **先に** 最適化する（postorder）。これで深いネストも下から畳まれる。
- 親が `lhs = optimize_ast(lhs)` のように受け取り直すパターンを徹底する（戻り値を捨てない）。
- 全てのノード型を網羅して再帰する。`switch` の `default` にはフォールバックを書いて未対応ノードを壊さないように。

## 7.1.5 副作用に注意

代数的単純化は **「式を捨てて別の式に置き換える」** ことがある。例えば `x * 0 → 0` で、左の `x` を計算するコードが消える。

C では `x` がただの変数参照なら問題ないが、もし `x` が副作用を持つ式（関数呼び出しなど）だったら困る:

```c
f() * 0   /* C 的には f() を呼ぶべき */
```

tiny-c の代数的単純化は **副作用の有無を判定しない**。そのため `f() * 0` を `0` に化けさせると、`f()` の呼び出しが消える ── 厳密には不正な変換。

実プロダクションのコンパイラは「式の純粋性」を判定してから単純化する。tiny-c では副作用判定を入れない（`f() * 0` のような書き方は仕様外とする）。

> **Alice**: `x * 0` を `0` にしちゃうの、賢い！
>
> **Bob**: じゃあ `f() * 0` は？ tiny-c だと `f()` の呼び出しごと消える。だから、そういう書き方は仕様外ってことにしてるんだ。
>
> **Alice**: 断捨離しすぎ！

## 7.1.6 AST のビフォー・アフター

入力:

```c
int main() {
    int x = 7;
    return x + 0 + x * 1;
}
```

`--no-opt --dump-ast` の AST:

```
PROGRAM
  FUNC_DEF main
    BLOCK
      VAR_DECL x : int
        INT_LIT 7
      RETURN
        BINARY +
          BINARY +
            IDENT x
            INT_LIT 0
          BINARY *
            IDENT x
            INT_LIT 1
```

最適化後の AST (`--dump-ast`):

```
PROGRAM
  FUNC_DEF main
    BLOCK
      VAR_DECL x : int
        INT_LIT 7
      RETURN
        BINARY +
          IDENT x
          IDENT x
```

`x + 0` は `x`、`x * 1` も `x`、それらを `+` で結ぶ全体が `x + x` に縮んだ。

## 次へ

AST レベルの最適化はこれで完了。次の 7.2 節では、最適化の話から少し離れて **バックパッチ** を導入する ── 第6章では Phase 1 で `frame_size` を確定してからプロローグを書いていたが、codegen の出力をメモリバッファに溜める仕組みがあれば「先にプレースホルダで `subq $N, %rsp` を書き、後から N を埋める」ことができる。これで Phase 1 が消え、codegen は単一パスになる。

---

**次へ:** [7.2 バックパッチで Phase 1 を消す](02_backpatch.md)
