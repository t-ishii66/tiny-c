# 3.2 The stack frame and the symbol table

![](../../images/play-ch03-02-cat-yarn.png)

We turn the variables `x` and `y` into **memory addresses** that the CPU can read. That is what codegen in this chapter is about.

Two new tools appear.

- **Stack frame** — a local memory area for each function. It is managed with addresses relative to `%rbp`.
- **Symbol table** — a name → offset conversion table. Used only inside codegen.

## 3.2.1 Reviewing the stack frame

The function prologue we wrote in Chapter 1 looked like this.

```
pushq %rbp           # save the caller's %rbp on the stack
movq %rsp, %rbp      # copy the current %rsp into %rbp
```

These mere two lines build "the foundation of the function's stack frame". `%rbp` (base pointer) now points to the **reference point** of this function's local area.

And the epilogue looks like this.

```
leave                # restore %rsp from %rbp, and restore the saved %rbp
ret                  # jump to the return address
```

`leave` is equivalent to `movq %rbp, %rsp; popq %rbp`. This puts `%rsp` back to its state right after the prologue, and `%rbp` back to the caller's value. **The stack area the function used is released cleanly**.

In Chapters 1 and 2 we added nothing here, because there were no local variables. In Chapter 3, we reserve **space for local variables** between the prologue and the first `leave`.

## 3.2.2 Where local variables live

The stack grows downward (in the direction of decreasing addresses). Right after the prologue, `%rbp` points to the place where the caller's `%rbp` was saved.

![The stack frame right after the prologue](../../images/diagrams/en/fig-3-2.svg)

Local variables are placed **below** this `%rbp`. We extend downward in 8-byte steps: `-8(%rbp)`, `-16(%rbp)`, `-24(%rbp)` ...

![Slots for the local variables x, y, z](../../images/diagrams/en/fig-3-3.svg)

Each variable can always be accessed with a **negative offset** relative to `%rbp`. Even when `%rsp` moves (even when we push temporary values with `pushq`), `%rbp` stays put, so the variables' positions don't change. This is the reason for keeping `%rbp` separately.

### Why 8 bytes each

Four bytes should be enough for an `int`. So why take 8 bytes each?

The reason is simple: **the stack's unit is 8 bytes**. On x86-64, `pushq` and `popq` are 8-byte operations, and it is natural to move the stack pointer on 8-byte boundaries too. If every local variable is 8 bytes, firing one `subq $8` each time grows the area, and they line up at neat offsets: `-8`, `-16`, `-24`...

Real production compilers manage alignment and size carefully for each variable's type, but tiny-c settles it with "everything is 8 bytes".

> **Alice**: An `int` is 4 bytes but we take 8? Isn't that wasteful?
>
> **Bob**: It is. Apparently programmers back in the day stayed up all night to shave off a single byte. But matching the 8 bytes of `pushq` makes things so much easier.
>
> **Alice**: Okay, then let's not tell my dad.

## 3.2.3 The symbol table

"When it says `x`, it means `-8(%rbp)`" ── we need a structure that remembers this mapping. That is the symbol table.

A minimal implementation looks like this.

```c
typedef struct LVar LVar;
struct LVar {
    char *name;
    int offset;     /* positive. actually used as -offset(%rbp) */
    LVar *next;
};

static LVar *locals;       /* head of the linked list */
static int frame_size;     /* bytes allocated so far */
```

A singly linked list holding pairs of `name` and `offset`.

The function that adds a new variable:

```c
static int add_local(char *name) {
    for (LVar *v = locals; v; v = v->next) {
        if (strcmp(v->name, name) == 0) {
            fprintf(stderr, "redeclared variable: %s\n", name);
            exit(1);
        }
    }
    LVar *v = calloc(1, sizeof(LVar));
    v->name = name;
    frame_size += 8;
    v->offset = frame_size;
    v->next = locals;
    locals = v;
    return v->offset;
}
```

The offset becomes "the cumulative size so far". The first variable gets 8 via `frame_size += 8`, the second gets 16, and so on. These are later used as `-8(%rbp)` and `-16(%rbp)`.

The function that looks one up:

```c
static int find_local(char *name) {
    for (LVar *v = locals; v; v = v->next)
        if (strcmp(v->name, name) == 0) return v->offset;
    fprintf(stderr, "undeclared variable: %s\n", name);
    exit(1);
}
```

It walks the list and returns the offset if found. If not, it's an error.

The symbol table is a static tool **used only inside codegen.c**. The AST and parser.y stay at the level of names and don't touch the resolution to addresses. `tinyc` gets by with the simplicity of "one flat table per function" ── even when if/while arrive in Chapter 4 and global variables in Chapter 6, the local mechanism stays the same. When we add block scope in Chapter 7, we extend it with a mechanism that saves and restores the head of the `locals` linked list.

