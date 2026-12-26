# 1.4 The AST and ast.h / ast.c

![](../../images/play-ch01-04-cookies.png)

`ast.h` defines the node types, and `ast.c` has the functions that make nodes (constructors). Chapter 1 needs only four kinds of nodes.


## 1.4.1 Why a "tree"?

Source code is a string, and that is inconvenient for a compiler to handle. To answer "what is the expression written after `return`?", with a string you end up cutting it out and interpreting it every time. Once you get expressions like `2 + 3 * 4`, it gets even more painful.

So we convert the source code, once, into **structured data in memory**. "A return statement node has an expression node as its child. That expression node is an integer literal, and its value is 42." ── If we keep it as a structure, later processing becomes simple pointer following.

!["return 42;" and the RETURN node](../../images/diagrams/en/fig-1-11.svg)

Handling it as a string ends with parsing. All processing after that (type checking, optimization, code generation) is done **on this tree**.


## 1.4.2 What does "abstract" mean?

The "**A**" in AST is **Abstract**. It is a word for distinguishing it from a concrete syntax tree (CST, Concrete Syntax Tree).

A concrete syntax tree keeps "**everything** written in the source code". Spaces, newlines, comments, the positions of parentheses ── everything. `return ( 42 ) ;` and `return 42 ;` become different CSTs.

An abstract syntax tree keeps "only **what is relevant to meaning**". `return ( 42 ) ;` and `return 42 ;` become the same AST. In terms of meaning, both just "return 42". Whether there are parentheses and how many spaces there are is information the later stages of the compiler don't use, so we **throw it away**.

"Abstract" means "shaving off what isn't needed". A tree that keeps only the minimum information the compiler needs ── that is the AST.

That is why `;`, `(` and `{` do not appear as nodes in the AST. They were there for analyzing the structure of the source, but once the structure is known, they are no longer needed.

> **Alice**: All those parentheses and semicolons I took the trouble to write, and none of them stay in the AST?
>
> **Bob**: By the time the tree has its shape, their job is already done.
>
> **Alice**: Then what was all that yelling about forgotten semicolons for...


## 1.4.3 Designing nodes: one struct, or a struct per kind?

When representing AST nodes in C, there are two design options.

**Option A: make a separate struct for each kind**

```c
typedef struct { int value; } IntLitNode;
typedef struct { Node *expr; } ReturnNode;
typedef struct { char *name; Node *body; } FuncDefNode;
typedef struct { NodeList *stmts; } BlockNode;
```

Each kind contains only the fields it needs, with no waste.

**Option B: represent every kind with one struct**

```c
typedef struct Node {
    NodeKind kind;       /* tag indicating the kind */
    int int_val;         /* for INT_LIT */
    char *name;          /* for FUNC_DEF */
    Node *body;          /* for FUNC_DEF */
    Node *expr;          /* for RETURN */
    NodeList *stmts;     /* for BLOCK */
} Node;
```

The kind is identified by `kind`, and which fields are used is fixed per kind. Unused fields are wasted.

In Chapter 1 we adopt **Option B**. The reason is **simplicity**.

With Option A, functions that handle nodes have to "branch per type". To write a function that takes a `Node *` as its argument, you end up needing a struct with a common header part, or a `union`. The code gets complicated.

Option B does leave unused fields around, but that is only a waste of a few dozen bytes per node. The number of nodes a compiler handles is a few thousand at most, so memory is not an issue.

The simple pattern of "branching with `switch (node->kind)`" can be used consistently throughout the compiler.

The fields of `struct Node` and the kinds of nodes increase as the chapters progress. Which kind of node uses which field in the final form is summarized with figures in [Appendix A](../appendix/a_node.md). If you lose track of the shape of `Node` while reading the chapters, please open Appendix A.


## 1.4.4 The four kinds of nodes in Chapter 1

What Chapter 1 needs:

