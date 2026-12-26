# 8.2 Difference and comparison between pointers — these in 64 bits too

![](../../images/play-ch08-02-footsteps.png)

In Section 8.1, `p + i` started working. What's left is the difference between pointers, `p - q`, and pointer comparison.

## 8.2.1 `p - q` ── the difference between pointers

The difference between two pointers into the same array is the number of elements in between. **Just divide the difference of the addresses (a number of bytes) by the element size**. The `gen_ptr_arith` of 8.1.3 was passing a `-` with addresses on both sides to this `gen_ptr_diff`.

```c
/* codegen.c ── p - q: divide the difference in bytes by the element size */
static void gen_ptr_diff(Node *node) {
    int es = expr_type(node->lhs)->base_size;
    if (expr_type(node->rhs)->base_size != es) {
        fprintf(stderr, "pointer types differ in p - q\n");
        exit(1);
    }
    gen_expr(node->rhs);
    emit_push();
    gen_expr(node->lhs);                       /* %rax = p */
    emit_pop("%rcx");                          /* %rcx = q */
    fprintf(out, "  subq %%rcx, %%rax\n");     /* %rax = difference in bytes */
    if (es != 1) {
        fprintf(out, "  cqto\n");              /* sign-extend %rax into %rdx:%rax */
        fprintf(out, "  movq $%d, %%rcx\n", es);
        fprintf(out, "  idivq %%rcx\n");       /* %rax = bytes / element size */
    }
}
```

The division is the 64-bit version (`cqto` + `idivq`) of the `cdq` + `idivl` we saw in 2.2.6. For a difference between pointers with different element sizes, like `int *` and `char *`, it isn't determined what should be counted, so we make it an error.

With `int a[5]; int *p = a + 4; int *q = a + 1;`, `return p - q;` becomes this (`p` is `-32(%rbp)`, `q` is `-40(%rbp)`).

```asm
  leaq -40(%rbp), %rax
  movq (%rax), %rax       # %rax = q
  pushq %rax
  leaq -32(%rbp), %rax
  movq (%rax), %rax       # %rax = p
  popq %rcx               # %rcx = q
  subq %rcx, %rax         # %rax = 12 (bytes)
  cqto
  movq $4, %rcx
  idivq %rcx              # %rax = 12 / 4 = 3 (elements)
```

Since the element size is 1 or 4, a right shift (`sarq $2`) could also do the division. Here we keep it as `idivq`, the same shape as Chapter 2's division.

The result is a number of elements, not a pointer. This is why the `expr_type` of 8.1.4 returns `int` for `p - q`.

## 8.2.2 Pointer comparison in 64 bits too

With that, `+` and `-` are fixed, but there are two more places left that handle pointers in 32 bits.

- **Comparison** `p < q`, `p == q`, `p != 0` ── `emit_compare` uses `cmpl %ecx, %eax`, comparing only the lower 32 bits
- **Truth value** `if (p)`, `while (p)`, `!p` ── `cmpl $0, %eax` looks at only the lower 32 bits

Through Chapter 7, there were hardly any situations where pointers were compared. Once pointer arithmetic comes in, a style that compares while advancing a pointer, like `while (p < end)`, becomes natural. But if you compare only the lower 32 bits, then for example with `p = 0x00007ffd_7ffffffc` and the next element `q = 0x00007ffd_80000000`, `p < q` becomes false. That's because `cmpl` compares the lower 32 bits as signed integers, so `0x80000000` looks like a negative number.

We fix it to emit `cmpq` if an operand is a pointer.

```c
/* codegen.c ── comparison: pointers in 64 bits (cmpq), int in 32 bits (cmpl) */
static void emit_compare(Node *node, const char *setcc) {
    if (is_addr_type(expr_type(node->lhs)) || is_addr_type(expr_type(node->rhs)))
        fprintf(out, "  cmpq %%rcx, %%rax\n");
    else
        fprintf(out, "  cmpl %%ecx, %%eax\n");
    fprintf(out, "  %s %%al\n", setcc);
    fprintf(out, "  movzbl %%al, %%eax\n");
}

/* compare the value (in %eax/%rax) with 0. used by if / while / ! */
static void emit_cmp_zero(Node *node) {
    if (is_addr_type(expr_type(node)))
        fprintf(out, "  cmpq $0, %%rax\n");
    else
        fprintf(out, "  cmpl $0, %%eax\n");
}
```

`emit_compare` now takes `node` as an argument so it can look at the type. The 6 lines on the caller side (`<`, `<=`, `>`, `>=`, `==`, `!=`) also pass `node`, as in `emit_compare(node, "setl")`. The 3 places in `if`, `while`, and `!` that emitted `cmpl $0, %eax` are replaced with calls to `emit_cmp_zero`.

Let's look at it with a function that adds while advancing a pointer up to just before `end`.

```c
int sum(int *p, int *end) {
    int s = 0;
    while (p < end) {
        s = s + *p;
        p = p + 1;
    }
    return s;
}
```

`while (p < end)` (with the arguments `p` at `-8(%rbp)` and `end` at `-16(%rbp)`) becomes this.

```asm
.Lbegin_0:
  leaq -16(%rbp), %rax
  movq (%rax), %rax       # right-hand side end (8 bytes)
  pushq %rax
  leaq -8(%rbp), %rax
  movq (%rax), %rax       # left-hand side p (8 bytes)
  popq %rcx
  cmpq %rcx, %rax         # compare in 64 bits
  setl %al
  movzbl %al, %eax
  cmpl $0, %eax           # compare the result of the comparison (an int) with 0
  je .Lendwhile_0
```

The final `cmpl $0, %eax` looks at the **result** of `p < end` (an `int` that is 0 or 1), so 32 bits is fine there. If you write `while (p)`, `emit_cmp_zero` looks at the type of `p` and emits `cmpq $0, %rax`.

> **Alice**: `addl` turns into `addq`, `cmpl` turns into `cmpq`. Just one letter different, huh.
>
> **Bob**: One letter in the instruction. But to pick that one letter, you have to look at the type. That part is the compiler's job.
>
> **Alice**: So through Chapter 7, `if (p)` and `p == q` were also compared with the same 4-byte `cmpl` as an `int`. If it's only wrong once in a while, that sounds like a bug that's even harder to find.

## 8.2.3 Now C's promise holds

In C, `a[i] ≡ *(a + i) ≡ *(p + i)` holds. Through Chapter 7, tiny-c could only handle `a[i]`, but now **all three point to the same element**.

| Written as | Through Chapter 7 | Chapter 8 |
|--------|-----------|-------|
| `a[i]`, `p[i]` | Works | Works |
| `*(a + i)`, `*(p + i)`, `p - i` | Compile error | Works (multiplies by the element size, adds in 64 bits) |
| `p - q` | Compile error | Works (number of elements) |
| `p < q`, `p == q`, `if (p)` | Compares the lower 32 bits | Compares in 64 bits |
| `p + q`, `i - p` | Compile error | Compile error (an error in C too) |

## Next

In Section 8.3, we put together the diff of `codegen.c`, then build and run it.

---

**Next:** [8.3 The complete form and building](03_build.md)
