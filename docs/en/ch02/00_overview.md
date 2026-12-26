![](../../images/img-2.png)

# Chapter 2 — Building a Calculator

## Introduction

In Chapter 1 we got a compiler that runs `int main() { return 42; }`. The skeleton is complete. In Chapter 2, we add **arithmetic** to this skeleton.

The goal of this chapter is this.

```c
int main() {
    return 2 + 3 * 4;
}
```

We make a compiler that correctly returns `14` for this (it is `2 + (3*4) = 14`, not `(2+3)*4 = 20`).

The four arithmetic operations (`+ - * / %`), parentheses, and unary minus (`-x`) become available. In short, we realize **a calculator that uses only integers** inside C expressions.

```c
return (10 - 3) * 2 + 100 / 4 % 7;   // works
return -5 + 8;                        // works
return -(2 + 3);                      // works
```

## What changes from Chapter 1

There isn't much to add.

| File | Change |
|---------|------|
| `lexer.l` | Add five tokens, `+ - * / %` |
| `parser.y` | Rewrite the expression grammar as **a hierarchy that represents precedence** |
| `ast.h` / `ast.c` | Add two: `NODE_BINARY`, `NODE_UNARY` |
| `codegen.c` | Add generation for binary and unary operations. Managing intermediate values with the stack appears |
| `main.c` / `Makefile` | **No change** |

There are two new central themes.

- **How the grammar expresses precedence** — how to write `parser.y` so that `2 + 3 * 4` is correctly interpreted as `2 + (3 * 4)`.
- **Managing intermediate values with the stack** — we only use the register `%eax`, so why can complex expressions be calculated?

## Try running it first

Pass a `.c` file to **the `tinyc` we build in this chapter**, and assembly comes out.

```bash
$ cat test.c
int main() {
    return 2 + 3 * 4;
}

$ ./tinyc test.c
  .text
  .globl main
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

Eleven lines including `pushq` `popq` `imull` `addl`. This is the typical form of "assembly that evaluates an expression".

Convert it into an executable and run it, and the exit code is 14.

```bash
$ ./tinyc test.c > test.s
$ gcc -o test test.s
$ ./test ; echo $?
14
```

Peek at the AST with `--dump-ast`, and you can clearly see that the precedence is burned into the shape of the tree.

```bash
$ ./tinyc --dump-ast test.c
FUNC_DEF main
  BLOCK
    RETURN
      BINARY +
        INT_LIT 2
        BINARY *
          INT_LIT 3
          INT_LIT 4
```

The right child of the `+` node is the `*` node. The structure "first calculate `3*4`, then add the result to `2`" is expressed in the shape of the tree.

## Sections in this chapter

| Section | Contents |
|--------|------|
| [2.1](01_precedence.md) | Expressing precedence with the grammar — the hierarchical structure of parser.y |
| [2.2](02_codegen.md) | Managing intermediate values with the stack — binary operations in codegen.c |
| [2.3](03_build.md) | The complete form and diff of every file, then build and run |

Unlike Chapter 1, we don't re-explain the basics of flex, bison, the AST, or x86. We use the tools from Chapter 1 as they are.

## Next

In the next section, 2.1, we look at the mechanism of why `2 + 3 * 4` becomes `2 + (3*4)`, at the level of the grammar.

---

**Next:** [2.1 The Grammar Decides Precedence](01_precedence.md)
