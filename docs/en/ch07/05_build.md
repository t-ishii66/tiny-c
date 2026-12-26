# 7.5 Complete form and build

![](../../images/play-ch07-05-flower-crowns.png)

We line up Chapter 7's differences next to Chapter 6.

| File | Chapter 6 → Chapter 7 |
|---------|------------|
| `lexer.l` / `parser.y` / `ast.h` / `ast.c` | **Unchanged** |
| `codegen.c` | `collect_locals` **removed**, made single-pass. The prologue's `subq $N, %rsp` is **backpatched** with `ftell`/`fseek`. Introduction of **block scope** (`enter_scope` / `exit_scope`, `scope_top[]`, `max_frame_size`)|
| `main.c` | Always uses `open_memstream`. Even with `--no-opt`, output flows to stdout via the buffer |
| `optimize.h` / `optimize.c` | **New** — the 2 functions `optimize_ast` and `peephole` |
| `Makefile` | Adds `optimize.c` to the build |

"Optimization" (Sections 7.1 and 7.4), "backpatching" (Section 7.2), and "block scope" (Section 7.3) are different things, but they all ride on the shared infrastructure of **a memory buffer + single-pass codegen**. What `--no-opt` can turn off is only the optimization; backpatching and scope are always on.

## 7.5.1 codegen.c — the diff for the backpatching + scope parts

Chapter 6's `gen_func` was **two-phase** (Phase 1 = fix `frame_size` with `collect_locals` → Phase 2 = prologue + body generation). In Chapter 7 it is replaced with **single pass + backpatching + scope**:

```c
#define SUBQ_FRAME_WIDTH 10

static void gen_func(Node *fn) {
    locals = NULL;
    frame_size = 0;
    max_frame_size = 0;
    stack_offset = 0;
    scope_depth = 0;

    fprintf(out, "  .globl %s\n", fn->name);
    fprintf(out, "%s:\n", fn->name);
    fprintf(out, "  pushq %%rbp\n");
    fprintf(out, "  movq %%rsp, %%rbp\n");

    /* ★ write the prologue's subq with a placeholder, and remember the position */
    long subq_pos = ftell(out);
    fprintf(out, "  subq $%-*d, %%rsp\n", SUBQ_FRAME_WIDTH, 0);

    enter_scope();   /* function scope: parameters live here */

    /* params: add_local and spill in one loop. There is no Phase 1 anymore */
    int i = 0;
    for (NodeList *l = fn->params; l; l = l->next) {
        LVar *v = add_local(l->node->name, l->node->type);
        Type *t = v->type;
        int sz = t->is_pointer ? 8 : 4;
        if (sz == 8)
            fprintf(out, "  movq %s, -%d(%%rbp)\n", arg_regs64[i], v->offset);
        else
            fprintf(out, "  movl %s, -%d(%%rbp)\n", arg_regs32[i], v->offset);
        i++;
    }

    gen_stmt(fn->body);   /* body: frame_size grows at VAR_DECLs, and max_frame_size is tracked */

    exit_scope();

    fprintf(out, "  movl $0, %%eax\n  leave\n  ret\n");

    /* ★ max_frame_size is fixed now. Go back to the prologue and rewrite subq */
    int aligned_frame = (max_frame_size + 15) & ~15;
    long here = ftell(out);
    if (fseek(out, subq_pos, SEEK_SET) != 0) {
        fprintf(stderr, "backpatch: output stream is not seekable\n");
        exit(1);
    }
    fprintf(out, "  subq $%-*d, %%rsp\n", SUBQ_FRAME_WIDTH, aligned_frame);
    fseek(out, here, SEEK_SET);
}
```

`NODE_VAR_DECL` in `gen_stmt` is also simplified for the single pass:

```c
case NODE_VAR_DECL: {
    LVar *v = add_local(node->name, node->type);   /* allocate + make visible on the spot */
    if (!node->expr) return;
    fprintf(out, "  leaq -%d(%%rbp), %%rax\n", v->offset);
    emit_push();
    gen_expr(node->expr);
    emit_pop("%rcx");
    Type *t = v->type;
    int sz = t->is_pointer ? 8 : t->base_size;
    emit_store(sz);
    return;
}

case NODE_BLOCK:
    enter_scope();
    for (NodeList *l = node->stmts; l; l = l->next)
        gen_stmt(l->node);
    exit_scope();
    return;
```

