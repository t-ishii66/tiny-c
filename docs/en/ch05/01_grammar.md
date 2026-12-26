# 5.1 Grammar and AST

![](../../images/play-ch05-01-strawberries.png)

We make the program a sequence of functions, and let functions take arguments.

## 5.1.1 Making the program a sequence of functions

We change `program : func_def ;` from up to Chapter 4 into "a sequence of functions".

```yacc
program
    : func_defs                  { program = new_program($1); }   /* changed: Chapter 4 had : func_def */
    ;

func_defs                                                         /* added */
    : /* empty */                { $$ = NULL; }                   /* added */
    | func_def func_defs         { $$ = new_node_list($1, $2); }  /* added */
    ;                                                             /* added */
```

`func_defs` is right-recursive and builds the run of functions into a `NodeList`. Empty is OK too (in theory, a program with no functions). `new_program` is a new constructor that creates a `NODE_PROGRAM` node.

The global variable `Node *program` is still "the root of the parse result", but its content changes from `NODE_FUNC_DEF` to `NODE_PROGRAM`. `NODE_PROGRAM.stmts` is the list of function definitions.

## 5.1.2 Function definitions with parameters

```yacc
func_def
    : INT IDENT '(' params ')' '{' stmts '}'                        /* changed: add params */
                                 { $$ = new_func_def($2, $4, new_block($7)); }  /* changed: add $4 */
    ;

params                                                              /* added */
    : /* empty */                { $$ = NULL; }                     /* added */
    | param_list                 { $$ = $1; }                       /* added */
    ;                                                               /* added */

param_list                                                          /* added */
    : param                      { $$ = new_node_list($1, NULL); }  /* added */
    | param ',' param_list       { $$ = new_node_list($1, $3); }    /* added */
    ;                                                               /* added */

param                                                               /* added */
    : INT IDENT                  { $$ = new_ident($2); }            /* added */
    ;                                                               /* added */
```

`params` is "empty, or one or more parameters". `param_list` is right-recursive and turns the comma-separated run into a `NodeList`.

`param` is **`INT IDENT`** ── a pair of a type and a variable name. In tiny-c's Chapter 5 the only type is `int`, so it can be written straightforwardly. When `char *` and the like come in with Chapter 6, we'll set up a separate rule like `param : type IDENT`, but for now we write `INT` literally.

Each `param` creates and returns a `NODE_IDENT` with `new_ident(name)`. This puts the parameter name onto the AST (the node kind `IDENT` is borrowed simply for the purpose of "having a name").

The signature of `new_func_def` changes from the previous `(name, body)` to **`(name, params, body)`**. It grows to 3 arguments.

## 5.1.3 Function call expressions

We add one rule to `primary`.

```yacc
primary
    : INT_LIT                    { $$ = new_int_lit($1); }
    | IDENT                      { $$ = new_ident($1); }
    | IDENT '(' args ')'         { $$ = new_call($1, $3); }      /* added */
    | '(' expr ')'               { $$ = $2; }
    ;

args                                                             /* added */
    : /* empty */                { $$ = NULL; }                  /* added */
    | arg_list                   { $$ = $1; }                    /* added */
    ;                                                            /* added */

arg_list                                                         /* added */
    : expr                       { $$ = new_node_list($1, NULL); }    /* added */
    | expr ',' arg_list          { $$ = new_node_list($1, $3); }      /* added */
    ;                                                            /* added */
```

Point of note: a lone `IDENT` and `IDENT '(' args ')'` start with the same token (`IDENT`). **bison can resolve this without a conflict**: if `(` comes after `IDENT`, it's a function call; otherwise it's a variable reference.

Why is there no conflict? When bison chooses a rule, it **peeks at just one upcoming token**. It does this peek right after reading `IDENT`, and:

- if the next one is `(` → it builds it as the function call rule (`IDENT '(' args ')'`)
- otherwise (`+`, `*`, `;`, `)`, `,`, and other symbols that can come after a `primary`) → it reduces it to `primary` as the variable reference rule (a lone `IDENT`)

Exactly one of them is decided, so no rule conflict occurs.

## 5.1.4 New AST nodes

```c
NODE_PROGRAM,    /* top level: stmts = list of func_defs */
NODE_CALL,       /* function call: name, args (NodeList of expr) */
```

We add two fields, `params` and `args`, to the `Node` struct (both `NodeList *`). **`params` are the formal parameters on the function definition side, and `args` are the actual arguments on the function call side** ── they serve different purposes, so they are kept in separate fields.

```c
struct Node {
    /* ... existing fields ... */
    NodeList *params;    /* for NODE_FUNC_DEF: formal parameters (list of IDENT) */
    NodeList *args;      /* for NODE_CALL:     actual arguments (list of expr) */
};
```

We add two constructors and change the signature of one:

```c
Node *new_call(char *name, NodeList *args);                  /* added */
Node *new_func_def(char *name, NodeList *params, Node *body);/* signature changed */
Node *new_program(NodeList *funcs);                          /* added */
```

`new_func_def` is changed to keep `params` inside.

## 5.1.5 About forward references

tiny-c **doesn't require prototypes**. The front end doesn't check whether a function exists; it just emits `call name`. Resolving the actual function is **left to the linker**.

- You can also call a function defined later in the same source (forward reference).
- External functions such as `putchar` can be called the same way (resolved from libc). `printf` takes a format string, so it can be used from Chapter 6, where string literals come in.
- A nonexistent function name becomes a link error (it can't be noticed at compile time).

Thanks to skipping semantic analysis, we get mutual recursion and external function calls for free.

> **Alice**: I can call a function before the place where it's defined?
>
> **Bob**: tiny-c just writes `call name`. Tracking down the real thing is the linker's job, later.
>
> **Alice**: Isn't tiny-c just dumping all the annoying work on the linker?
>
> **Bob**: It's lazy... I mean, it's by design.

## 5.1.6 Checking the number of arguments

The constraint "at most 6" cannot be expressed at the grammar level. Codegen checks it during compilation (we'll see it in Section 5.4). Before the `call`: "error if there are 7 or more".

The case of 0 arguments (`foo()`) is accepted by `args : /* empty */`.

## 5.1.7 AST example

Input:

```c
int add(int a, int b) {
    return a + b;
}
int main() {
    return add(3, 4);
}
```

AST:

```
PROGRAM
  FUNC_DEF add
    PARAM a
    PARAM b
    BLOCK
      RETURN
        BINARY +
          IDENT a
          IDENT b
  FUNC_DEF main
    BLOCK
      RETURN
        CALL add
          INT_LIT 3
          INT_LIT 4
```

Two `FUNC_DEF`s under `PROGRAM`. `add` has `PARAM a` and `PARAM b`, and its body returns `IDENT a + IDENT b`. `main` contains a `CALL add` node (with the arguments `INT_LIT 3` and `INT_LIT 4`).

`PARAM` is just `print_ast` displaying a `NODE_IDENT` as "PARAM"; the node's kind itself is `NODE_IDENT`.

## Next

In the next Section 5.2, we look at the rules for calling a function ── the **System V AMD64 ABI**.

---

**Next:** [5.2 System V AMD64 ABI](02_abi.md)
