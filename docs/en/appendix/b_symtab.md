![](../../images/play-appendix-b-sorting.png)

# Appendix B — The symbol table `LVar` and the type `Type`

Every time codegen sees a variable name, it looks up the symbol table and learns "where on the stack that variable is, and what type it is." One entry of that is an `LVar`, and what represents a type is `Type`. String literals are also registered, one entry each, in a table called `StrLit`.

In this appendix, for each very short piece of code, we show in figures the chain of `LVar`s that codegen builds and what the stack frame looks like. What we cover is the final form of Chapter 7 (`steps/ch07/src/`).

## B.1 How to read the figures

`struct Type` is in `ast.h`, and `struct LVar` and `struct StrLit` are in `codegen.c`. `LVar` and `StrLit` are used only inside codegen, and are not pointed to from the AST.

```c
/* ast.h */
struct Type {
    int is_pointer;   /* 1 if a pointer */
    int is_array;     /* 1 if an array */
    int base_size;    /* 1 (char) or 4 (int) */
    int array_size;   /* number of elements of the array */
};

/* codegen.c */
struct LVar {
    char *name;       /* variable name */
    int offset;       /* -offset(%rbp) is where the variable is */
    Type *type;       /* type of the variable */
    int is_global;    /* 1 if a global variable */
    LVar *next;       /* the next LVar. NULL if last */
};

struct StrLit {
    char *str;        /* contents of the string */
    int len;          /* number of bytes (including the final \0) */
    int label;        /* the number of .LS0, .LS1 */
    StrLit *next;     /* the next StrLit. NULL if last */
};

static LVar *locals;   /* head of the chain of currently visible local variables */
static LVar *globals;  /* head of the chain of global variables */
static StrLit *strs;   /* head of the chain of string literals */
```

Both `LVar` and `StrLit` are made into chains linked by `next`. `locals`, `globals`, and `strs` each point to the head of their chain. `LVar` is used in B.3 to B.5, and `StrLit` in B.6.

![How to read the figures: the top row shows the parts. A purple box is an LVar (one variable), a green box is a Type (one type), a pink box is a StrLit (one string literal), and a blue frame is one 8-byte slot of the stack, with the blue text on its left being the position from %rbp. The bottom row shows the static variables locals, globals, and strs in codegen.c, which point to the heads of a chain of LVar, a chain of LVar, and a chain of StrLit, respectively](../../images/diagrams/en/fig-B-1.svg)

- A box shows all the fields of that struct. ● is a pointer, and the arrow is what it points to.
- The `type` of an `LVar` is a pointer to a `Type`, but in B.3 and B.4 we don't draw where the arrow goes; we write the name of the type, like `int` or `char *`.
- In the stack frame, `%rbp` is at the top (the side with larger addresses), and the slots line up downward, 8 bytes each (3.2.2).

## B.2 Types

![The Type of int x, int *p, int a[5], char c, char *s, char b[8]. int has base_size 4, char has base_size 1. A pointer has is_pointer 1, an array has is_array 1 and array_size. Under each box is the value when that Type is passed to type_size: 4, 8, 20, 1, 8, 8 respectively](../../images/diagrams/en/fig-B-2.svg)

A `Type` is made, one at a time, when the parser reads the type part of a declaration (`int`, `char *`, and so on) (6.1.3).

