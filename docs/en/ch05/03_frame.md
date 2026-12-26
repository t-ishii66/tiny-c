# 5.3 Redesigning the stack frame

![](../../images/play-ch05-03-rain-origami.png)

To satisfy the ABI's alignment rule, we change the lazy frame allocation used up to Chapter 4 into **reserving in advance (pre-pass)**.

## 5.3.1 The approach up to Chapter 4 and its problem

In Chapters 3 and 4, we emitted `subq $8, %rsp` on the spot for each variable declaration.

```c
int x = 1;     /* subq $8, %rsp; movl $1, %eax; movl %eax, -8(%rbp) */
int y = 2;     /* subq $8, %rsp; movl $2, %eax; movl %eax, -16(%rbp) */
```

With this, `%rsp` moves by 8 for each variable. With 1 variable it's 8-misaligned, with 2 it's 16-aligned, with 3 it's 8-misaligned... the alignment state keeps changing.

Up to Chapter 4 this worked. Because **we made no calls**. As long as there are no calls, the 16-alignment constraint on `%rsp` isn't a problem.

Chapter 5 brings in calls. `%rsp` must always be 16-aligned before a call. **You can't know in advance when a call will come** (in the middle of variable declarations, inside a nested if, in the middle of recursion, all sorts of places). So the lazy approach won't do.

## 5.3.2 The solution — reserving in advance

We look over the whole function, count **how many local variables and parameters there are**, and reserve their total with a single `subq`.

```
prologue:
  pushq %rbp
  movq %rsp, %rbp
  subq $aligned_frame_size, %rsp     # ← a multiple of 16!
```

`aligned_frame_size` is the total size of the variables rounded up to a multiple of 16. With this:

- After `pushq %rbp`: 16-aligned
- After `subq $aligned_frame_size, %rsp`: 16-aligned (the amount subtracted is also a multiple of 16)
- Right after entering the function body: 16-aligned ✓

Each `var_decl` **doesn't need to emit a `subq`** ── the place is already reserved. All it does is evaluate the initializer and write the value into the variable's slot with `movl` (for example, `int x = 5;` is just `movl $5, %eax; movl %eax, -8(%rbp)`).

## 5.3.3 Two-phase codegen — understanding the structure in a pre-pass

To reserve in advance, we need to know "how many variables there are" before entering the function body. We can find this out by **walking the AST once**.

The implementation splits this into two stages.

> **Alice**: We read the function twice? What a pain.
>
> **Bob**: The first time counts the variables, the second time emits the code. With a recipe, you read it through once before cooking to see how many pots you'll need, right?
>
> **Alice**: I never read a recipe to the end before I start cooking. Which is why it always goes wrong.

### Phase 1: Collecting the names (collect_locals)

We register the function's parameters and the names of all `var_decl`s in the body in the symbol table. It **outputs no code at all**. It just assigns an offset to each variable.

```c
static void collect_locals(Node *node) {
    if (!node) return;
    switch (node->kind) {
    case NODE_VAR_DECL:
        add_local(node->name);    /* register in the symbol table, assign an offset */
        break;
    case NODE_BLOCK:
        for (NodeList *l = node->stmts; l; l = l->next)
            collect_locals(l->node);
        break;
    case NODE_IF:
        collect_locals(node->then_body);
        collect_locals(node->else_body);
        break;
    case NODE_WHILE:
        collect_locals(node->body);
        break;
    default:
        break;     /* expressions and others contain no local declarations */
    }
}
```

It walks recursively, including the children of `NODE_BLOCK`, `NODE_IF`, and `NODE_WHILE`. It collects every `var_decl` in the same function, **no matter where it is**.

`add_local` itself, as in Chapter 3, adds an entry to the symbol table (a linked list). At the same time it **increases the global variable `frame_size` by 8**, so by the time the walk finishes, `frame_size` shows the total size of this function's local area.

### Phase 2: Emitting the code (gen_func)

Once the symbol table and the frame size are ready, we emit the prologue and generate the body.

