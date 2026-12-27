![](../../images/play-appendix-a-node-tree.jpg)

# Appendix A — AST nodes, `struct Node`

The codegen and optimization functions all take a `Node *node` and walk the tree. When you read `node->lhs` or `node->operand`, if you can picture what shape of tree that `node` is the root of, the code becomes much easier to read.

In this appendix, we show in figures the trees the parser builds, going in order through very short pieces of code. If you look through the figures in order, you'll get a rough grasp of how `Node` is used. What we cover is the `struct Node` as it stands once everything is in place in Chapter 6, which doesn't change in Chapters 7 and 8 either.

## A.1 How to read the figures

`struct Node` represents every kind of node with a single struct (the reason is in 1.4.3). In `ast.h`, `struct NodeList` is defined before it.

```c
struct NodeList {
    Node *node;           /* the node of this element */
    NodeList *next;       /* the next element. NULL if last */
};

struct Node {
    NodeKind kind;        /* the kind of node */
    int int_val;
    int op;
    Node *lhs, *rhs;
    Node *operand;
    char *name;
    Node *body;
    Node *expr;
    Node *cond;
    Node *then_body;
    Node *else_body;
    NodeList *stmts;
    NodeList *params;
    NodeList *args;
    Type *type;
    char *str_val;
    int str_len;
};
```

There are 17 fields besides `kind`, but a single node uses only 1 to 3 of them. Which ones it uses is decided by `kind`. The constructors allocate a node with `calloc` and put values only into the fields they use, so the rest are 0 (`NULL` for pointers).

Only the three `stmts`, `params`, and `args` point to a `NodeList` instead of a `Node`. Since the number of children varies with the source, the nodes are lined up in a singly linked list of `NodeList`s (A.2.6).

In the figures, one node is drawn as one box.

- The top row of a box is `kind`. Below it, **only the fields in use** are listed. Fields not written are 0 or `NULL`.
- The arrow coming out of the ● of a pointer field is the child node that field points to.
- Orange text is a value. `type` is really a pointer to a `Type` struct, but in the figures we write the name of the type.

Box colours are divided by the kind of node. The small green boxes are not `Node`s but `NodeList`, the struct for linking a list (A.2.6).

![Colours in the figures: blue boxes are statements and functions (e.g. NODE_IF), orange boxes are expressions with children (e.g. NODE_BINARY), grey boxes are leaves without children (e.g. NODE_IDENT). The small green boxes with just two fields, node and next, are NodeList, not Node. An arrow goes from node to a node, and from next to the next NodeList. A slash through next means NULL](../../images/diagrams/en/fig-A-1.svg)

> **Alice**: `Node` has close to 20 fields, but aren't almost all the boxes empty?
>
> **Bob**: Each kind uses different fields. A number uses only `int_val`; an `if` uses `cond`, `then_body`, and `else_body`.
>
> **Alice**: Like one of those forms with boxes marked "fill in only if applicable."

## A.2 Expressions

### A.2.1 Numbers and variables

![42 is INT_LIT (int_val is 42), x is IDENT (name is the string x)](../../images/diagrams/en/fig-A-2.svg)

Both are leaves of the tree, without children.

### A.2.2 Characters and strings

![The character 'a' is CHAR_LIT (int_val is 97), the string hi is STRING_LIT (str_val is hi, str_len is 3)](../../images/diagrams/en/fig-A-3.svg)

- The character `'a'` holds its character code, 97, in `int_val`. It's the same field as `INT_LIT`.
- A string holds its contents in `str_val` and its length in `str_len`. The length, including the trailing `\0`, is 3.

### A.2.3 Binary operations

![1 + 2 is BINARY. op is '+', lhs is INT_LIT 1, rhs is INT_LIT 2](../../images/diagrams/en/fig-A-4.svg)

There are two children, so it uses `lhs` (left) and `rhs` (right). The operator goes in `op`.

As operators increase, the tree gets deeper.

![For 1 + 2 \* 3, a '\*' BINARY hangs from the rhs of '+'. For (1 + 2) \* 3, a '+' BINARY hangs from the lhs of '\*'](../../images/diagrams/en/fig-A-5.svg)

The one computed first is lower in the tree. Precedence is expressed by the shape of the tree, and `( )` does not become a node.

### A.2.4 Unary operations

![-x, &x, and \*p are all UNARY. op is '-', '&', '\*' respectively, and operand points to an IDENT](../../images/diagrams/en/fig-A-6.svg)

There's one child, so it uses `operand` instead of `lhs`. The three differ only in `op`.

The `'*'` of `*p` is the same character as the multiplication `'*'` in A.2.3. If `kind` is `BINARY` it's multiplication, if `UNARY` it's dereference; only by looking at `kind` can you tell them apart.

### A.2.5 Assignment and subscript

![x = 1 is ASSIGN (lhs is IDENT x, rhs is INT_LIT 1), a[i] is INDEX (lhs is IDENT a, rhs is IDENT i)](../../images/diagrams/en/fig-A-7.svg)

