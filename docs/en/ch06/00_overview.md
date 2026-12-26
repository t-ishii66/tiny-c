![](../../images/img-8.png)

# Chapter 6 — Pointers and arrays

## Introduction

Chapter 6 introduces **pointers**, **arrays**, **string literals**, and **global variables**. With these, tiny-c becomes a language in which you can write "Hello, world" via `printf`.

```c
int main() {
    char *s = "hello";
    printf("%s\n", s);
    return 0;
}
```

`*p` and `&x`, `a[i]`, `'a'`, `"hello"`, `int g;` — once we get this far, a good part of the C you are used to works.

## Differences from Chapter 5

| File | Change |
|---------|------|
| `lexer.l` | Add the `&` `[` `]` symbols, the `char` `void` keywords, character literals `'...'`, and string literals `"..."` |
| `parser.y` | `type` rule (`int` `char` `int*` `char*` `void`), global variable declarations at the top level, subscript `a[i]`, unary `&` `*`, character/string literals |
| `ast.h` / `ast.c` | `Type` struct, `NODE_CHAR_LIT` `NODE_STRING_LIT` `NODE_GLOBAL_VAR_DECL` `NODE_INDEX`, extended constructors |
| `codegen.c` | **Introduction of the `gen_addr` function**, the symbol table holds a `Type`, `.bss` output for global variables, `.rodata` output for string literals, size-specific load/store with `movb`/`movsbl`/`movq` |
| `main.c` / `Makefile` | No change |

The new central theme is **"the two faces of lvalue and rvalue"**.

Every expression in C is classified as either an **lvalue** or an **rvalue**:

- **lvalue (left value)** — an expression that denotes a **location in memory**. It has an address and can be written to. `x`, `*p`, `a[i]`, `g` (a global), and so on.
- **rvalue (right value)** — an expression that denotes a **value**. It has no address and can only be read. `42`, `x + 1`, `f()`, `'a'`, and so on.

Historically the names come from "can it be written on the left of `=` / only on the right", but today the essence is **whether it has an address**. Concrete examples:

```c
x = 5;          /* x is an lvalue (the write target), 5 is an rvalue */
y = x + 1;      /* y is an lvalue, x is used in an rvalue context */
*p = 10;        /* *p is an lvalue (the place p points to) */
int *p = &x;   /* &x turns the lvalue of x into an rvalue (an address value) and assigns it to p */
&(x + 1);       /* error: x + 1 is an rvalue, so you cannot take its address */
42 = x;         /* error: 42 is an rvalue, so it cannot be an assignment target */
```

Even the same `x` is an lvalue (the write target) in `x = 5;` and an rvalue (reading a value) in `y = x + 1;` — **how it is treated changes with context**.

So in Chapter 6 we split codegen into two functions:

- **`gen_expr`** — computes an rvalue (puts the value in `%eax`/`%rax`). Exactly the approach used up to Chapter 5.
- **`gen_addr`** — computes the address of an lvalue (puts the address in `%rax`). New in Chapter 6.

The pointer operators `&` and `*` move back and forth between lvalue and rvalue:

- `&x` — takes out the lvalue (address) of x as an rvalue (a value) → call `gen_addr(x)`
- `*p` — the place pointed to by the rvalue of p (the address stored in p) → add a load from that address and you get the value

`&` removes one level of load (the operation that fetches data from an address), and `*` adds one level of load — symmetric operations. This becomes the skeleton of Chapter 6's code generation.

## Run it first

### Hello, world

```bash
$ cat hello.c
int main() {
    char *s = "hello";
    printf("%s\n", s);
    return 0;
}
$ ./tinyc hello.c > hello.s && gcc -o hello hello.s && ./hello
hello
```

### Rewriting a value through a pointer

```bash
$ cat ptr.c
int main() {
    int x = 5;
    int *p = &x;
    *p = 10;
    return x;       // 10
}
```

### Arrays

```bash
$ cat arr.c
int main() {
    int a[5];
    a[0] = 10;
    a[1] = 20;
    a[2] = 30;
    return a[0] + a[1] + a[2];   // 60
}
```

### Global variables

```bash
$ cat g.c
int g;

int set(int v) { g = v; return 0; }

int main() {
    set(42);
    return g;       // 42
}
```

### String processing (a homemade strlen)

```bash
$ cat strlen.c
int strlen(char *s) {
    int n = 0;
    while (s[n] != 0) n = n + 1;
    return n;
}

int main() {
    char *s = "hello";
    return strlen(s);   // 5
}
```

`s[n]` reads one byte at a time, in char units. Because the type of `s` is `char *`, the element size multiplied with the subscript `n` is 1 (it would be 4 for `int *`). However, this only applies when you write it with `[]`; writing `*(s + n)` is a compile error (6.2.4.3).

## The new shape of the AST

Input:

```c
int main() {
    int x = 5;
    int *p = &x;
    *p = 10;
    return x;
}
```

AST:

```
PROGRAM
  FUNC_DEF main
    BLOCK
      VAR_DECL x : int
        INT_LIT 5
      VAR_DECL p : int*
        UNARY &
          IDENT x
      EXPR_STMT
        ASSIGN
          UNARY *
            IDENT p
          INT_LIT 10
      RETURN
        IDENT x
```

`Type` information now rides on the nodes (`x : int`, `p : int*`). `UNARY &` and `UNARY *` are the AST representation of pointer operations. In the AST for `*p = 10`, a `UNARY *` stands on the left of `ASSIGN` — this is "`*p` as an lvalue".

## Sections in this chapter

| Section | Contents |
|--------|------|
| [6.1](01_types.md) | Adding types and grammar — the `Type` struct, `int*`/`char*` types, subscript `[]`, unary `&` `*`, char/string literals, global declarations |
| [6.2](02_lvalue.md) | lvalue and rvalue — the `gen_addr` function, the symmetry of `&` and `*`, array decay |
| [6.3](03_globals_strings.md) | Global variables and string literals — `.bss` and `.rodata`, size-specific load/store |
| [6.4](04_build.md) | Complete form and diffs of all files, Hello, world demo |

## Next

In Section 6.1, we bring the **concept of types** into tiny-c for the first time. Until now every variable was implicitly `int`, but from Chapter 6 on we need to distinguish `char`, `int*`, `char*`, and `int[N]`. We look at the Type struct and the related grammar and AST changes.

---

**Next:** [6.1 Adding types and grammar](01_types.md)
