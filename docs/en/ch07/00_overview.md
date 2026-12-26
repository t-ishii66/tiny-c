![](../../images/img-6.png)

# Chapter 7 — Optimization, backpatching, scope

## Introduction

The assembly from Chapter 1 through Chapter 6 has a lot of waste.

In addition, codegen up to Chapter 6 was **two-phase** (collect_locals → gen_stmt). The `subq $N, %rsp` in the prologue can't be written until N (the frame size) is determined, so the procedure was to walk the AST once first to fix N, and then output the body.

In Chapter 7, we solve these 2 "problems" together. The key is to **accumulate the assembly output in a memory buffer**. With just this:

| Theme | Contents | Relation to the buffer |
|------|------|----------------|
| **AST optimization** (Section 7.1)| constant folding + algebraic simplification | not used directly (completes on the AST) |
| **Backpatching** (Section 7.2, required)| fill in the prologue's `subq $N` afterward → codegen becomes single-pass | `ftell` / `fseek` on the buffer |
| **Block scope** (Section 7.3)| as a by-product of going single-pass, `{ int x=1; }{ int x=2; }` now goes through | not used directly (rides on the flow of codegen) |
| **Peephole optimization** (Section 7.4)| look over the generated asm and rewrite adjacent instructions | reads the buffer's contents and re-outputs |

Backpatching and optimization are **different things**. Backpatching is a device to simplify the structure of codegen, and the contents of the output code do not change. Optimization actually makes the code shorter. What `--no-opt` can turn off is only the AST optimization and the peephole; **backpatching is always on**. Block scope is an addition of a language feature.

In Chapter 1 through Chapter 6 we built "the insides of a compiler (lexer → parser → AST → codegen)" all the way through, but in Chapter 7:

![The Chapter 7 pipeline](../../images/diagrams/en/fig-7-1.svg)

The asm is written to a memory buffer, cleaned up by the peephole, and then flows out to stdout. Backpatching is also done on the same buffer.

## A sample of the effect

The compiled result of `return 2 + 3 * 4;`:

**Without optimization** (13 lines)

```asm
main:
  pushq %rbp
  movq %rsp, %rbp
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
```

**With optimization** (5 lines)

```asm
main:
  pushq %rbp
  movq %rsp, %rbp
  movl $14, %eax
  leave
  ret
```

This is the result of `2 + 3 * 4` being **folded to 14 at compile time**, and on top of that the dead code of the implicit `return` at the end being removed. The number of instructions executed goes down too.

`printf("hello\n")` as well:

**Without optimization**: `pushq %rax; popq %rdi` remains.
**With optimization**: it is replaced by the single instruction `movq %rax, %rdi`, and the dead code at the end disappears too.

## Differences from Chapter 6

| File | Change |
|---------|------|
| `lexer.l` / `parser.y` / `ast.h` / `ast.c` | **No change** |
| `codegen.c` | **Two-phase → single-pass** (`collect_locals` removed), backpatch the prologue with `ftell`/`fseek`, block scope added (`enter_scope` / `exit_scope`)|
| `optimize.h` / `optimize.c` | **New** — the 2 functions `optimize_ast` and `peephole` |
| `main.c` | Always uses `open_memstream`, supports `--no-opt`, passes through the peephole |
| `Makefile` | Adds `optimize.c` to the build |

Optimization (AST + peephole) is inserted before and after codegen as **completely separate passes**. Backpatching is an **improvement of codegen's internal structure**; seen from outside, two phases have just become one — the output code is the same as Chapter 6. Block scope is **an addition of a language feature**, and it rides on naturally because backpatching made things single-pass.

## Usage

```bash
$ ./tinyc test.c              # with optimization (default)
$ ./tinyc --no-opt test.c     # without optimization (for comparison)
$ ./tinyc --dump-ast test.c   # show the AST after optimization
$ ./tinyc --no-opt --dump-ast test.c  # show the AST before optimization
```

Because there is a `--no-opt` option, you can compare before and after directly. The Chapter 7 docs show the demos in this form.

## Sections in this chapter

| Section | Contents |
|--------|------|
| [7.1](01_const_fold.md) | AST-level optimization — constant folding + algebraic simplification |
| [7.2](02_backpatch.md) | Eliminating Phase 1 with backpatching — fill in the prologue's `subq $N` afterward and make codegen single-pass |
| [7.3](03_scope.md) | Block scope — rides on naturally thanks to going single-pass; rolling back the head of the locals linked list (with slot reuse) |
| [7.4](04_peephole.md) | Peephole optimization — look over the generated asm and rewrite it |
| [7.5](05_build.md) | Diffs of all files, build, comparison before and after optimization |

## Next

In Section 7.1, we look at the contents of AST optimization. Why `2 + 3 * 4` becomes `14` before it is passed to codegen, and why `x + 0` turns into just `x` — the mechanism is a single small recursive function.

---

**Next:** [7.1 AST-level optimization (constant folding + algebraic simplification)](01_const_fold.md)