Both use the same `lhs` and `rhs` as `BINARY`. What they mean changes with the kind.

- `ASSIGN`: `lhs` is the assignment target, `rhs` is the value assigned.
- `INDEX`: `lhs` is the base, `rhs` is the subscript. `lhs` is always an `IDENT`. That's because the grammar only accepts the form `IDENT '[' expr ']'`.

### A.2.6 Function calls

![f(1, x) is CALL. name is the string f, and args points to a chain of NodeList: INT_LIT 1, then IDENT x. For f(), args is NULL](../../images/diagrams/en/fig-A-8.svg)

The number of actual arguments differs with each call, so instead of holding them directly in `Node`, we make them a chain of `NodeList` (A.1).

One `[node | next]` in the figure is one `NodeList`. A `NodeList` doesn't have a `kind`; it exists only to link the list. For `f(1, x)`, 3 `Node`s (`CALL`, `INT_LIT`, `IDENT`) and 2 `NodeList`s are made.

The chain is in the order written in the source. For `f()` with no actual arguments, `args` itself is `NULL`.

## A.3 Statements

### A.3.1 Expression statements and return

![x = 1; is EXPR_STMT whose expr points to ASSIGN. return 42; is RETURN whose expr points to INT_LIT 42. The expr of return; is NULL](../../images/diagrams/en/fig-A-9.svg)

- For a statement made by putting `;` after an expression, `EXPR_STMT` wraps the expression in `expr`.
- `RETURN` also holds the value to return in `expr`. For `return;`, it's `NULL`.

### A.3.2 Variable declarations

![int x = 1; is VAR_DECL (name is the string x, type is int, expr is INT_LIT 1). int a[5]; is VAR_DECL (name is the string a, type is int[5], expr is NULL)](../../images/diagrams/en/fig-A-10.svg)

The initializer goes in `expr`. Array declarations can't have an initializer, so `expr` is `NULL`.

### A.3.3 Blocks

![{ x = 1; return x; } is BLOCK. stmts points to a chain of NodeList, with EXPR_STMT and RETURN in order. The stmts of { } is NULL](../../images/diagrams/en/fig-A-11.svg)

A sequence of statements is also followed from `stmts` through the chain of `NodeList`. The code that walks the chain has the same shape everywhere (`NODE_BLOCK` in `gen_stmt`).

```c
for (NodeList *l = node->stmts; l; l = l->next)
    gen_stmt(l->node);       /* l->node is one statement */
```

### A.3.4 if

![if (x) return 1; is IF. cond is IDENT x, then_body is RETURN, else_body is NULL. With else, else_body points to a second RETURN](../../images/diagrams/en/fig-A-12.svg)

`cond` is the condition, and `then_body` and `else_body` are the statements of the branches. Without `else`, `else_body` is `NULL`.

### A.3.5 while

![while (n) n = n - 1; is WHILE. cond is IDENT n, body is EXPR_STMT (with ASSIGN and BINARY '-' under it)](../../images/diagrams/en/fig-A-13.svg)

`cond` is the same as for `IF`. The statement to repeat goes in `body`. If you enclose the body in `{ }`, `body` points to a `BLOCK`.

## A.4 Functions and the program

### A.4.1 Function definitions

![int f(int a, char \*s) { return a; } is FUNC_DEF. name is the string f, params is a chain of NodeList with IDENT a (type int) and IDENT s (type char \*), and body is a BLOCK whose stmts hold RETURN (expr is IDENT a)](../../images/diagrams/en/fig-A-14.svg)

- The formal parameters become a chain of `IDENT`s that have a `type`. An `IDENT` has a `type` only when it's a formal parameter.
- `body` always points to a `BLOCK`. That's because the parser wraps the contents of `{ ... }` with `new_block` before passing it.
- The return type (here `int`) is read and discarded by the parser, so it isn't kept anywhere.

### A.4.2 The whole program

![int g; int main() { return g; } is PROGRAM. stmts points, via NodeList, to GLOBAL_VAR_DECL g and FUNC_DEF main. The params of main is NULL](../../images/diagrams/en/fig-A-15.svg)

The root of the tree is always `PROGRAM`.

- In `stmts`, it's not statements but global variables and functions that are lined up. `stmts` is reused as the field to hold the list.
- A global variable is `GLOBAL_VAR_DECL`, and since it has no initializer it holds only `name` and `type`.
- For `main()` with no formal parameters, `params` is `NULL`.

## A.5 Putting it together

Combining the parts so far, you can draw the tree of any source.

![The tree of x = a[i] + \*p;: the expr of EXPR_STMT is ASSIGN. The lhs of ASSIGN is IDENT x, the rhs is BINARY '+'. The lhs of the BINARY is INDEX (lhs is IDENT a, rhs is IDENT i), the rhs is UNARY '\*' (operand is IDENT p)](../../images/diagrams/en/fig-A-16.svg)