The correspondence between the `LVar` chain and the stack frame is summarized with figures in [Appendix B](../appendix/b_symtab.md) (the final form as of Chapter 7).

> **Alice**: There's no `x` anywhere in the assembly...
>
> **Bob**: Only humans call it by name. To the CPU, good old `x` is just "the one who lives at `-8(%rbp)`".

## 3.2.4 Codegen for NODE_VAR_DECL

The steps for compiling `int x = 1;`.

```c
case NODE_VAR_DECL: {
    int off = add_local(node->name);          /* add to the symbol table, get the offset */
    fprintf(out, "  subq $8, %%rsp\n");       /* grow the stack by 8 bytes */
    gen_expr(node->expr);                     /* compute the initializer → eax */
    fprintf(out, "  movl %%eax, -%d(%%rbp)\n", off);  /* store eax */
    return;
}
```

Four steps.

1. Register the name with `add_local` and receive an offset.
2. Lower `%rsp` by 8 bytes with `subq $8, %rsp` (see below for why).
3. Evaluate the initializer (`node->expr`) with `gen_expr`. The result goes into `%eax`.
4. Write that value to the allocated place with `movl %eax, -off(%rbp)`.

`subq $8, %rsp` is important. Why? Right after the prologue, `%rsp` points to the same position as `%rbp`. If we write `x` to `-8(%rbp)` in this state and then do a `pushq`, `%rsp` goes down 8 bytes and points to the same place as `-8(%rbp)`, and the pushed data overwrites exactly `x`'s slot.

So with `subq $8, %rsp` we **lower `%rsp` below `x`'s slot in advance**. Then the destination of later `pushq`s is `-16(%rbp)` or below, and `x`'s area is not destroyed. `subq` uses `%rsp` to mark the boundary: "the variable area goes down to here, and below this is the temporary area".

## 3.2.5 Codegen for NODE_IDENT

For example, when computing the right-hand side of `y = x + 1;`, this is the part that reads the value of `x`. It takes just one instruction.

```c
case NODE_IDENT: {
    int off = find_local(node->name);
    fprintf(out, "  movl -%d(%%rbp), %%eax\n", off);
    return;
}
```

It resolves the name with `find_local` and loads from that place into `%eax`. The convention **"the value of an expression is in %eax"** is kept as is.

## 3.2.6 Codegen for NODE_ASSIGN

Using the same `y = x + 1;` example as the previous section, this is the part that writes the result of computing the right-hand side `x + 1` into `y`. Assignment is the process of "compute the rhs, then write it to the lhs's place".

```c
case NODE_ASSIGN: {
    if (node->lhs->kind != NODE_IDENT) {
        fprintf(stderr, "lhs of '=' must be a variable\n");
        exit(1);
    }
    int off = find_local(node->lhs->name);
    gen_expr(node->rhs);                      /* eax = value of rhs */
    fprintf(out, "  movl %%eax, -%d(%%rbp)\n", off);
    return;
}
```

This is where we put the lvalue check. If `node->lhs` is not a `NODE_IDENT`, it's an error.

The order is **compute the rhs first**. It is exactly C's meaning: assignment writes to the left side after evaluating the right side of `=`. After `gen_expr(node->rhs)`, `%eax` holds the value to be written. All that's left is to write it to its destination with `movl %eax, -off(%rbp)`.

The **"value of the expression"** of an assignment expression is **the written value itself**. In a chained assignment like `a = (b = 7)`, the result of the inner assignment (7) is used as the outer rhs. Our code doesn't change `%eax` after the movl, so **the value written to `%eax` automatically remains** ── as a result, the value of the assignment expression itself is also left in `%eax`.

## 3.2.7 Codegen for NODE_EXPR_STMT

The `ASSIGN` in the previous section is an **expression** node; it computes a value and leaves it in `%eax`. `EXPR_STMT`, on the other hand, is a **statement** node; its role is to execute an expression but throw away the result value. An assignment ending with `;`, like `y = x + 1;`, becomes a two-level structure in the AST where `EXPR_STMT` wraps `ASSIGN` ── `ASSIGN` "computes", and `EXPR_STMT` "throws away the result and moves on to the next statement".

`NODE_EXPR_STMT` is a node that is **"just an expression placed as a statement"**. For example:

```c
x = x + 5;
```

In C this is itself an "expression" (the assignment expression `x = x + 5`), and adding `;` at the end makes it a "statement". The AST has this shape:

![The AST of x = x + 5;](../../images/diagrams/en/fig-3-4.svg)

Codegen just evaluates the inner expression.

```c
case NODE_EXPR_STMT:
    gen_expr(node->expr);
    return;
```

