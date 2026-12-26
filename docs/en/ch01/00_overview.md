![](../../images/img-1.png)

# Chapter 1 — A Compiler That Just Returns 42

## Introduction — this chapter alone is special

We are going to build **a compiler that handles a tiny subset of the C language**. The goal is to **understand how a compiler works by assembling one with your own hands**. We start with a small compiler and add features as the chapters progress.

The compiler we build in Chapter 1 can compile exactly one kind of program.

```c
int main() {
    return 42;
}
```

It can't even add. It can't use variables. There is no `if` and no `while`. The only thing you can write after `return` is a single integer literal.

Even so, it contains every element a real compiler has.

- Read the source code and break the characters into tokens (**lexical analysis**)
- Understand the structure of the token sequence and assemble it into a tree (**parsing**)
- Walk the tree and output x86 assembly (**code generation**)

Link the output assembly with `gcc` and you get an executable. Its exit code is 42.

From Chapter 2 on, we put flesh on this skeleton. **This skeleton holds up all the way to the end**. That is why Chapter 1 alone is explained in six sections.

| Section | Contents |
|--------|------|
| [1.1](01_regex.md) | Regular expression basics — the minimum you need for flex |
| [1.2](02_flex.md) | Intro to flex + a detailed look at the lexer `lexer.l` |
| [1.3](03_bison.md) | Intro to bison + a detailed look at the parser `parser.y` |
| [1.4](04_ast.md) | What an abstract syntax tree is + a detailed look at `ast.h` / `ast.c` |
| [1.5](05_codegen.md) | A minimum of x86 assembly + a detailed look at `codegen.c` |
| [1.6](06_build.md) | `main.c` and `Makefile` — putting the whole thing together |

In this documentation, one `chNN/` folder is called a **chapter**, one file inside it (such as `01_regex.md`) is a **section**, and a numbered heading inside a section is an **item**. Sections are written like "Section 4.1" and items like "4.1.2", joining the chapter, section and item numbers with dots. Appendices are called "Appendix A", and the headings inside them are numbered like "A.1".


## Try running it first

Source file `test.c`:

```c
int main() {
    return 42;
}
```

Hand it to this compiler, `tinyc`, and x86 assembly comes out.

```bash
$ ./tinyc test.c
  .text
  .globl main
main:
  pushq %rbp
  movq %rsp, %rbp
  movl $42, %eax
  leave
  ret
```

Pass this assembly to `gcc` and it becomes an executable. `gcc` internally calls the linker (a tool that puts programs together) and the assembler (a tool that turns assembly into machine code) for us. What we hand to `gcc` here is not C source but assembly, so `gcc` does no C compiling. `gcc` shows up many times in later chapters too, but its job is assembling and linking. Compiling from C to assembly is done by tinyc, and only tinyc.

```bash
$ ./tinyc test.c > test.s
$ gcc -o test test.s
$ ./test
$ echo $?
42
```

`echo $?` is shell notation that displays the exit code of the previous program. The C source code `return 42;` really did become "a program that ends with exit code 42".


## Peeking inside with `--dump-ast`

tinyc has a `--dump-ast` option. It displays the tree structure the compiler builds internally (the **AST**, Abstract Syntax Tree).

```bash
$ ./tinyc --dump-ast test.c
FUNC_DEF main
  BLOCK
    RETURN
      INT_LIT 42
```

The source code `int main() { return 42; }` has been converted into this tree.

- At the top, "function definition `main`"
- Inside it, "block `{...}`"
- Inside the block, "return statement"
- As the target of the return statement, "integer literal 42"

The compiler first converts the source code into this tree, and then walks the tree to generate assembly. Two stages: **source code → tree → assembly**.

![Correspondence between source code → AST → assembly](../../images/diagrams/en/fig-1-1.svg)

Why go through a tree? As a string, pulling out "the expression after `return`" is a hassle, but with a tree you can just say "the child of the return node" and get it right away. We convert it into a form that is easy to handle inside the compiler.


## The files we will write

Chapter 1 has seven files to write in all.

| File | What it does |
|---------|---------|
| `src/lexer.l` | Turns the source code **string** into a sequence of **tokens** (written in flex) |
| `src/parser.y` | Assembles the token sequence into a **tree (AST)** (written in bison) |
| `src/ast.h` / `src/ast.c` | The type for tree nodes, and the functions that make nodes |
| `src/codegen.h` / `src/codegen.c` | Walks the tree and outputs **assembly** |
| `src/main.c` | Handles command-line arguments and calls all of the above |
| `Makefile` | The steps for building the compiler itself |


## The overall flow

![The pipeline from test.c to test.s](../../images/diagrams/en/fig-1-2.svg)

`lexer.l` and `parser.y` are not C code as they stand. **flex** and **bison** automatically generate C source code (`lex.yy.c`, `parser.tab.c`) from these definition files. Compile the generated C code together with the C code you wrote yourself (`ast.c`, `codegen.c`, `main.c`), and you get an executable called `tinyc`.

To build a compiler, we use another compiler (gcc) and two code-generation tools (flex, bison).


## Prerequisites

- **Basics of the C language**: structs, pointers, functions, `malloc`/`calloc`.
- **Basic shell operations**: `cd`, `make`, `echo`, `./prog`, and so on.

Things we do not assume are explained in this chapter, as much as needed.

- Regular expressions (→ [Section 1.1](01_regex.md))
- How to use flex (→ [Section 1.2](02_flex.md))
- How to use bison (→ [Section 1.3](03_bison.md))
- x86 assembly (→ [Section 1.5](05_codegen.md))


## Environment

The target is **x86-64 Linux**. The generated assembly is x86-64, and the calling convention is the System V AMD64 ABI.

The compiler itself (`tinyc`) builds and runs on Mac (Apple Silicon) and Windows as well. It just spits out assembly "as a string", so it can run anywhere. However, turning the resulting assembly into an executable requires an x86-64 Linux environment (Docker or WSL is the easy way).

If you only want to check the AST with `--dump-ast`, it works in any environment.


## Next

In the next section, 1.1, we cover the basics of **regular expressions**, as much as we use in flex.

---

**Next:** [1.1 Regular Expression Basics](01_regex.md)