![The tree of int fact(int n) { if (n < 2) return 1; return n * fact(n - 1); }: the params of FUNC_DEF is IDENT n, body is BLOCK. IF and RETURN are lined up in the stmts of the BLOCK. The cond of IF is BINARY '<', then_body is RETURN 1. The expr of the second RETURN is BINARY '*', whose rhs is CALL fact, with one BINARY '-' in args](../../images/diagrams/en/fig-A-17.svg)

## A.6 List

The 18 kinds of node and the fields each one uses. "Ch." is the chapter where that kind first appears.

| Category     | `node->kind`           | Fields used                         | Figure    | Ch. |
| -------- | ------------------------ | -------------------------------------- | ----- | -- |
| Expressions       | `NODE_INT_LIT`         | `int_val`                            | A.2.1 | 1  |
|          | `NODE_IDENT`           | `name` (also `type` for a formal parameter)     | A.2.1 | 3  |
|          | `NODE_CHAR_LIT`        | `int_val`                            | A.2.2 | 6  |
|          | `NODE_STRING_LIT`      | `str_val`, `str_len`               | A.2.2 | 6  |
|          | `NODE_BINARY`          | `op`, `lhs`, `rhs`               | A.2.3 | 2  |
|          | `NODE_UNARY`           | `op`, `operand`                    | A.2.4 | 2  |
|          | `NODE_ASSIGN`          | `lhs`, `rhs`                       | A.2.5 | 3  |
|          | `NODE_INDEX`           | `lhs`, `rhs`                       | A.2.5 | 6  |
|          | `NODE_CALL`            | `name`, `args`                     | A.2.6 | 5  |
| Statements       | `NODE_EXPR_STMT`       | `expr`                               | A.3.1 | 3  |
|          | `NODE_RETURN`          | `expr`                               | A.3.1 | 1  |
|          | `NODE_VAR_DECL`        | `name`, `type`, `expr`           | A.3.2 | 3  |
|          | `NODE_BLOCK`           | `stmts`                              | A.3.3 | 1  |
|          | `NODE_IF`              | `cond`, `then_body`, `else_body` | A.3.4 | 4  |
|          | `NODE_WHILE`           | `cond`, `body`                     | A.3.5 | 4  |
| Functions, etc. | `NODE_FUNC_DEF`        | `name`, `params`, `body`         | A.4.1 | 1  |
|          | `NODE_GLOBAL_VAR_DECL` | `name`, `type`                     | A.4.2 | 6  |
|          | `NODE_PROGRAM`         | `stmts`                              | A.4.2 | 5  |

Some fields were added in later chapters. The `type` of `VAR_DECL` is from Chapter 6 (until then, variables were only `int`), and the `params` of `FUNC_DEF` is from Chapter 5.

The same field is used by several kinds with different meanings. `lhs` is the left operand for `BINARY`, the assignment target for `ASSIGN`, and the base for `INDEX`. The field name alone doesn't determine its contents, so codegen first decides the kind with `switch (node->kind)` and then reads the fields.

Expression nodes don't have a `type`. When the type of an expression is needed, codegen's `expr_type` finds it either by looking up the variable name in the symbol table or from the shape of the expression (6.1.10).

## A.7 The kinds of node (`kind`) that each codegen function receives

Each codegen function has a fixed set of node kinds it receives, that is, values of `kind` in `struct Node`. From which function you're in, you can guess what kind `node` is.

| Function       | `node->kind` received                                                                                                                                 | If anything else comes           |
| ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------- |
| `codegen`  | `NODE_PROGRAM` (loops over `stmts` and handles `NODE_GLOBAL_VAR_DECL` and `NODE_FUNC_DEF`)                                                                 | ─                          |
| `gen_func` | `NODE_FUNC_DEF`                                                                                                                                       | ─                          |
| `gen_stmt` | `NODE_RETURN`, `NODE_VAR_DECL`, `NODE_EXPR_STMT`, `NODE_BLOCK`, `NODE_IF`, `NODE_WHILE`                                                               | Stops with `unknown stmt`    |
| `gen_expr` | `NODE_INT_LIT`, `NODE_CHAR_LIT`, `NODE_STRING_LIT`, `NODE_IDENT`, `NODE_ASSIGN`, `NODE_UNARY`, `NODE_INDEX`, `NODE_BINARY`, `NODE_CALL`              | Stops with `unknown expr`    |
| `gen_addr` | `NODE_IDENT`, `NODE_UNARY` (only when `op` is `'*'`), `NODE_INDEX`                                                                                  | Stops with `not an lvalue`   |

What comes to `gen_stmt` are the statements of A.3, and what comes to `gen_expr` are the expressions of A.2. What comes to `gen_addr` are only the 3 kinds of expression that have a location (an lvalue) (6.2.4). For example, if you're reading `node->operand` inside `gen_addr`, `node` has the shape of `*p` from A.2.4, and `operand` is the subtree for `p`.

The optimizer, `optimize.c`, likewise walks the children of each kind with `switch (node->kind)` (Section 7.1).

---

**Next:** [Appendix B — The symbol table `LVar` and the type `Type`](b_symtab.md)
