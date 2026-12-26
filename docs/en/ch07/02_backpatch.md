# 7.2 Eliminating Phase 1 with backpatching

![](../../images/play-ch07-02-puzzle.png)

Chapter 6's codegen was two-phase: **Phase 1 (collect) → Phase 2 (generate)**. The only reason for separating out Phase 1 is that **the prologue's `subq $N, %rsp` can't be written unless `frame_size` is fixed** — since N isn't known until we've walked all the way through the function body, one pass over it is needed before generating the body. That is the constraint.

In Chapter 7 we remove this constraint with **backpatching**. "Write the parts where N isn't decided yet with a placeholder first, and write them back later" — with this, code generation becomes **single-pass**.

It's a separate topic from optimization (the AST folding in Section 7.1 and the peephole in Section 7.4), but the **memory buffer** introduced in Chapter 7 makes backpatching possible — a theme worth introducing.

## 7.2.1 What the problem was

Chapter 6's `gen_func` ran in the following order:

```c
gen_func(fn) {
    /* Phase 1: walk all VAR_DECLs and fix frame_size */
    for params: add_local(...);
    collect_locals(fn->body);    /* only walks the AST (emits no code) */

    /* Phase 2: now that frame_size is known, the prologue can be written */
    fprintf("subq $%d, %%rsp", aligned(frame_size));
    /* codegen for the body (locals already built in Phase 1) */
    gen_stmt(fn->body);
    ...
}
```

It **walks the AST twice**. The first time is only for calculating the frame size, and the second time actually writes out the assembly.

Why is it needed twice? **Because it writes out immediately with `fprintf`**. Even if N becomes known after writing the prologue's `subq $N`, there's no way to go back and rewrite it. That's why Phase 1, which fixes N first, was needed.

## 7.2.2 With a memory buffer, we can rewrite

In Chapter 7 we accumulate the assembly output in a **memory buffer** (`open_memstream`). This is a mechanism originally introduced for peephole optimization (Section 7.4), but as a by-product **`ftell` / `fseek` can be used on the buffer** — that is, we can go back to a position we've written and overwrite it.

```c
/* main.c */
char *buf = NULL;
size_t len = 0;
FILE *mem = open_memstream(&buf, &len);
codegen(program, mem);     /* write out to mem */
fclose(mem);                /* at this point buf holds all the assembly */

if (no_opt)
    fputs(buf, stdout);
else
    peephole(buf, len, stdout);
```

`mem` has the `FILE *` interface, but its substance is memory. `ftell(mem)` gets the current write position (a byte offset), and `fseek(mem, pos, SEEK_SET)` lets us go back to a past position. **stdout is not seekable**, but a memstream is seekable.

In Chapter 7, **the buffer is used even with `--no-opt`** (it is just streamed out as is with `fputs`). Backpatching is required regardless of whether optimization is on, so the buffer itself is always needed.

## 7.2.3 Backpatching the prologue

`gen_func` changes as follows:

```c
#define SUBQ_FRAME_WIDTH 10   /* number of digits in the placeholder's numeric part (fixed) */

static void gen_func(Node *fn) {
    locals = NULL; frame_size = 0;

    fprintf(out, "  .globl %s\n", fn->name);
    fprintf(out, "%s:\n", fn->name);
    fprintf(out, "  pushq %%rbp\n");
    fprintf(out, "  movq %%rsp, %%rbp\n");

    /* ★ write the prologue's subq with a placeholder, and remember the position */
    long subq_pos = ftell(out);
    fprintf(out, "  subq $%-*d, %%rsp\n", SUBQ_FRAME_WIDTH, 0);   /* 0 is a dummy */

    /* add_local + spill the params */
    for params: { LVar *v = add_local(...); /* emit spill instructions */ }

    /* generate the body (frame_size grows here) */
    gen_stmt(fn->body);

    fprintf(out, "  movl $0, %%eax\n  leave\n  ret\n");

    /* ★ frame_size is fixed now. Go back to the prologue and overwrite */
    int aligned_frame = (frame_size + 15) & ~15;
    long here = ftell(out);
    fseek(out, subq_pos, SEEK_SET);
    fprintf(out, "  subq $%-*d, %%rsp\n", SUBQ_FRAME_WIDTH, aligned_frame);
    fseek(out, here, SEEK_SET);
}
```

Points:

- **The placeholder is written with a fixed width**. The `*` in `%-*d` gets `SUBQ_FRAME_WIDTH = 10`, giving "left-aligned, 10 digits, the rest filled with spaces". A form like `subq $0         , %rsp` (the number + padding spaces).
- **The write-back is also done with the same fixed width**. If the byte length changes, it would overwrite the code that follows, so **not changing the length** is an essential condition. 10 digits can express frame sizes up to 10 GB, which is plenty for tiny-c.
- The assembler (`as` / GAS / LLVM as) tolerates **extra whitespace inside an operand**, as in `subq $16        , %rsp` — the spaces before `,` are not read as part of the number, and are ignored as whitespace.

> **Alice**: You don't know the frame size until the very end, but you write `subq` at the top? Can you see the future?
>
> **Bob**: We just write a placeholder value, then go back and rewrite it when we're done. Same as a book's table of contents.
>
> **Alice**: So tables of contents only pretend to see the future!

## 7.2.4 Codegen that now gets by with a single pass

Once Phase 1 is gone, `gen_func` allocates LVars directly while generating the body. The handling of `NODE_VAR_DECL`:

```c
case NODE_VAR_DECL: {
    /* single pass: allocate the LVar on the spot, make the name visible, and emit the initialization code */
    LVar *v = add_local(node->name, node->type);
    if (!node->expr) return;
    fprintf(out, "  leaq -%d(%%rbp), %%rax\n", v->offset);
    emit_push();
    gen_expr(node->expr);
    emit_pop("%rcx");
    int sz = v->type->is_pointer ? 8 : v->type->base_size;
    emit_store(sz);
    return;
}
```

In Chapter 6, Phase 1 (`collect_locals`) walked all the VAR_DECLs and called `add_local` to build the locals table, and then Phase 2 generated the body. **In Chapter 7, Phase 1 disappears** — it's enough to call `add_local` at the moment a VAR_DECL is encountered while generating the body.

`NODE_BLOCK` doesn't need any special handling either; it just generates the stmts in order:

```c
case NODE_BLOCK:
    for (NodeList *l = node->stmts; l; l = l->next)
        gen_stmt(l->node);
    return;
```

## 7.2.5 Chapter 6 vs. Chapter 7 compared

| Item | Chapter 6 (two-phase) | Chapter 7 (single pass + backpatching) |
|------|-----------|---------------------------|
| Number of AST walks | 2 (collect_locals + gen_stmt)| **1** (gen_stmt only) |
| Output destination | written directly to `stdout` | via an `open_memstream` buffer |
| The prologue's `subq $N` | fix N first, then write it | write a placeholder first, fill in N later |
| Where `add_local` is called | Phase 1 (inside collect_locals)| during body generation (inside NODE_VAR_DECL)|

## Next

In the next section, 7.3, we put **block scope** on top of the single pass. Same-name redeclarations like `{ int x=1; }{ int x=2; }` will go through — with the two-phase design there was the complexity of keeping the scope state in sync across both phases, but with a single pass it simply fits naturally into the flow of codegen.

---

**Next:** [7.3 Block scope](03_scope.md)
