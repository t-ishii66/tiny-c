---
title: "tiny-c — An Educational C Compiler in 1500 Lines"
description: "A tutorial that builds a C compiler from scratch in 7 chapters. A small C compiler written in about 1500 lines of C. Explains lexical analysis and parsing with flex/bison, the AST, x86-64 assembly generation, the System V AMD64 ABI, pointers, arrays, recursion, printf, block scope, constant folding, peephole optimization, and backpatching. Free, open source, in Japanese and English."
keywords: "C compiler, build your own compiler, compiler from scratch, educational C compiler, homemade compiler, C language compiler, compiler tutorial, introduction to compilers, compiler implementation, x86-64 assembly, x86-64 Linux, lexer, parser, lexical analysis, parsing, abstract syntax tree, AST, code generation, codegen, flex, bison, LALR, recursive descent, System V AMD64 ABI, calling convention, stack frame, lvalue rvalue, pointers, arrays, global variables, string literals, function calls, recursion, printf, block scope, constant folding, algebraic simplification, peephole optimization, backpatching, compiler construction, programming language implementation, learning compilers, compiler design"
permalink: /
---

<img src="docs/images/top.png" width="800" alt="tiny-c — an educational C compiler that compiles a subset of C to x86-64 assembly">

# tiny-c — An Educational C Compiler in 1500 Lines

**English** | [日本語](README-jp.md)

> 📖 To read the documentation in a nicer layout, see the **GitHub Pages** version: <https://t-ishii66.github.io/tiny-c/>

**tiny-c** is an **educational C compiler** that compiles a small subset of the C language to **x86-64 assembly**.

The compiler's source code is written in **about 1500 lines of C**, and the documentation has been prepared so that tiny-c can be understood with knowledge of C alone. It's structured so that **just by reading in order from Chapter 1, you can grasp the roughly 1500 lines of code line by line**.

"**I want to try making a C compiler with my own hands**," "I want to know how the **lexer / parser / codegen** connect," "I want to see how variables, pointers, function calls, and recursion are translated into **x86-64 assembly**" ── this is a **build-your-own-compiler tutorial** for people like that. The topics covered go from **lexical analysis with flex**, **parsing with bison**, building the **abstract syntax tree (AST)**, **code generation**, the calling convention of the **System V AMD64 ABI**, handling **lvalue/rvalue**, **stack frames**, **block scope**, **constant folding**, **peephole optimization**, all the way to **backpatching**.

## What it can do

```c
int fib(int n) {
    if (n <= 1) { return n; }
    return fib(n - 1) + fib(n - 2);
}

int main() {
    return fib(10);   // → 55
}
```

tiny-c compiles this code to x86-64 assembly. It supports recursion, loops, pointers, arrays, and function calls.

## Documentation

The main product of this project is the documentation. Each chapter presents **a small compiler that fully works**, and as the chapters progress, language features are added and the compiler grows. The main part has 7 chapters, and Chapter 8 is advanced. There are also three appendices.