Chapter 6's two phases, "call `add_local` in Phase 1 to build locals, and generate the body in Phase 2", **disappear completely** — it's enough to call `add_local` on the spot at each VAR_DECL encountered while generating the body. The `enter_scope` / `exit_scope` in `NODE_BLOCK` take care of rolling back locals per scope, and `max_frame_size` holds the backpatch value for `subq`.

For the complete version, see `steps/ch07/src/codegen.c`.

## 7.5.2 The skeleton of optimize.c

```c
#include "ast.h"
#include "optimize.h"

/* AST optimization */
Node *optimize_ast(Node *node) {
    if (!node) return NULL;
    switch (node->kind) {
    case NODE_BINARY: {
        node->lhs = optimize_ast(node->lhs);
        node->rhs = optimize_ast(node->rhs);
        /* algebraic simplification */
        switch (node->op) {
        case '+':
            if (is_int_lit_val(node->lhs, 0)) return node->rhs;
            if (is_int_lit_val(node->rhs, 0)) return node->lhs;
            break;
        case '-':
            if (is_int_lit_val(node->rhs, 0)) return node->lhs;
            break;
        case '*':
            if (is_int_lit_val(node->lhs, 1)) return node->rhs;
            if (is_int_lit_val(node->rhs, 1)) return node->lhs;
            if (is_int_lit_val(node->lhs, 0) || is_int_lit_val(node->rhs, 0))
                return new_int_lit(0);
            break;
        case '/':
            if (is_int_lit_val(node->rhs, 1)) return node->lhs;
            break;
        }
        /* constant folding */
        if (is_int_lit(node->lhs) && is_int_lit(node->rhs)) {
            int a = node->lhs->int_val, b = node->rhs->int_val, r = 0;
            switch (node->op) {
            case '+': r = a + b; break;
            case '-': r = a - b; break;
            /* ... the other operators likewise ... */
            default: return node;
            }
            return new_int_lit(r);
        }
        return node;
    }
    case NODE_UNARY: {
        node->operand = optimize_ast(node->operand);
        if (is_int_lit(node->operand)) {
            switch (node->op) {
            case '-': return new_int_lit(-node->operand->int_val);
            case '!': return new_int_lit(!node->operand->int_val);
            }
        }
        return node;
    }
    case NODE_BLOCK:
        for (NodeList *l = node->stmts; l; l = l->next)
            l->node = optimize_ast(l->node);
        return node;
    /* ... PROGRAM, FUNC_DEF, IF, WHILE, ASSIGN, INDEX, RETURN, EXPR_STMT, VAR_DECL, CALL ... */
    default:
        return node;
    }
}

/* peephole */
static char *lines[MAX_LINES];
static int n_lines;

static void peephole_pushpop(void) {
    for (int i = 0; i + 1 < n_lines; i++) {
        if (!lines[i] || !lines[i+1]) continue;
        if (strcmp(lines[i], "  pushq %rax\n") != 0) continue;
        if (strcmp(lines[i+1], "  popq %rax\n") == 0) {
            free(lines[i]); free(lines[i+1]);
            lines[i] = lines[i+1] = NULL;
            i++;
        } else if (strncmp(lines[i+1], "  popq ", 7) == 0) {
            char reg[16];
            sscanf(lines[i+1] + 7, "%15s", reg);
            free(lines[i]); free(lines[i+1]);
            char *combined = malloc(64);
            snprintf(combined, 64, "  movq %%rax, %s\n", reg);
            lines[i] = combined;
            lines[i+1] = NULL;
            i++;
        }
    }
}

static void peephole_dead_after_ret(void) {
    int dead = 0;
    for (int i = 0; i < n_lines; i++) {
        if (!lines[i]) continue;
        if (!dead) {
            if (strcmp(lines[i], "  ret\n") == 0) dead = 1;
            continue;
        }
        if (!is_instr_line(lines[i])) { dead = 0; continue; }
        free(lines[i]); lines[i] = NULL;
    }
}

void peephole(const char *in_buf, int in_len, FILE *out) {
    split_lines(in_buf, in_len);
    peephole_pushpop();
    peephole_dead_after_ret();
    for (int i = 0; i < n_lines; i++)
        if (lines[i]) fputs(lines[i], out);
    for (int i = 0; i < n_lines; i++)
        if (lines[i]) free(lines[i]);
    n_lines = 0;
}
```

The complete version is `steps/ch07/src/optimize.c`.

## 7.5.3 Changes to main.c

