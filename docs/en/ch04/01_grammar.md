# 4.1 Grammar additions

![](../../images/play-ch04-01-snowman.png)

## 4.1.1 Comparison operators and logical negation

Here is tiny-c's operator precedence table again. The same symbols `*` and `-` appear at more than one precedence level, so the table writes them in the form of actual expressions to show how each is used.

| Precedence | Operator             | Description          |
|-------|---------------------|---------------------|
| 2     | `*p`, `&x`, `-x`, `!x` | Unary (indirection, address-of, negation, logical not)|
| 3     | `a * b`, `a / b`, `a % b` | Multiplication, division, remainder |
| 4     | `a + b`, `a - b`    | Addition, subtraction |
| 5     | `<`, `<=`, `>`, `>=`| Comparison           |
| 6     | `==`, `!=`          | Equality comparison  |
| 7     | `=`                 | Assignment           |

Note that `*` and `-` have **two meanings with the same symbol**. `*` as a unary operator is `*p` (indirection, introduced in Chapter 6), and as a binary operator it is `a * b` (multiplication). `-` as a unary operator is `-x` (negation), and as a binary operator it is `a - b` (subtraction). The table is written so you can tell which usage is meant from the form of the examples on the left.

The hierarchy we built up to Chapter 3 has 5 levels: `assign → add_expr → mul_expr → unary → primary`. We insert two levels, **relational** (comparison) and **equality** (equality comparison), between `assign` and `add_expr`. Logical negation `!` just adds one line to `unary`.

```yacc
expr
    : assign
    ;

assign
    : equality
    | equality '=' assign
    ;

equality
    : relational
    | equality EQ_OP relational
    | equality NE_OP relational
    ;

relational
    : add_expr
    | relational '<' add_expr
    | relational LE_OP add_expr
    | relational '>' add_expr
    | relational GE_OP add_expr
    ;

add_expr   : ...   /* same as Chapter 2 */
mul_expr   : ...
unary
    : primary
    | '-' unary
    | '!' unary                     /* added */
    ;
```

`EQ_OP` `NE_OP` `LE_OP` `GE_OP` are named tokens, made so that bison can handle multi-character tokens. The single-character `<` and `>` stay as character tokens.

## 4.1.2 Extending the operator codes

`==` `!=` `<=` `>=` don't fit in a single character. Up to Chapter 3, `Node->op` was a 1-byte `char`; we widen it to `int` and assign values outside the ASCII range to multi-character operators.

```c
/* ast.h */
struct Node {
    ...
    int op;          /* ASCII code for single-char ops, or OP_xx for multi-char */
    ...
};

enum {
    OP_LE = 256,    /* <= */
    OP_GE,          /* >= */
    OP_EQ,          /* == */
    OP_NE,          /* != */
};
```

Now both `node->op == '+'` and `node->op == OP_LE` can be written as the same `int` comparison. Supporting them is just a matter of adding new `case`s to the `switch` statement in codegen.

Values of 256 and above never collide with ASCII (0–255). This is the same division of territory as "named tokens start at 256" in Chapter 1.

## 4.1.3 Additions to the lexer

We add multi-character tokens, new keywords, and `!` `<` `>`.

```flex
"if"        { return IF; }
"else"      { return ELSE; }
"while"     { return WHILE; }
"=="        { return EQ_OP; }
"!="        { return NE_OP; }
"<="        { return LE_OP; }
">="        { return GE_OP; }
"<"         { return '<'; }     /* added */
">"         { return '>'; }     /* added */
"!"         { return '!'; }     /* added */
```

flex uses **longest match** by default, so even if the `==` rule is below the `=` rule, the input `==` matches `==` (`=` is 1 character, `==` is 2 characters, and the longer one wins). Likewise, `!=` and `=` don't collide.

The keywords (`if` `else` `while`) are **written before** the identifier rule `[a-zA-Z_][a-zA-Z0-9_]*` (when longest matches tie, the first one wins). This is the same reason we wrote `int` and `return` before identifiers in Chapter 1.

## 4.1.4 New statements — if, while, blocks

```yacc
stmt
    : RETURN expr ';'
    | INT IDENT '=' expr ';'
    | expr ';'
    | '{' stmts '}'                         /* added: block statement */
    | IF '(' expr ')' stmt                  /* added: if */
    | IF '(' expr ')' stmt ELSE stmt        /* added: if-else */
    | WHILE '(' expr ')' stmt               /* added: while */
    ;
```

