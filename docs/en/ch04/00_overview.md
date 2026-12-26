![](../../images/img-4.png)

# Chapter 4 — Branches and Loops

## Introduction

Chapter 4 introduces **`if/else`** and **`while`**. With these we can write something that deserves to be called an "algorithm". For example, code that computes `5! = 120`:

```c
int main() {
    int n = 5;
    int result = 1;
    while (n > 1) {
        result = result * n;
        n = n - 1;
    }
    return result;
}
```

Branching with `if`:

```c
int main() {
    int x = 10;
    if (x == 10) {
        return 100;
    } else {
        return 0;
    }
}
```

## Differences from Chapter 3

| File | Change |
|---------|------|
| `lexer.l` | Add the keywords `if` `else` `while`, the comparison operators `< <= > >= == !=`, and `!` |
| `parser.y` | Add `if`, `while`, and block statements to stmt. Add `equality` and `relational` to expressions. `%expect 1` for dangling-else |
| `ast.h` / `ast.c` | Add `NODE_IF` and `NODE_WHILE`. Change `op` from `char` to `int`, and define `OP_LE` `OP_GE` `OP_EQ` `OP_NE` |
| `codegen.c` | Introduce **label generation** and **conditional jumps**. Comparisons use `cmpl` + `setcc`. `!` works the same way |
| `main.c` / `Makefile` | No changes |

The new central theme: **the CPU knows only conditional jumps**.

At the CPU level, both `if` and `while` are nothing more than "compute a condition, and jump somewhere else depending on the result". The compiler's job is to translate the high-level structure of the source code into a combination of jumps and labels.

## Try it first

```bash
$ cat test.c
int main() {
    int n = 5;
    int result = 1;
    while (n > 1) {
        result = result * n;
        n = n - 1;
    }
    return result;
}

$ ./tinyc test.c > test.s && gcc -o test test.s && ./test; echo $?
120
```

The computation of `5! = 120` works.

If we peek at the AST with `--dump-ast`, we can see the structure of the while and the if.

```bash
$ ./tinyc --dump-ast test.c
FUNC_DEF main
  BLOCK
    VAR_DECL n
      INT_LIT 5
    VAR_DECL result
      INT_LIT 1
    WHILE
      BINARY >
        IDENT n
        INT_LIT 1
      BLOCK
        EXPR_STMT
          ASSIGN
            IDENT result
            BINARY *
              IDENT result
              IDENT n
        EXPR_STMT
          ASSIGN
            IDENT n
            BINARY -
              IDENT n
              INT_LIT 1
    RETURN
      IDENT result
```

A `WHILE` node has two children: "the condition and the body". The AST hierarchy directly represents "the nesting of control". In the generated assembly, labels (like `.Lbegin_0` and `.Lendwhile_0`) and conditional jumps (`je`) appear.

## Sections

| Section | Contents |
|--------|------|
| [4.1](01_grammar.md) | Grammar additions — the comparison operator levels, if/while/block statements, dangling-else |
| [4.2](02_compare.md) | Codegen for comparisons and logical negation — `cmpl` + `setcc` |
| [4.3](03_control.md) | Codegen for if and while — labels and conditional jumps |
| [4.4](04_build.md) | Complete form and diffs of every file; build and run |

## Next

In Section 4.1 we look at the comparison operator levels, the `if`, `while`, and `{ ... }` statements, and how to deal with dangling-else.

---

**Next:** [4.1 Grammar additions](01_grammar.md)
