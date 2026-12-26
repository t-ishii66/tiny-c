![](../../images/img-5.png)

# Chapter 3 — Variables

## Introduction

Chapter 3 introduces **variables**.

```c
int main() {
    int x = 1;
    int y = 2;
    return x + y;
}
```

We bind values to the names `x` and `y`, and can read them back later by those names. Assignment becomes possible too.

```c
int main() {
    int x = 10;
    x = x + 5;
    return x;        // 15
}
```

## Differences from Chapter 2

| File | Change |
|---------|------|
| `lexer.l` | Add the `=` token (1 line) |
| `parser.y` | Add `var_decl`, `expr_stmt`, `assign`, and `IDENT` to expr |
| `ast.h` / `ast.c` | Add `NODE_IDENT`, `NODE_ASSIGN`, `NODE_VAR_DECL`, `NODE_EXPR_STMT` |
| `codegen.c` | Introduce a **symbol table** (name → stack offset). Add generation for the 4 new nodes |
| `main.c` / `Makefile` | No changes |

The new central theme is **"turning names into addresses on the stack"** ── that's all.

A variable is really a place in memory. The name `x` is a label for humans; all the CPU sees is addresses. The compiler's job is to build the **name → address** conversion table (the symbol table).

## Try it first

```bash
$ cat test.c
int main() {
    int x = 1;
    int y = 2;
    return x + y;
}

$ ./tinyc --dump-ast test.c
FUNC_DEF main
  BLOCK
    VAR_DECL x
      INT_LIT 1
    VAR_DECL y
      INT_LIT 2
    RETURN
      BINARY +
        IDENT x
        IDENT y
```

An AST with three statements in a row. A `VAR_DECL` node means "create a variable", and an `IDENT` node means "read a variable".

```bash
$ ./tinyc test.c
  .text
  .globl main
main:
  pushq %rbp
  movq %rsp, %rbp
  subq $8, %rsp                  # space for x
  movl $1, %eax
  movl %eax, -8(%rbp)            # x = 1
  subq $8, %rsp                  # space for y
  movl $2, %eax
  movl %eax, -16(%rbp)           # y = 2
  movl -16(%rbp), %eax           # eax = y
  pushq %rax
  movl -8(%rbp), %eax            # eax = x
  popq %rcx
  addl %ecx, %eax                # eax = x + y
  leave
  ret

$ ./tinyc test.c > test.s && gcc -o test test.s && ./test; echo $?
3
```

`-8(%rbp)` and `-16(%rbp)` mean "the place -8 bytes from `%rbp`" and "the place -16 bytes from it" ── they point to **addresses on the stack**. The stack ends up laid out like this:

![The stack frame holding x and y](../../images/diagrams/en/fig-3-1.svg)

The x86-64 stack **grows downward (toward lower addresses)**. `subq $8, %rsp` reserves that free space one slot at a time, and each variable is assigned a fixed address such as `-8(%rbp)` or `-16(%rbp)`. How the compiler builds the mapping between addresses and names is what this chapter is about.

## Sections

| Section | Contents |
|--------|------|
| [3.1](01_grammar.md) | Grammar additions — `var_decl`, `assign`, and `IDENT` in expressions |
| [3.2](02_codegen.md) | The stack frame and the symbol table — turning names into offsets |
| [3.3](03_build.md) | Complete form and diffs of every file; build and run |

## Next

In Section 3.1 we look at the `int x = expr;` statement, assignment expressions, and using identifiers in expressions.

---

**Next:** [3.1 Grammar additions](01_grammar.md)
