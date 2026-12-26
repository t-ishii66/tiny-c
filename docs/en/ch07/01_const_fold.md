# 7.1 AST-level optimization (constant folding + algebraic simplification)

![](../../images/play-ch07-01-butterflies.png)

The first round of optimization is at the **AST level**. Right after parsing finishes and the AST is built, and before it is passed to codegen, we fold away "obviously wasteful structure".

## 7.1.1 Constant folding

If both children of a binary operation are constants, we **compute the result of the operation at compile time** and replace it with a single constant node.

![Constant folding: 2 + 3 → 5](../../images/diagrams/en/fig-7-2.svg)

It works recursively even when there is nesting:

![Constant folding: 2 + 3 * 4 → 14](../../images/diagrams/en/fig-7-3.svg)

By optimizing (folding) the children first and then looking at the parent, even deep nesting is all folded in one go.

The supported operators are the arithmetic `+ - * / %` and the comparisons `< > <= >= == !=`. Comparisons return an `int` that is `0` or `1` (as C specifies). The actual code looks like this:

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

`L` / `R` are aliases for `node->lhs` / `node->rhs` (we see them in 7.1.4). Division by zero is not folded, and the original AST is returned — it is undefined behavior at run time, but rather than having the compiler crash, we leave it in the asm and leave the decision to link/run time.

## 7.1.2 Algebraic simplification

When only one side is a particular constant, we rewrite into a simpler form without computing anything:

| Expression | Simplification | Reason |
|----|-------|------|
| `0 + x`, `x + 0` | `x` | additive identity |
| `x - 0` | `x` | subtractive identity |
| `1 * x`, `x * 1` | `x` | multiplicative identity |
| `0 * x`, `x * 0` | `0` | multiplicative zero |
| `x / 1` | `x` | division identity |

The actual code corresponds plainly to each row of the table. `is_int_lit_val(node, n)` is a helper that decides "is `node` an integer literal with the value `n`":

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

Points to note:

- We do **not** turn `0 - x` into `-x` (the benefit is small relative to the trouble of creating a unary operator node).
- We do **not** do `x - x → 0` either (it throws away a variable, so it needs semantic analysis, and getting it wrong is a source of bugs).
- Simplifying floating point has many traps, but tiny-c only handles int, so it doesn't matter.

## 7.1.3 Unary operators are covered too

`-(constant)` and `!(constant)` are folded as well:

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

`!0` is `1`, `!1` is `0`, `-(5)` is `-5`, and so on. A loop condition written like `while (!0)` turns into `while (1)`, which the Chapter 4 codegen then goes on to handle as an infinite loop.

## 7.1.4 The structure of `optimize_ast`

```c
Node *optimize_ast(Node *node) {
    if (!node) return NULL;
    switch (node->kind) {
    case NODE_BINARY: {
        node->lhs = optimize_ast(node->lhs);
        node->rhs = optimize_ast(node->rhs);
        Node *L = node->lhs, *R = node->rhs;
        /* try algebraic simplification and constant folding here */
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
    /* ... recurse into the other node types the same way ... */
    }
}
```

**Key points**:

- It takes a `Node *` and returns a `Node *`. Since **replacement** happens, the return value may be different.
- Optimize the children **first** (postorder). This way even deep nesting is folded from the bottom up.
- Stick strictly to the pattern of the parent taking the result back, as in `lhs = optimize_ast(lhs)` (don't throw away the return value).
- Cover every node type and recurse. Write a fallback in the `switch`'s `default` so that unsupported nodes aren't broken.

## 7.1.5 Watch out for side effects

Algebraic simplification sometimes **"throws away an expression and replaces it with another expression"**. For example, with `x * 0 → 0`, the code that computes the `x` on the left disappears.

In C, if `x` is just a variable reference there's no problem, but if `x` were an expression with side effects (a function call, for example), it would be trouble:

```c
f() * 0   /* in C, f() should be called */
```

tiny-c's algebraic simplification **does not check for side effects**. So if `f() * 0` turns into `0`, the call to `f()` disappears — strictly speaking, an incorrect transformation.

Real production compilers check "the purity of the expression" before simplifying. tiny-c does not add side-effect checking (writing things like `f() * 0` is treated as outside the spec).

> **Alice**: Turning `x * 0` into `0` — clever!
>
> **Bob**: Then what about `f() * 0`? In tiny-c, the call to `f()` vanishes along with it. So we just declare that writing it that way is outside the spec.
>
> **Alice**: That's way too much decluttering!

## 7.1.6 The AST before and after

Input:

```c
int main() {
    int x = 7;
    return x + 0 + x * 1;
}
```

The AST from `--no-opt --dump-ast`:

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

The AST after optimization (`--dump-ast`):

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

`x + 0` became `x`, `x * 1` also became `x`, and the whole thing joining them with `+` shrank to `x + x`.

## Next

That completes the AST-level optimization. In the next section, 7.2, we step away from optimization a little and introduce **backpatching** — in Chapter 6, we fixed `frame_size` in Phase 1 before writing the prologue, but if there is a mechanism that accumulates codegen's output in a memory buffer, we can "first write `subq $N, %rsp` with a placeholder, and fill in N later". This eliminates Phase 1, and codegen becomes single-pass.

---

**Next:** [7.2 Eliminating Phase 1 with backpatching](02_backpatch.md)