| Kind | Reason for defining it |
|------|------------|
| `NODE_INT_LIT` | Represents an integer literal like `42` |
| `NODE_RETURN` | Represents `return expr;` |
| `NODE_FUNC_DEF` | Represents `int main() { ... }` |
| `NODE_BLOCK` | Represents the contents of `{ ... }` (a sequence of statements) |

From Chapter 2 on, `NODE_BINARY` (binary operation), `NODE_VAR_DECL` (variable declaration), `NODE_IF`, `NODE_WHILE` and others are added, but in Chapter 1 these four are enough.


## 1.4.5 Reading ast.h

```c
#ifndef AST_H
#define AST_H

/* Node types */
typedef enum {
    NODE_INT_LIT,    /* integer literal: 42 */
    NODE_RETURN,     /* return statement */
    NODE_FUNC_DEF,   /* function definition */
    NODE_BLOCK,      /* { ... } */
} NodeKind;

/* Forward declaration */
typedef struct Node Node;
typedef struct NodeList NodeList;

/* Linked list of nodes */
struct NodeList {
    Node *node;
    NodeList *next;
};

/* AST node */
struct Node {
    NodeKind kind;

    int int_val;       /* NODE_INT_LIT: value */
    char *name;        /* NODE_FUNC_DEF: function name */
    Node *body;        /* NODE_FUNC_DEF: function body (block) */
    Node *expr;        /* NODE_RETURN: return value */
    NodeList *stmts;   /* NODE_BLOCK: list of statements */
};

/* Constructors */
Node *new_int_lit(int val);
Node *new_return(Node *expr);
Node *new_block(NodeList *stmts);
Node *new_func_def(char *name, Node *body);

/* List operations */
NodeList *new_node_list(Node *node, NodeList *next);

/* Debug output */
void print_ast(Node *node, int indent);

#endif
```

Let's go through it in order.

### The `NodeKind` enum

```c
typedef enum {
    NODE_INT_LIT,
    NODE_RETURN,
    NODE_FUNC_DEF,
    NODE_BLOCK,
} NodeKind;
```

An enumeration type representing the kind of node. Each node holds this value in its `kind` field.

### Forward declarations

```c
typedef struct Node Node;
typedef struct NodeList NodeList;
```

`Node` and `NodeList` refer to each other, so we declare up front "there are types with these names". Without this, when we write `NodeList *stmts;` in the struct definition later, the compiler complains "what is `NodeList`?".

### The `NodeList` struct

```c
struct NodeList {
    Node *node;
    NodeList *next;
};
```

It is just a singly linked list. `node` is the current node, and `next` is the next element. It is a list rather than an array because the number of statements isn't known in advance, so a list is easier to build dynamically.

### The `Node` struct

```c
struct Node {
    NodeKind kind;

    int int_val;       /* NODE_INT_LIT: value */
    char *name;        /* NODE_FUNC_DEF: function name */
    Node *body;        /* NODE_FUNC_DEF: function body (block) */
    Node *expr;        /* NODE_RETURN: return value */
    NodeList *stmts;   /* NODE_BLOCK: list of statements */
};
```

This is the common struct for all nodes. Look at `kind` to decide which fields to use.

| kind | Fields used |
|------|--------------|
| `NODE_INT_LIT` | `int_val` |
| `NODE_RETURN` | `expr` |
| `NODE_FUNC_DEF` | `name`, `body` |
| `NODE_BLOCK` | `stmts` |

Unused fields are initialized to zero by `calloc` (described below).

### Declarations of constructors and list operations

```c
Node *new_int_lit(int val);
Node *new_return(Node *expr);
Node *new_block(NodeList *stmts);
Node *new_func_def(char *name, Node *body);

NodeList *new_node_list(Node *node, NodeList *next);

void print_ast(Node *node, int indent);
```

Declarations of the functions that make each kind of node. The implementations are in `ast.c`. `print_ast` is for debugging, and is called with `--dump-ast`.


## 1.4.6 Reading ast.c