| Chapter | What it can compile | Focus |
|---|------|------|
| [Chapter 1 — A compiler that just returns 42](docs/en/ch01/00_overview.md) | `int main() { return 42; }` | The foundation of the whole pipeline (lexer→parser→AST→codegen→build) |
| [Chapter 2 — Building a calculator](docs/en/ch02/00_overview.md) | `return 2 + 3 * 4;` (the four arithmetic operations and precedence) | How the grammar expresses precedence, managing intermediate values with the stack |
| [Chapter 3 — Variables](docs/en/ch03/00_overview.md) | `int x = 1; int y = 2; return x + y;` | Variables realized as addresses in the stack frame, the symbol table |
| [Chapter 4 — Branches and loops](docs/en/ch04/00_overview.md) | `if/else`, `while`, and comparison operators (computing factorials, etc.) | The CPU only knows conditional jumps, label generation |
| [Chapter 5 — Calling and making functions](docs/en/ch05/00_overview.md) | Function definitions, arguments, recursion, calling external functions (such as `putchar`) | System V AMD64 ABI, passing in registers, 16-byte stack alignment |
| [Chapter 6 — Pointers and arrays](docs/en/ch06/00_overview.md) | `char *s = "hello"; printf("%s\n", s);`, pointers, arrays, global variables | The two faces of lvalue/rvalue, the `gen_addr` function, the symmetry of `&` and `*` |
| [Chapter 7 — Optimization, backpatching, scope](docs/en/ch07/00_overview.md) | `{ int x=1; }{ int x=2; }` (block scope) | AST optimization (constant folding + algebraic simplification), backpatching removes Phase 1 and makes codegen single-pass, block scope on top of that (rewinding `locals` + slot reuse), peephole optimization |
| [Chapter 8 (advanced) — Pointer arithmetic](docs/en/ch08/00_overview.md) | `p + i`, `p - q`, `p < q` (loops that advance a pointer with `while (p < end)`, etc.) | Even for the same operator, look at the types and change the instructions. Pointer arithmetic that multiplies by the element size and computes in 64 bits, and 64-bit pointer comparison |
| [Appendix A — AST nodes, `struct Node`](docs/en/appendix/a_node.md) | ─ | For each very short piece of code, shows in figures the tree the parser builds. Which fields each of the 18 kinds of node uses, `NodeList`, the kinds each codegen function receives |
| [Appendix B — The symbol table `LVar` and the type `Type`](docs/en/appendix/b_symtab.md) | ─ | For each very short piece of code, shows in figures the chain of `LVar`s and the stack frame. Local variables, formal parameters, global variables, rewinding and slot reuse in block scope, `Node` and `LVar` pointing to the same `Type`, the table of string literals `StrLit` |
| [Appendix C — `%union` and the value stack](docs/en/appendix/c_union.md) | ─ | For each very short piece of code, shows in figures the values the lexer passes in `yylval`, and `$1` to `$$` at the moment a rule is complete. The memory layout of `%union`, symbols that have values and symbols that don't |

Each chapter is split into a `docs/en/chNN/` folder, starting from `00_overview.md` and made up of multiple sub-files, `01_*.md` `02_*.md` .... The source code for each chapter is placed under `steps/chNN/`, kept as a minimal setup that can actually be built and run. The final form of tiny-c is in **`steps/ch07/src/`**, and the top-level `Makefile` builds it directly. Chapter 8 is advanced, and `steps/ch08/src/`, which sits on top of the Chapter 7 compiler, is built separately (`make test-ch08`).

## Build and run

Prerequisites: gcc, flex, bison, make

```bash
make                    # build
./tinyc hello.c         # output assembly to stdout
./tinyc --dump-ast hello.c  # display the AST

# make an executable (x86-64 Linux)
./tinyc hello.c > hello.s
gcc -o hello hello.s
./hello
```

## Tests

```bash
make test        # cases 01-07 with the Chapter 7 tinyc
make test-ch08   # cases 01-08 with the Chapter 8 tinyc
```

The feature-check sources under `test/cases/*.c` are compiled to assembly with `./tinyc` in order, and the result of each file is verified. The format is to write `// expect: <exit code>` or `// output: <stdout>` as a comment at the top of each test case, and check that the result matches it.

- **On x86-64 Linux**: the assembly is linked and run with `gcc`, and the exit code and stdout are compared too.
- **On other environments** (Mac, etc.): running is skipped, and only "whether assembly generation succeeds" is checked.

The cases are organized by feature with chapter-number prefixes (`01_*.c` to `08_*.c`).

## Supported grammar

| Feature | Examples |
|------|-----|
| Types | `int`, `char`, `void`, `int*`, `char*` |
| Literals | `42`, `'a'`, `"hello"` |
| Operators | `+` `-` `*` `/` `%` `==` `!=` `<` `<=` `>` `>=` `!` `-`(unary) `&` `*`(dereference) |
| Control structures | `if`/`else`, `while` |
| Functions | Definition and call (up to 6 arguments) |
| Variables | Local (initializer required), global |
| Arrays | 1-dimensional only (`int a[10];`) |
| Pointers | 1 level only (`int *p`) |

Features deliberately excluded: `for`, `switch`, `&&`, `||`, structs, pointer arithmetic (`p + i`; write `a[i]`), float, preprocessor, etc.



## Credits

- Concept: t-ishii66 (studied physics at university; systems engineer; struggling with English conversation)
- Structure: t-ishii66
- Coding: Claude Opus 5.5
- Documentation: Claude Opus 5.5, t-ishii66
- Code review: t-ishii66
- Documentation review: t-ishii66
- Illustrations: ChatGPT 6.1
- Release date: 2026/12/26
- Version: 1.1.0
- Copyright(C)2026 t-ishii66. All rights reserved.




<img src="docs/images/img-9.png" width="800">
