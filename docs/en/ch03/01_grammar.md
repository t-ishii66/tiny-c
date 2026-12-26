# 3.1 Grammar additions

![](../../images/play-ch03-01-sandcastle.png)

Let's look at the changes to `parser.y`. There are three things to do.

1. Add **new statements** (variable declarations, expression statements).
2. Add the **assignment expression** to the expression hierarchy (lowest precedence).
3. Add **identifiers** to `primary`.

## 3.1.1 New statements

Up to Chapter 2, `stmt` had only one kind: `RETURN expr ';'`. We add two more here.

```yacc
stmt
    : RETURN expr ';'              { $$ = new_return($2); }
    | INT IDENT '=' expr ';'       { $$ = new_var_decl($2, $4); }    /* added */
    | expr ';'                     { $$ = new_expr_stmt($1); }       /* added */
    ;
```

- **`INT IDENT '=' expr ';'`** is a variable declaration, of the form `int x = 1;`. In tiny-c, **the initializer is mandatory for simplicity**, and a declaration like `int x;` cannot be written in the grammar.
- **`expr ';'`** is an expression statement. It evaluates the expression and throws away the value. This is what lets us write an assignment such as `x = x + 5;` as a "statement".

`new_var_decl` and `new_expr_stmt` are constructors newly added to ast.c. They create `NODE_VAR_DECL` and `NODE_EXPR_STMT` nodes, respectively.

### Aren't `INT IDENT` and `IDENT` ambiguous?

A line starting with `int` and a line starting with an IDENT (a variable name) can be told apart by bison just by looking at the first token. The `INT` token is a keyword (the lexer matches `"int"` with top priority), so it never becomes an IDENT. That's why the two rules don't conflict.

## 3.1.2 The assignment expression

In C, assignment is "the expression with the lowest precedence" and is "right-associative". `a = b = 7` is interpreted as `a = (b = 7)`. We express this in the grammar.

```yacc
expr
    : assign                       { $$ = $1; }                  /* changed: Chapter 2 had : add_expr */
    ;

assign                                                           /* added */
    : add_expr                     { $$ = $1; }                  /* added */
    | add_expr '=' assign          { $$ = new_assign($1, $3); }  /* added */
    ;                                                            /* added */
```

The fact that **`assign` appears again** on the right side of `assign : add_expr '=' assign` is how right associativity is expressed (putting `assign` on the left would make it left-associative). `expr` takes in `assign` with one extra level in between, giving the hierarchy `expr → assign → add_expr → ...`.

### About lvalues

In C, the things that can be written to the left of `=` are limited ── variables, array elements, indirections of the form `*p`, and so on. These are called **lvalues**. Writing an integer literal on the left, as in `5 = 3`, is invalid.

Since the grammar says `add_expr '=' assign`, bison will accept anything on the left. Whether it is an lvalue is **checked at codegen time** (in the next section). Distinguishing lvalues at the grammar level would make the rules explode, so we push only the error detection to later.

In Chapter 3, the only thing accepted as an lvalue is **`IDENT`**. Array `[]` and indirection `*` are covered in Chapter 6.

> **Alice**: `x = x + 1`? In math, that's totally wrong.
>
> **Bob**: In math, subtract x from both sides and you get 0 = 1. The universe breaks. But the `x` on the left is the "address", and the `x` on the right is "who lives there".

## 3.1.3 Adding identifiers to expressions

The `x` and `y` in `x + y` are identifiers appearing as expressions. We add one line to `primary`.

```yacc
primary
    : INT_LIT                      { $$ = new_int_lit($1); }
    | IDENT                        { $$ = new_ident($1); }       /* added */
    | '(' expr ')'                 { $$ = $2; }
    ;
```

`new_ident` creates a `NODE_IDENT` node. Its content is just the variable name string. **The physical location, like `-8(%rbp)`, is decided by codegen** ── the AST stops at the level of "names".

## 3.1.4 The whole of parser.y in Chapter 3

With the diffs applied, the whole thing looks like this (the header part such as `%union` is omitted).

```yacc
program
    : func_def

func_def
    : INT IDENT '(' ')' '{' stmts '}'

stmts
    : /* empty */
    | stmt stmts

stmt
    : RETURN expr ';'
    | INT IDENT '=' expr ';'              # added: variable declaration
    | expr ';'                            # added: expression statement

expr
    : assign

assign                                    # added: the assignment level
    : add_expr
    | add_expr '=' assign                 # right-associative

add_expr : ...   (same as Chapter 2)
mul_expr : ...
unary    : ...

primary
    : INT_LIT
    | IDENT                               # added: identifier
    | '(' expr ')'
```

There should be **no conflict warnings with bison's `-d` option**. The assignment rule `add_expr '=' assign` looks at first as if it would cause a shift/reduce conflict, but the only symbols that can follow `assign` are `;` or `)`, and `=` never follows. bison peeks at the next token and can decide uniquely without hesitation.

## 3.1.5 The shape of the AST

Input:

```c
int main() {
    int x = 10;
    x = x + 5;
    return x;
}
```

AST:

```
FUNC_DEF main
  BLOCK
    VAR_DECL x          ← int x = 10;
      INT_LIT 10
    EXPR_STMT           ← x = x + 5;
      ASSIGN
        IDENT x
        BINARY +
          IDENT x
          INT_LIT 5
    RETURN              ← return x;
      IDENT x
```

Three statements in a row, each with a new kind of node (`VAR_DECL`, `EXPR_STMT` containing `ASSIGN`, and `RETURN`). `IDENT` also appears for the first time, holding nothing but the variable name string.

## Next

Next is codegen ── turning the names `x` and `y` into addresses such as **`-8(%rbp)`**. The symbol table makes its appearance.

---

**Next:** [3.2 The stack frame and the symbol table](02_codegen.md)