In Chapter 6 output went directly with `codegen(program, stdout)`, but in Chapter 7 it **always goes through a memstream** (because backpatching needs `ftell`/`fseek`). With `--no-opt` it is output as is, and with optimization it goes through the peephole:

```c
#include "optimize.h"

int main(int argc, char **argv) {
    int dump_ast = 0;
    int no_opt = 0;
    /* ... argument parsing ... */

    yyin = fopen(filename, "r");
    yyparse();
    fclose(yyin);

    if (!no_opt) program = optimize_ast(program);   /* AST optimization */

    if (dump_ast) { print_ast(program, 0); return 0; }

    /* codegen always writes to a memory buffer (backpatching needs ftell/fseek).
       With --no-opt, only the peephole stage is skipped. */
    char *buf = NULL;
    size_t len = 0;
    FILE *mem = open_memstream(&buf, &len);
    codegen(program, mem);
    fclose(mem);

    if (no_opt) {
        fputs(buf, stdout);
    } else {
        peephole(buf, (int)len, stdout);
    }
    free(buf);
}
```

## 7.5.4 Makefile

Just add `optimize.c`:

```makefile
SRCS    = src/ast.c src/codegen.c src/optimize.c src/main.c
OBJS    = $(BUILD)/ast.o $(BUILD)/codegen.o $(BUILD)/optimize.o $(BUILD)/main.o \
          $(BUILD)/parser.tab.o $(BUILD)/lex.yy.o
```

## 7.5.5 Build

```bash
$ cd steps/ch07
$ make
```

## 7.5.6 Demo 1: constant folding + how the prologue subq looks

```bash
$ cat const.c
int main() {
    return 2 + 3 * 4;
}

$ ./tinyc --no-opt const.c
  .text
  .globl main
main:
  pushq %rbp
  movq %rsp, %rbp
  subq $0         , %rsp     ← the subq filled in by backpatching (0 because there are no locals)
  movl $4, %eax
  pushq %rax
  movl $3, %eax
  popq %rcx
  imull %ecx, %eax
  pushq %rax
  movl $2, %eax
  popq %rcx
  addl %ecx, %eax
  leave
  ret
  movl $0, %eax           ← implicit return 0 (dead code)
  leave
  ret

$ ./tinyc const.c
  .text
  .globl main
main:
  pushq %rbp
  movq %rsp, %rbp
  subq $0         , %rsp
  movl $14, %eax
  leave
  ret
```

Points to notice:

- The **spaces lined up to the right of the number** in `subq $0         , %rsp` are because the width of the backpatch placeholder (10 digits) is fixed. The assembler tolerates extra whitespace, so it works without problems.
- The instructions below `main:` shrink from **17 lines** in the `--no-opt` version to **6 lines** in the optimized version. AST optimization folded `2 + 3 * 4 = 14`, and the peephole trimmed the dead code at the end (`movl $0, %eax; leave; ret`).

## 7.5.7 Demo 2: algebraic simplification

```bash
$ cat alg.c
int main() {
    int x = 7;
    return x + 0 + x * 1;
}

$ ./tinyc --no-opt --dump-ast alg.c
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

$ ./tinyc --dump-ast alg.c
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

`x + 0 + x * 1` shrank to `x + x`.

## 7.5.8 Demo 3: peephole (pushq/popq → movq)

```bash
$ cat hello.c
int main() {
    return printf("hello\n");
}

$ ./tinyc --no-opt hello.c
  .text
  .globl main
main:
  pushq %rbp
  movq %rsp, %rbp
  subq $0         , %rsp
  leaq .LS0(%rip), %rax
  pushq %rax              ← adjacent pair
  popq %rdi               ← adjacent pair
  movl $0, %eax
  call printf
  leave
  ret
  movl $0, %eax           ← dead code
  leave
  ret
  .section .rodata
.LS0:
  .byte 104, 101, 108, 108, 111, 10, 0

$ ./tinyc hello.c
  .text
  .globl main
main:
  pushq %rbp
  movq %rsp, %rbp
  subq $0         , %rsp
  leaq .LS0(%rip), %rax
  movq %rax, %rdi          ← into 1 instruction
  movl $0, %eax
  call printf
  leave
  ret                      ← up to here (the dead code is gone)
  .section .rodata
.LS0:
  .byte 104, 101, 108, 108, 111, 10, 0
```

`.section .rodata` is not mistakenly deleted by the dead code removal (it is recognized as a directive line starting with `.`).

## 7.5.9 Demo 4: fewer lines for recursive fib

```bash
$ cat fib.c
int fib(int n) {
    if (n < 2) return n;
    return fib(n - 1) + fib(n - 2);
}
int main() {
    return fib(10);
}