Each is a straightforward grammar. The body of the `if` (the `then` part), the `else` part, and the body of the `while` are all **stmt** ── that is, anything can go there: "expression statements", "blocks", "other if/while", "return", and so on. That's why you can nest a `while` inside an `if`, or an `if` inside a `while`.

We newly add the block statement (`'{' stmts '}'`). Without it, you couldn't write several statements as one unit inside an if or while. It reuses `new_block`, an **AST node constructor function** that has existed since Chapter 1 (defined in `ast.c`) (the same one used by func_def).

`new_if` and `new_while` are similar constructor functions, newly added to `ast.c`. They return `NODE_IF` and `NODE_WHILE` nodes, respectively.

## 4.1.5 The dangling-else problem

```c
if (a) if (b) x = 1; else x = 2;
```

Does this `else` belong to the outer `if (a)` or the inner `if (b)`? The C language specifies that it "**belongs to the innermost if**". In other words, it is equivalent to:

```c
if (a)
    if (b)
        x = 1;
    else
        x = 2;
```

If you write the grammar straightforwardly, bison reports this as a **shift/reduce conflict**. The cause is these two alternatives side by side in the `stmt` rule:

```yacc
stmt
    : ...
    | IF '(' expr ')' stmt
    | IF '(' expr ')' stmt ELSE stmt
    | ...
    ;
```

Just before reducing the outer `if (a)`, when an `else` token is seen after the inner `if (b) x = 1;`, bison is torn:

- Reduce: **reduce the inner `if (b)` to stmt** as `IF '(' expr ')' stmt` (the version without `else`), and treat the following `else` as belonging to the outer `if (a)`.
- Shift: **shift the `else`** and build the inner `if (b)` as `IF '(' expr ')' stmt ELSE stmt` (the version with `else`).

bison's default is **shift**. This happens to match exactly the C language rule (bind to the inner if). So the default behavior is correct.

Only a warning is printed, and we suppress it with the `%expect 1` declaration, stating explicitly that "1 conflict is expected".

```yacc
%expect 1
```

With this declared, there is no warning when there is **exactly 1** conflict. A warning is printed for 0 conflicts or for 2 or more, so you'll notice if an unexpected conflict shows up.

> **Alice**: bison said "conflict"! Did I break something?
>
> **Bob**: You didn't break anything. bison is just a worrier. Tell it up front with `%expect 1`, "one is expected", and it won't ask again.

## 4.1.6 The shape of the AST

Three new kinds of nodes.

```c
NODE_IF:
    cond        // condition expression
    then_body   // statement for the then part
    else_body   // statement for the else part (NULL means no else)

NODE_WHILE:
    cond        // condition expression
    body        // statement for the body

NODE_BLOCK:
    stmts       // list of statements (existing since Chapter 1)
```

We add the fields `cond`, `then_body`, and `else_body` to the `Node` struct. `body` was prepared in Chapter 1 for function definitions, and we reuse it for `while` as well.

The `new_if` and `new_while` constructors are plain.

```c
Node *new_if(Node *cond, Node *then_body, Node *else_body) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_IF;
    n->cond = cond;
    n->then_body = then_body;
    n->else_body = else_body;       // may be NULL
    return n;
}

Node *new_while(Node *cond, Node *body) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_WHILE;
    n->cond = cond;
    n->body = body;
    return n;
}
```

## 4.1.7 AST examples

Input:

```c
if (x > 0)
    y = 1;
else
    y = 2;
```

AST:

![The AST of if-else](../../images/diagrams/en/fig-4-1.svg)

`while` likewise becomes a tree with two branches (the condition and the body).

Input:

```c
while (i < 10)
    i = i + 1;
```

AST:

![The AST of while](../../images/diagrams/en/fig-4-2.svg)

## 4.1.8 A note on block scope

Chapter 4 treats `{ ... }` as a block statement, but **block scope is not implemented yet in this chapter**. As of Chapter 4, codegen has a single flat symbol table for the whole function, so writing an `int y = ...;` with the same name in a different block results in a "redeclared" error. **When we introduce scopes in Chapter 7**, we extend it with a mechanism that saves the head of the `locals` linked list on entering a scope and rolls it back on leaving (so that `{ int x = 1; } { int x = 2; }` goes through).

## Next

In the next Section 4.2, we look at codegen for comparisons and logical negation.

---

**Next:** [4.2 Codegen for comparisons and logical negation](02_compare.md)