At this point `%eax` is put to full use inside `gen_expr` ── it computes `x + 5`, puts it in `%eax`, and writes it to `x`'s slot at `-off(%rbp)`. **The side effect (the write to memory) definitely happens**.

What gets "thrown away" is the expression's **return value**. The assignment expression `x = x + 5` has a value (the written value), and it remains in `%eax` when `gen_expr` finishes. But the codegen for `EXPR_STMT` doesn't hand that `%eax` to anyone. When codegen for the next statement begins, `%eax` is overwritten by that statement's first operation.

In other words:

- If the assignment expression is the target of a `return`, as in **`return x = x + 5;`**, the value in `%eax` is used as the return value as is ── not thrown away.
- If it is placed as a standalone statement, as in **`x = x + 5;`**, the computation and assignment are done, but the value as an expression (`%eax`) is read by no one and is overwritten by the next statement ── thrown away.

`NODE_EXPR_STMT` is the node that represents the latter pattern.

## 3.2.8 Looking at chained assignment

Let's trace the code generation for `a = b = 7`.

AST:

![The AST of a = b = 7;](../../images/diagrams/en/fig-3-5.svg)

Codegen for the outer `ASSIGN`:

Below, `off_a` is the offset of `a` (the return value of `find_local("a")`), and `off_b` is the offset of `b`.

1. The lvalue check on `lhs` (IDENT a) is OK. Get `off_a`.
2. `gen_expr(node->rhs)` ── evaluate the inner `ASSIGN`.
   - The lvalue check on `lhs` (IDENT b) is OK. Get `off_b`.
   - `gen_expr(INT_LIT 7)` → `movl $7, %eax`
   - `movl %eax, -off_b(%rbp)` → write 7 to b. `%eax` is still 7.
3. `movl %eax, -off_a(%rbp)` → write 7 to a. `%eax` is still 7.

This is exactly the meaning of `a = (b = 7)`. Both get 7.

When you actually feed it to the compiler, you get assembly like this.

```
movl $7, %eax              # compute 7
movl %eax, -16(%rbp)       # b = 7  (%eax is still 7)
movl %eax, -8(%rbp)        # a = 7
```

Chained assignment can be expressed in 3 instructions. This is also the effect of right associativity (with left associativity it would become `(a = b) = 7`, and both the grammar and the code would break).

## 3.2.9 The whole of codegen.c (gen_expr / gen_stmt excerpt)

```c
static void gen_expr(Node *node) {
    switch (node->kind) {
    case NODE_INT_LIT: { /* same as Chapter 2 */ }
    case NODE_UNARY:   { /* same as Chapter 2 */ }
    case NODE_BINARY:  { /* same as Chapter 2 */ }
    case NODE_IDENT: {                                         /* added */
        int off = find_local(node->name);                      /* added */
        fprintf(out, "  movl -%d(%%rbp), %%eax\n", off);       /* added */
        return;                                                /* added */
    }                                                          /* added */
    case NODE_ASSIGN: {                                        /* added */
        if (node->lhs->kind != NODE_IDENT) { ... error ... }   /* added */
        int off = find_local(node->lhs->name);                 /* added */
        gen_expr(node->rhs);                                   /* added */
        fprintf(out, "  movl %%eax, -%d(%%rbp)\n", off);       /* added */
        return;                                                /* added */
    }                                                          /* added */
    ...
    }
}

static void gen_stmt(Node *node) {
    switch (node->kind) {
    case NODE_RETURN: { /* same as Chapter 1 */ }
    case NODE_BLOCK:  { /* same as Chapter 1 */ }
    case NODE_VAR_DECL: {                                      /* added */
        int off = add_local(node->name);                       /* added */
        fprintf(out, "  subq $8, %%rsp\n");                    /* added */
        gen_expr(node->expr);                                  /* added */
        fprintf(out, "  movl %%eax, -%d(%%rbp)\n", off);       /* added */
        return;                                                /* added */
    }                                                          /* added */
    case NODE_EXPR_STMT:                                       /* added */
        gen_expr(node->expr);                                  /* added */
        return;                                                /* added */
    ...
    }
}
```

## 3.2.10 lvalue / rvalue

- **rvalue** = the **value** of an expression. What is stored in `%eax`. The result of `gen_expr`.
- **lvalue** = a **place in memory**. The `x` in `x = 5`. An address such as `-8(%rbp)`.

In Chapter 3 the only lvalues are variables, so looking up the offset with `find_local(name)` is enough. When `*p`, `a[i]`, and `&x` appear in Chapter 6, a `gen_addr` function dedicated to computing lvalues appears. `gen_expr(IDENT)` is a load and `NODE_ASSIGN` is a store ── they are symmetric operations.

## Next

In the final Section 3.3 we lay out the complete form of every file, then build and run.

---

**Next:** [3.3 Complete form and build](03_build.md)
