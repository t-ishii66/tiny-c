![](../../images/img-7.png)

# Chapter 5 — Calling and Defining Functions

## Introduction

Chapter 5 deals with **multiple functions**, arguments, function calls, and **recursion**.

```c
int fact(int n) {
    if (n <= 1) return 1;
    return n * fact(n - 1);
}

int main() {
    return fact(5);     // 120
}
```

`fact` calls itself ── this is recursion. As long as the prologue, the epilogue, and the stack frame work correctly, recursion **just works naturally**.

## Differences from Chapter 4

| File | Change |
|---------|------|
| `lexer.l` | Add the comma `,` (for argument lists) |
| `parser.y` | The program becomes a sequence of function definitions. Function definitions with parameters, function call expressions |
| `ast.h` / `ast.c` | Add `NODE_PROGRAM`, `NODE_CALL`, and the `params`/`args` fields |
| `codegen.c` | Change to register passing following the **System V AMD64 ABI**, **16-byte alignment**, and reserving the local area in advance (pre-pass) |
| `main.c` / `Makefile` | No changes |

There are two new central themes.

- **The "contract" called a calling convention** ── how the caller and the callee agree on how registers are used.
- **Why recursion works naturally** ── as long as the prologue/epilogue and the stack frame work correctly, there is nothing special about calling yourself.

## Try it first

### A function with arguments

```bash
$ cat test.c
int add(int a, int b) {
    return a + b;
}
int main() {
    return add(3, 4);
}

$ ./tinyc test.c > test.s && gcc -o test test.s && ./test; echo $?
7
```

### Recursion: factorial

```bash
$ cat test.c
int fact(int n) {
    if (n <= 1) return 1;
    return n * fact(n - 1);
}
int main() {
    return fact(5);
}

$ ./tinyc test.c > test.s && gcc -o test test.s && ./test; echo $?
120
```

### Mutual recursion

```bash
$ cat test.c
int is_even(int n) {
    if (n == 0) return 1;
    return is_odd(n - 1);
}
int is_odd(int n) {
    if (n == 0) return 0;
    return is_even(n - 1);
}
int main() {
    return is_even(10);  // 1
}
```

`is_even` calls `is_odd`, and `is_odd` calls `is_even`. tiny-c doesn't require declarations (prototypes), so it works even with a forward reference (more on this later).

## The new shape of the AST

Input:

```c
int add(int a, int b) { return a + b; }
int main() { return add(3, 4); }
```

AST:

```
PROGRAM                      ← new: a list of function definitions
  FUNC_DEF add
    PARAM a                  ← new: a parameter name
    PARAM b
    BLOCK
      RETURN
        BINARY +
          IDENT a
          IDENT b
  FUNC_DEF main
    BLOCK
      RETURN
        CALL add             ← new: a function call
          INT_LIT 3
          INT_LIT 4
```

Instead of the previous `Node *program = func_def`, we now have a `PROGRAM` node holding multiple functions. A `CALL` node has a function name and an argument list.

## Sections

| Section | Contents |
|--------|------|
| [5.1](01_grammar.md) | Grammar and AST additions — multiple functions, parameters, function calls |
| [5.2](02_abi.md) | System V AMD64 ABI — argument registers, return values, preservation rules, 16-byte alignment |
| [5.3](03_frame.md) | Redesigning the stack frame — reserving in advance (pre-pass), spilling parameters |
| [5.4](04_call.md) | Codegen for function calls — set up the arguments, keep the alignment, and call |
| [5.5](05_build.md) | Complete form and diffs of every file; build and run recursion |

## Next

In Section 5.1 we look at the grammar for multiple functions, argument lists, and function call expressions.

---

**Next:** [5.1 Grammar and AST](01_grammar.md)