$ ./tinyc --no-opt fib.c | wc -l
67
$ ./tinyc fib.c | wc -l
58
```

Inside `fib` there are 2 function calls, and passing the argument for each produces `pushq %rax; popq %rdi`. On top of that, the dead code at the end of `return n;` in the `then` part of the `if` branch (the few lines up to the next `.Lendif_0:`) is trimmed. **About a 13% reduction overall**.

## 7.5.10 Demo 5: fixing the frame size by backpatching

A demo that shows block scope **slot reuse** + backpatching at the same time:

```bash
$ cat frame.c
int main() {
    { int a = 1; int b = 2; }
    { int c = 3; int d = 4; }
    return 0;
}

$ ./tinyc --no-opt frame.c | head -7
  .text
  .globl main
main:
  pushq %rbp
  movq %rsp, %rbp
  subq $16        , %rsp    ← max_frame_size = 16 filled in by backpatching
  leaq -8(%rbp), %rax
```

There are 4 variables, yet **the frame is 16 bytes** (slot reuse in sibling blocks: `a, b` and `c, d` share the same `-8`/`-16`). In Chapter 6, Phase 1 fixed `frame_size` first and then wrote `subq $16, %rsp`, but in Chapter 7 we just emit the placeholder `subq $0         , %rsp` first, generate the body, track `max_frame_size` during the scope walk, and fill it in at the end with `ftell`/`fseek`. Because the whitespace padding of the placeholder remains, if you look closely at the output you can tell "this is where it was backpatched".

## 7.5.11 What we have built so far

In Chapter 7:

- Introduced the **AST optimization** pass. A concrete example of "a structure where optimization can be added afterward" without touching lexer/parser/codegen.
- Simplified codegen from **two-phase → single-pass** with **backpatching**. We can call `add_local` directly while generating the body, and the `collect_locals` pre-pass is no longer needed.
- Put **block scope** on top of the single pass. `{ int x=1; }{ int x=2; }` goes through, and sibling blocks also reuse stack slots.
- Implemented post-processing on the generated asm with **peephole optimization**.
- With `--no-opt`, you can directly compare optimization before and after. Backpatching and scope are always on.

In the world of tiny-c, "optimization" is minimal, but **it has become a structure where optimization can be inserted afterward**. Real production compilers (GCC/LLVM/clang and so on) develop this idea further and run through dozens or hundreds of optimization passes in order — but each pass has the same shape as tiny-c's `optimize_ast` and `peephole`: "**take an input and return an improved version**". The same goes for backpatching: similar devices show up in other situations as well, such as filling in the relative offset of a forward jump later.

> **Alice**: It used to just return 42, and now recursive `fib` runs.
>
> **Bob**: But the skeleton is still the one from Chapter 1. Read the source code, turn it into a tree, emit assembly. We've just been adding features to that essence.
>
> **Alice**: Ooh.

## Summary

- Optimization is at 2 levels: **on the AST** (constant folding + algebraic simplification) and **on the generated asm** (peephole).
- AST optimization just rewrites `Node *` recursively. `optimize_ast(node)` returns a new (or the same) node.
- Peephole optimization splits the asm into lines and rewrites patterns of 2 adjacent lines.
- **Backpatching**: by accumulating the output in a memory buffer, `ftell`/`fseek` can be used, and the prologue's `subq $N` can be filled in later — this eliminates Phase 1, and codegen becomes single-pass.
- **Block scope**: on top of the single pass, rolling back the head of the locals linked list with `enter_scope` / `exit_scope`. Slot reuse in sibling blocks, with `max_frame_size` holding the backpatch value.
- AST optimization and the peephole can be turned off with `--no-opt`, but backpatching and scope are the structure of codegen itself, so they are always on.
- `lexer.l / parser.y / ast.h / ast.c` are exactly the same as Chapter 6. The differences are in 3 places: `codegen.c` (backpatching + scope), `main.c` (always memstream), and the new `optimize.c`.

## Next

With this, tiny-c is complete. If your goal was to see the mechanisms of a compiler all the way through, it's fine to finish reading here.

If you're interested in a topic one step further, in [Chapter 8 (advanced)](../ch08/00_overview.md) we add pointer arithmetic to this compiler.

---

**Next:** [Chapter 8 (advanced) — Pointer arithmetic](../ch08/00_overview.md)　/　[Back to the top page](../../../README.md)