- `base_size` tells whether it's `int` or `char`. For pointers and arrays, it is the size of **one element pointed to**. This is the width that `*p` and `a[i]` read and write.
- The size of the variable itself is not held in a field of `Type`. The function `type_size` in `ast.c` computes it from the 4 fields each time. A pointer is always 8 (because it's an address), and an array is `base_size` × `array_size`. The `type_size(t)` under a box in the figure is the value returned when that `Type` is passed as `t`.

```c
/* ast.c */
int type_size(Type *t) {
    if (!t) return 8;                                     /* a precaution for when there's no type. tiny-c never gets here */
    if (t->is_pointer) return 8;                          /* a pointer is an address, so 8 */
    if (t->is_array) return t->base_size * t->array_size; /* an array is 1 element × number of elements */
    return t->base_size;                                  /* int is 4, char is 1 */
}
```

## B.3 Local variables

### B.3.1 One variable

![After int x = 1;. locals points to LVar x (offset 8, type int, is_global 0, next NULL). offset 8 means the -8(%rbp) slot of the stack frame](../../images/diagrams/en/fig-B-3.svg)

When it sees `int x = 1;`, codegen's `add_local` makes one `LVar` and links it to the head of the `locals` chain. If `offset` is 8, the place of `x` is `-8(%rbp)`. From then on, each time `x` appears in an expression, `find_var` finds this `LVar`, and the address is computed with `leaq -8(%rbp), %rax` (6.2.4.1).

> **Alice**: `offset` is 8, but the place is `-8(%rbp)`? Where did the minus go?
>
> **Bob**: `offset` just remembers "how many bytes down from %rbp." The minus gets attached when it's used.
>
> **Alice**: So it's like pressing B8 in the elevator.

### B.3.2 Two variables

![After int x = 1; int y = 2;. locals → y (offset 16) → x (offset 8) → NULL. In the frame, -8(%rbp) is x and -16(%rbp) is y](../../images/diagrams/en/fig-B-4.svg)

- A new variable goes at the **head** of the chain. Following it in order from `locals`, the variable declared later is found first.
- `offset` is the total of the bytes allocated so far (`frame_size`). The first is 8, the second is 16.

### B.3.3 Variables of different types

![After int x = 1; char *p = "hi"; int a[5];. locals → a (offset 40, int[5]) → p (offset 16, char *) → x (offset 8, int). In the frame, x is 8 bytes, p is 8 bytes, a is 24 bytes, and a[0] is at the very bottom, -40(%rbp)](../../images/diagrams/en/fig-B-5.svg)

The size of a slot is the value of `type_size` rounded up to a multiple of 8. `int` is 4 bytes but uses an 8-byte slot, and `int a[5]` rounds 20 bytes up to 24 bytes.

The `offset` of an array points to the **very bottom** of the array (the place with the smallest address). That's `a[0]`, and `a[1]` onward line up upward (toward larger addresses).

### B.3.4 Formal parameters

![After the declaration of x in int f(int a, char *s) { int x = 1; ... }. locals → x (offset 24) → s (offset 16, char *) → a (offset 8). In the frame, a is written from %edi and s from %rsi](../../images/diagrams/en/fig-B-6.svg)

Formal parameters also become `LVar`s, just like ordinary local variables. `gen_func` does `add_local` for the formal parameters in order from the left before the body, so `a` is 8 and `s` is 16. Right after that, it writes the values passed in registers into their own slots (5.3.4).

### B.3.5 Global variables

![After the declaration of x in int g; int main() { int x = 1; return g + x; }. globals → g (offset 0, is_global 1), locals → x (offset 8). g is placed in .bss and referred to by name as g(%rip). x is at -8(%rbp) in the frame](../../images/diagrams/en/fig-B-7.svg)

- Global variables go in a separate chain, `globals`. Before processing the functions, `codegen` registers all the global variables in the program.
- An `LVar` with `is_global` 1 doesn't use `offset`. Its place is not the stack but `.bss`, and its address is computed by name, as in `leaq g(%rip), %rax` (Section 6.3).
- `find_var` searches `locals` first and `globals` after. If there's the same name, the local variable wins.

## B.4 Block scope (Chapter 7)

Scope is the mechanism that decides "which variable does this name mean." Even if you write the same `x`, the variable it points to changes depending on which block you wrote it in. In the following program, at the 5 places (① to ⑤) where `x` is written, the `x` that is found keeps switching.

```c
int x;                    /* the global x */
int main() {
    x = 1;                /* ① */
    {
        int x = 20;
        x = x + 1;        /* ② */
        {
            int x = 300;
            x = x + 1;    /* ③ */
        }
        x = x + 1;        /* ④ */
    }
    return x;             /* ⑤ returns 1 */
}
```

In the figures below, the ▶ on the left is the line currently being processed. On the right we draw the `locals` and `globals` chains, and the `LVar` found when searching for `x` is circled with an orange frame. When searching, the `locals` chain is followed from the head, and if not found, the `globals` chain is followed. The box at the bottom is the instruction codegen emits at that point for the address of `x`.

### B.4.1 ① Outside the block

![At ① x = 1;. locals is NULL. globals → the global x (is_global 1). The global x is found, and leaq x(%rip), %rax is emitted](../../images/diagrams/en/fig-B-8.svg)

There are no local variables yet. Since `locals` is `NULL`, the global `x` is found in the `globals` chain.

### B.4.2 ② Entering the block

![At x = x + 1; inside the block in ②. locals → the block's x (offset 8). The block's x is found, and leaq -8(%rbp), %rax is emitted. The global x is not followed](../../images/diagrams/en/fig-B-9.svg)

With `int x = 20;`, the block's `x` is attached to the `locals` chain. Since it's found in the `locals` chain, the search doesn't go as far as `globals`. The global `x` hasn't disappeared; it's only **hidden**.

### B.4.3 ③ A block one level further in

![At x = x + 1; in the inner block in ③. locals → the inner x (offset 16) → the block's x (offset 8). scope_top[3] points to the block's x. The inner x at the head is found, and leaq -16(%rbp), %rax is emitted](../../images/diagrams/en/fig-B-10.svg)

When entering the inner `{`, the head of the chain at that moment (the block's `x`) is remembered in `scope_top[3]`. With `int x = 300;`, the inner `x` is attached to the head of the chain. Since the search starts from the head, the inner `x` is found first, and the block's `x` is hidden behind it.

### B.4.4 ④ Leaving the inner block

![At x = x + 1; after leaving the inner block in ④. locals skips the inner x and points directly to the block's x. The inner x can't be reached from anywhere. The block's x is found, and leaq -8(%rbp), %rax is emitted](../../images/diagrams/en/fig-B-11.svg)

At `}`, `locals` is put back to `scope_top[3]` (the block's `x`), which was remembered in ③. The inner `x` can no longer be reached from the chain, and the same block's `x` as in ② is found.

### B.4.5 ⑤ Leaving the outer block too

![At ⑤ return x;. locals is back to NULL, and the block's x can't be reached from anywhere. The global x is found, and leaq x(%rip), %rax is emitted](../../images/diagrams/en/fig-B-12.svg)

At the outer `}`, `locals` goes back to `NULL`, as before entering the block, and the same global `x` as in ① is found. What was added to in ② through ④ was the local variable `x`, so the global `x` stays 1. This program returns 1.

### B.4.6 Sibling blocks reuse slots

Leaving a scope also puts `frame_size` back, so blocks side by side reuse the same slots.

```c
int main() {
    int x = 1;
    { int a = 2; }
    { int b = 3; }
    return x;
}
```

![Inside the second block. locals → b (offset 16) → x. scope_top[2] points to x. b uses the same -16(%rbp) slot as a in the first block. frame_size = 16, max_frame_size = 16](../../images/diagrams/en/fig-B-13.svg)

By the time the first block is left, `frame_size` is back to 8. The second block's `int b` counts from 8, so it gets the same `offset`, 16, as `a`. Even with 3 variables, 16 bytes of frame is enough.

## B.5 `Node` and `LVar` point to the same `Type`

![For char *p = "hi";. The type of the NODE_VAR_DECL that the parser builds and the type of the LVar that codegen's add_local makes point to the same Type (is_pointer 1, base_size 1). The expr of NODE_VAR_DECL points to NODE_STRING_LIT](../../images/diagrams/en/fig-B-14.svg)

The one that makes the `Type` is the parser, which puts it in the `type` of `NODE_VAR_DECL` (A.3.2 in Appendix A). When codegen processes that declaration, it copies the same pointer into the `type` of the `LVar`. The `Type` stays as one, and is pointed to from 2 places.

The type of an expression that isn't a variable is not in the symbol table. codegen's `expr_type` finds it from the shape of the expression (6.1.10).

| Expression | Type returned by `expr_type` |
| --- | --- |
| Variable `x` | The `type` of the `LVar` found by `find_var` |
| Integer and character literals | `int` |
| String literal | `char *` |
| `&x` | A pointer to `x` (`int *` if `x` is `int`) |
| `*p`, `a[i]` | The type of one element pointed to (`char` if `p` is `char *`, `int` if `a` is `int a[5]`) |
| `x = …` | The type of the left-hand side |
| Binary operations, function calls | `int` |

## B.6 The table of string literals, `StrLit`

The contents of string literals are placed not on the stack but in `.rodata`. Each time codegen comes across a string literal in an expression, it registers it in the `StrLit` chain `strs` and assigns a label number. The source of `struct StrLit` is shown in B.1.

![After char *s = "hi"; char *t = "ok";. strs → "ok" (len 3, label 1) → "hi" (len 3, label 0) → NULL. In .rodata, .LS1 and .LS0 are lined up in chain order. An expression reading "hi" emits leaq .LS0(%rip), %rax](../../images/diagrams/en/fig-B-15.svg)

Taking `char *s = "hi";` as an example, we follow codegen as it processes the right-hand side `"hi"` (`NODE_STRING_LIT`).

1. `add_string` makes a `StrLit` for `"hi"`, links it to the head of the `strs` chain, and returns label number 0.
2. With that number, codegen emits `leaq .LS0(%rip), %rax`. The value of `"hi"` is not the string itself but the address of the place where the string is placed. This address goes into `s`.
3. At this point, neither the label `.LS0` nor the contents of `"hi"` have been written anywhere yet. If you just use the name first, the assembler and linker decide the actual place later.

The same thing happens with the following `char *t = "ok";`, and `"ok"` gets label number 1 (`.LS1`).

- The contents are written all together into `.rodata`, by following the chain, after all the functions have been emitted (6.3.6). The newest one is at the head of the chain, so `.LS1` comes out before `.LS0`, but since they're referred to by label, the order doesn't matter.
- Even if the same string appears twice, it becomes a separate `StrLit`. There's no processing to merge them.
- What `str` points to is the same buffer as the `str_val` of `NODE_STRING_LIT` (C.5 in Appendix C).

## B.7 List

The fields of `LVar`, and the chapter they were added in.

| Field | Contents | Ch. |
| --- | --- | --- |
| `name` | Variable name | 3 |
| `offset` | `-offset(%rbp)` is where the variable is. Not used for global variables | 3 |
| `next` | The next `LVar` in the chain | 3 |
| `type` | The type of the variable (a pointer to a `Type`) | 6 |
| `is_global` | 1 if a global variable | 6 |

The static variables in `codegen.c` that handle the symbol table.

| Variable | Contents | Ch. |
| --- | --- | --- |
| `locals` | The head of the chain of currently visible local variables | 3 |
| `frame_size` | The number of bytes currently allocated. Becomes the next `offset` | 3 |
| `globals` | The head of the chain of global variables | 6 |
| `scope_top` | `locals` at the time a block was entered | 7 |
| `frame_save` | `frame_size` at the time a block was entered | 7 |
| `scope_depth` | How many levels deep the current scope is | 7 |
| `max_frame_size` | The maximum value of `frame_size`. Used for the prologue's `subq` | 7 |

The functions that handle the symbol table.

| Function | What it does |
| --- | --- |
| `add_local` | Checks for duplicates in the current block, allocates a slot, and links the `LVar` to the head of `locals` |
| `add_global` | Links the `LVar` to the head of `globals` |
| `find_var` | Searches for the name in `locals`, then `globals` |
| `enter_scope` | Saves `locals` and `frame_size` |
| `exit_scope` | Restores the saved `locals` and `frame_size` |
| `add_string` | Links a `StrLit` to the head of `strs` and returns the label number (Chapter 6) |

From Chapter 3 through Chapter 5, `LVar` had only `name`, `offset`, and `next`, and the search function was `find_local`, which returns `offset` (3.2.3).

---

**Next:** [Appendix C — `%union` and the value stack](c_union.md)