```c
static void gen_func(Node *fn) {
    locals = NULL;
    frame_size = 0;
    stack_offset = 0;

    /* Phase 1: register parameters and variables */
    for (NodeList *l = fn->params; l; l = l->next)
        add_local(l->node->name);
    collect_locals(fn->body);

    /* round up to a multiple of 16 */
    int aligned = (frame_size + 15) & ~15;

    /* Phase 2: prologue */
    fprintf(out, "%s:\n", fn->name);
    fprintf(out, "  pushq %%rbp\n");
    fprintf(out, "  movq %%rsp, %%rbp\n");
    if (aligned > 0)
        fprintf(out, "  subq $%d, %%rsp\n", aligned);

    /* spill parameters into their stack slots */
    int i = 0;
    for (NodeList *l = fn->params; l; l = l->next) {
        int off = find_local(l->node->name);
        fprintf(out, "  movl %s, -%d(%%rbp)\n", arg_regs32[i], off);
        i++;
    }

    /* Phase 3: body */
    gen_stmt(fn->body);

    /* implicit return 0 (guards against falling off the end) */
    fprintf(out, "  movl $0, %%eax\n");
    fprintf(out, "  leave\n");
    fprintf(out, "  ret\n");
}
```

The round-up expression `(frame_size + 15) & ~15` is a common technique for rounding `frame_size` to a multiple of 16. `& ~15` sets the lower 4 bits to 0.

Notes:

- `arg_regs32` is an array listing the 32-bit versions of the argument-passing registers, `{"%edi", "%esi", "%edx", "%ecx", "%r8d", "%r9d"}` (its definition is in the whole codegen.c in Section 5.5). The `i`-th argument is taken out with `arg_regs32[i]`.
- The symbol table's linked list `locals` is not freed explicitly. `locals = NULL` at the top of `gen_func` drops the reference to the previous function's table, and the nodes themselves are reclaimed by the OS when the process exits. The stack area on the generated code's side is freed automatically by the epilogue's `leave`.

### Codegen for NODE_VAR_DECL

Thanks to reserving in advance, handling a var_decl becomes **just writing the value**. No `subq` is emitted.

```c
case NODE_VAR_DECL: {
    int off = find_local(node->name);   /* changed: Chapter 3 had add_local + subq $8 */
    gen_expr(node->expr);
    fprintf(out, "  movl %%eax, -%d(%%rbp)\n", off);
    return;
}
```

We use `find_local`, not `add_local`. All variables were registered in Phase 1, so it is **designed so that duplicate names don't occur**, and the local area has **already been reserved** by the `subq` in the prologue.

## 5.3.4 Spilling parameters

Arguments passed in registers sit in **`%rdi, %rsi, ...`** the moment we enter the function body. But these are caller-saved registers ── if the function body calls another function, they **get clobbered**.

So at the start of the function, we **copy the parameter values into stack slots**. This is called **spilling**.

```
movl %edi, -8(%rbp)      # save the 1st argument in the -8(%rbp) slot
movl %esi, -16(%rbp)     # the 2nd argument to -16(%rbp)
...
```

From then on, the function body accesses arguments **just like local variables**, from `-8(%rbp)` and so on. You don't need to worry about registers like `%edi` themselves. Even if a recursive call overwrites them, these slots are safe.

In the symbol table, parameters are also registered as ordinary `LVar`s. When code generation sees `IDENT a`, it gets the offset (say, `8`) with `find_local("a")` and loads it like `movl -8(%rbp), %eax` ── exactly the same treatment as an ordinary local variable.

## 5.3.5 Frame layout

The frame layout of a function `int fact(int n) { ... other variables and calls inside ... }` looks like this.

![A frame including the parameter spill and padding](../../images/diagrams/en/fig-5-1.svg)

The frame size of `fact` is 8 bytes for the single `n`, but it is rounded up to a multiple of 16 (for alignment; one slot goes unused) and 16 bytes are reserved.

For a function with 0 local variables and 0 parameters (`int main() { return fact(5); }`), `frame_size = 0` and `aligned = 0`, meaning **no** `subq` is emitted. The prologue is just `pushq %rbp; movq %rsp, %rbp`.

## 5.3.6 The limit of "not reusing variables"

This reserve-in-advance approach sticks with a flat symbol table, as in Chapter 3, so as of Chapter 5, redeclaring a same-named `int y = ...;` in a different block is an error. **When block scope is introduced in Chapter 7**, same-named declarations in different blocks become allowed (the approach saves the head of the `locals` linked list on entering a scope and rolls it back on leaving. In sibling blocks, slots are reused by also saving and restoring `frame_size`).

## Next

In the next Section 5.4, we look at codegen on the **calling side**. Set up the arguments, keep the alignment, and `call` ── we introduce an alignment-tracking variable called `stack_offset`.

---

**Next:** [5.4 Codegen for function calls](04_call.md)
