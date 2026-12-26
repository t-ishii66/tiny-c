![](../../images/cover-ch08-pointer-arithmetic.png)

# Chapter 8 (advanced) — Pointer arithmetic

## Introduction

With Chapter 7, tiny-c was complete. It reads a program and splits it into tokens, builds a tree, emits assembly, and even optimizes it ── small as it is, the skeleton of a compiler is all there. **If you read this far because you wanted to know how a compiler works, it's fine to finish this book at Chapter 7.**

Chapter 8 is **advanced**. We add **pointer arithmetic** (`p + i`, `p - q`), which was an error through Chapter 7, to the Chapter 7 compiler.

There is not a single new piece of syntax. `+`, `-`, and `<` are operators we've had since Chapters 2 and 4. What changes is that **even for the same operator, the instructions emitted depend on the types of the operands**. Through Chapter 7, tiny-c was mostly a compiler that "emits code following the shape of the grammar." In this chapter it takes one step toward being a compiler that "looks at types to decide the meaning."

> **Alice**: If Chapter 7 was the end, can I finally go play this time?
>
> **Bob**: Yep. This time you really can go.
>
> **Alice**: ...Wait, you're not going to stop me?

## The code you'll be able to write in this chapter

In C, you can add an integer to a pointer, and subtract one pointer from another.

```c
int a[5];
int *p = a;        // p points to a[0]
int *q = p + 2;    // q points to a[2] (not 2 bytes ahead)
*(p + 1) = 7;      // same as a[1] = 7
q - p              // 2 (the number of elements in between)
p < q              // 1 (p points further forward)
```

- `p + i` points not `i` bytes ahead but **`i` elements ahead**. For `int *p`, that's `i × 4` bytes ahead.
- `*(p + i)` is the same element as `p[i]`.
- The difference between pointers, `q - p`, is not a number of bytes but the **number of elements** in between.
- Pointers can be compared with `<` and `==`.

With the Chapter 7 `tinyc`, every kind of pointer arithmetic stops with `pointer arithmetic is not supported (use a[i])`. In this chapter we replace this check, added in 6.2.4.3, with a proper implementation.

## What this chapter does not cover

| Not covered | Reason |
|--------------|------|
| `p + q`, `i - p` | An error in C too. Adding two addresses, or subtracting an address from an integer, doesn't point to any meaningful place |
| `p += 1`, `p++` | Compound assignment and increment don't exist in tiny-c (write `p = p + 1`) |
| `int **pp` (pointer to pointer) | Multi-level pointers don't exist in tiny-c |

## Sections

| Section | Contents |
|--------|------|
| [8.1](01_ptr_arith.md) | Pointer ± integer — why it breaks if left as `+`, `gen_ptr_arith` which multiplies by the element size and adds in 64 bits, the type of `p + i` |
| [8.2](02_diff_compare.md) | Difference and comparison between pointers — `p - q` divides by the element size. Comparisons in 64 bits too |
| [8.3](03_build.md) | The diff of `codegen.c`, building and running, reading the generated assembly |

## Next

In Section 8.1, we look at why `p + i` doesn't work with Chapter 2's `addl` as is, and make it emit correct code.

---

**Next:** [8.1 Pointer ± integer](01_ptr_arith.md)