```c
#include <stdio.h>
#include <stdlib.h>
#include "ast.h"

Node *new_int_lit(int val) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_INT_LIT;
    n->int_val = val;
    return n;
}

Node *new_return(Node *expr) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_RETURN;
    n->expr = expr;
    return n;
}

Node *new_block(NodeList *stmts) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_BLOCK;
    n->stmts = stmts;
    return n;
}

Node *new_func_def(char *name, Node *body) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_FUNC_DEF;
    n->name = name;
    n->body = body;
    return n;
}

NodeList *new_node_list(Node *node, NodeList *next) {
    NodeList *l = calloc(1, sizeof(NodeList));
    l->node = node;
    l->next = next;
    return l;
}
```

Every constructor follows the same pattern.

1. Allocate memory with `calloc(1, sizeof(Node))` (it is **zero-initialized**)
2. Set `kind`
3. Set the fields that are needed
4. Return the pointer

Why use `calloc` rather than `malloc`? `calloc` fills the allocated memory with 0. Because of this, **fields not used by the current node kind automatically become NULL or 0**. The code becomes safer, and bugs from forgetting to initialize are prevented.

We don't free memory. The compiler exits right after compiling, so we let the OS reclaim it all at once. When the process ends, the memory comes back. Simple, and that's good.

### `print_ast` ── a display function for debugging

```c
static void indent(int level) {
    for (int i = 0; i < level; i++) printf("  ");
}

void print_ast(Node *node, int level) {
    if (!node) return;
    indent(level);
    switch (node->kind) {
    case NODE_INT_LIT:
        printf("INT_LIT %d\n", node->int_val);
        break;
    case NODE_RETURN:
        printf("RETURN\n");
        print_ast(node->expr, level + 1);
        break;
    case NODE_FUNC_DEF:
        printf("FUNC_DEF %s\n", node->name);
        print_ast(node->body, level + 1);
        break;
    case NODE_BLOCK:
        printf("BLOCK\n");
        for (NodeList *l = node->stmts; l; l = l->next)
            print_ast(l->node, level + 1);
        break;
    }
}
```

A function for displaying the AST with `--dump-ast`. It walks the tree with **recursion**, displaying each node's kind and contents with indentation.

"**The compiler's main processing pattern**" shows up here:

1. Take a `Node *`
2. Branch per kind with `switch (node->kind)`
3. Make recursive calls on the child nodes (`expr`, `body`, `stmts`)

This pattern appears in exactly the same form in the code generation of the next section (`codegen.c`). **Walking the tree with recursion** ── this is the basic operation of a compiler.


## 1.4.7 Watching the AST get assembled

For the input `int main() { return 42; }`, let's follow how the parser's actions run and what tree is built in memory.

The order in which tokens are read and actions are run:

```
1. Read INT_LIT(42)
   → the expr rule's action runs
   → new_int_lit(42) is called
   → in memory: [Node A: kind=INT_LIT, int_val=42]

2. RETURN expr ';' are all there
   → the stmt rule's action runs
   → new_return(A) is called
   → in memory: [Node B: kind=RETURN, expr=&A]

3. B is added to stmts
   → the stmts rule's action runs
   → new_node_list(B, NULL) is called
   → in memory: [NodeList L: node=&B, next=NULL]

4. INT IDENT ( ) { stmts } are all there
   → the func_def rule's action runs
   → new_block(L) is called
   → in memory: [Node C: kind=BLOCK, stmts=&L]
   → new_func_def("main", C) is called
   → in memory: [Node D: kind=FUNC_DEF, name="main", body=&C]

5. D is assigned to program
   → global variable program = &D
```

In the end, a tree like this is built in memory:

![Nodes in memory and how the pointers connect them](../../images/diagrams/en/fig-1-12.svg)

This is what the tree displayed by `--dump-ast` really is.

```
FUNC_DEF main      ← Node D
  BLOCK            ← Node C
    RETURN         ← Node B
      INT_LIT 42   ← Node A
```


## Next

In the next section, 1.5, we look at the inside of code generation, which walks this tree and outputs x86 assembly.

---

**Next:** [1.5 A Minimum of x86 Assembly and codegen.c](05_codegen.md)
