# 8.1 Pointer ± integer — multiply by the element size, add in 64 bits

![](../../images/play-ch08-01-stepping-stones.png)

In Chapter 6, we added a check that makes it a compile error when a pointer appears with `+` / `-`, as in `p + i` (6.2.4.3). This check remains through Chapter 7. In this section, we first make `p + i`, `i + p`, and `p - i` work.

## 8.1.1 Why `+` can't be used as is

In Chapter 6, we only wrote that `*(p + i)` is a compile error. Here we look at why it was made an error.

In C, `p[i]` and `*(p + i)` point to the same element. However, the shapes of the trees the parser builds are different.

![p[i] is a single INDEX node (handled by case NODE_INDEX in gen_addr). *(p + i) has BINARY + under UNARY *, and the addition is handled by BINARY + (Chapter 2's addl)](../../images/diagrams/en/fig-8-1.svg)

- For `p[i]`, the `[]` rule builds an `INDEX` node. In codegen, `case NODE_INDEX` in `gen_addr` (6.2.4.3) computes the address of the element.
- For `*(p + i)`, the `p + i` inside `( )` becomes a `BINARY +` node, and the `UNARY *` of `*` sits on top of it. Since we didn't write `[]`, no `INDEX` node is made. The one handling the addition is `BINARY +`.

The codegen for `BINARY +` was the code we wrote in Chapter 2 that adds two `int`s with `addl`. If you use this on an address, it breaks in two ways.

1. **The upper 32 bits of the address disappear**. `addl` adds using only the lower 32 bits. And when an x86-64 CPU writes to the 32-bit register `%eax`, it sets the upper 32 bits of `%rax` to 0 (5.4.6). It's not tiny-c erasing them; that's simply how the CPU is defined. Adding 1 to `p = 0x00007ffd_e8a01230` gives `0x00000000_e8a01231`, which points somewhere completely different.
2. **It doesn't multiply by the element size**. `p + 1` for `int *p` should point 4 bytes ahead, but `addl` adds only 1.

If it weren't an error, a broken address would be produced silently, and at run time the program would read and write some other place. In Chapter 6, we chose to stop at compile time instead. Element access can be written with `a[i]` / `p[i]`, so nothing was lost.

Both of the above are things the `NODE_INDEX` of `a[i]` (6.2.4.3) already does correctly. The address of `a[i]` was computed by widening `i` to 64 bits with `movslq`, multiplying by the element size with `imulq`, and adding with `addq`. We just need to do the same for `+`.

## 8.1.2 Adding 1 moves forward 1 element

![int a[5] and p = a: p points to a[0], p + 1 to a[1] 4 bytes ahead, p + 2 to a[2] 8 bytes ahead](../../images/diagrams/en/fig-8-2.svg)

Adding 1 to `int *p` points 4 bytes ahead, the size of one `int`. For `char *s`, the element size is 1, so it's 1 byte ahead. Either way, it's still "moving forward by one element." So the address of `p + i` is found by adding **i × element size** to `p`.

The element size is read from the pointer's type. The `base_size` of the type (`Type`) of `int *p` is 4, the size of what it points to (6.1.1). For the type of the array `int a[5]` too, `base_size` is 4, the size of an element. `NODE_INDEX` also used this `base_size` as the element size.

## 8.1.3 `gen_ptr_arith` ── pointer ± integer

At the entrance of `case NODE_BINARY` in `gen_expr`, there was, through Chapter 7, a check that made pointer arithmetic an error. We replace that error with a call to `gen_ptr_arith`.

```c
/* codegen.c ── inside the switch of gen_expr */
case NODE_BINARY:
    if ((node->op == '+' || node->op == '-') &&
        (is_addr_type(expr_type(node->lhs)) || is_addr_type(expr_type(node->rhs)))) {
        gen_ptr_arith(node);       /* through Chapter 7, this was an error */
        return;
    }
    ...                            /* int with int stays as the addl / subl from Chapter 2 */
```

`is_addr_type` returns true for a pointer or an array (a function we've had since Chapter 6). An array `a` also becomes the address of its first element when used as a value, as in `a + 4` (the decay of 6.2.6.1), so we treat it the same as a pointer.

The body of `gen_ptr_arith` is **a copy of `NODE_INDEX`**.

```c
/* codegen.c ── pointer arithmetic: p + i, i + p, p - i (p - q goes to gen_ptr_diff) */
static void gen_ptr_arith(Node *node) {
    Node *ptr = node->lhs, *idx = node->rhs;
    if (node->op == '-' && is_addr_type(expr_type(ptr)) && is_addr_type(expr_type(idx))) {
        gen_ptr_diff(node);                     /* p - q (8.2.1) */
        return;
    }
    if (!is_addr_type(expr_type(ptr))) {       /* for i + p, swap left and right */
        ptr = node->rhs;
        idx = node->lhs;
    }
    if (is_addr_type(expr_type(idx)) || (node->op == '-' && ptr == node->rhs)) {
        fprintf(stderr, "unsupported pointer arithmetic\n");   /* p + q, i - p */
        exit(1);
    }
    int es = expr_type(ptr)->base_size;        /* element size */
    gen_expr(ptr);                             /* %rax = value of p (an address) */
    emit_push();
    gen_expr(idx);                             /* %eax = i */
    fprintf(out, "  movslq %%eax, %%rax\n");   /* sign-extend to 64 bits */
    if (es != 1)
        fprintf(out, "  imulq $%d, %%rax\n", es);   /* %rax = i × element size */
    emit_pop("%rcx");                          /* %rcx = p */
    if (node->op == '+') {
        fprintf(out, "  addq %%rcx, %%rax\n");      /* %rax = p + i × element size */
    } else {
        fprintf(out, "  subq %%rax, %%rcx\n");      /* %rcx = p - i × element size */
        fprintf(out, "  movq %%rcx, %%rax\n");
    }
}
```

The first half is the part that normalizes the shape of the expression. In C you may write the integer on the left, as in `i + p`, so in that case we swap left and right, so that `ptr` is always the pointer and `idx` the integer. If `idx` is also an address after the swap, that's `p + q`. Together with `i - p` (subtracting a pointer from an integer), it's an expression you can't write in C either, so we make it an error.

`movslq` is needed because `gen_expr` puts `i` in `%eax` (32 bits). When you write to `%eax`, the CPU sets the upper 32 bits of `%rax` to 0 (5.4.6), so for `i = -1`, `%rax` would end up as `0x00000000_ffffffff` (about 4.2 billion). `movslq` widens `%eax` to 64 bits as a signed value, making `%rax = 0xffffffff_ffffffff` (= −1).

The `*(p + 2)` of `return *(p + 2);` (with `int a[5]; int *p = a;`) becomes this (`a` is 24 bytes from `-24(%rbp)` on the stack, `p` is `-32(%rbp)`).

```asm
  leaq -32(%rbp), %rax
  movq (%rax), %rax       # %rax = p (read 8 bytes)
  pushq %rax
  movl $2, %eax           # %eax = 2
  movslq %eax, %rax       # widen to 64 bits
  imulq $4, %rax          # × element size 4
  popq %rcx
  addq %rcx, %rax         # %rax = p + 8
  movl (%rax), %eax       # * reads 4 bytes
```

It doesn't differ by a single instruction from the output when you write `return p[2];`. That's because `NODE_INDEX` also computes the base with `gen_expr` and then adds in the same order (6.2.4.3).

## 8.1.4 The type of `p + i`

There's one more place to fix. `expr_type` always returned `int` for `NODE_BINARY`. `*` reads only the `base_size` of the operand's type (Section 6.2). The `base_size` of the `int` type is 4, so even `*(s + 1)` for `char *s` would read 4 bytes.

So we tell it that the type of `p + i` is the same pointer type as `p`.

```c
/* codegen.c ── inside the switch of expr_type */
case NODE_BINARY:
    if (node->op == '+' || node->op == '-') {
        Type *l = expr_type(node->lhs), *r = expr_type(node->rhs);
        if (node->op == '-' && is_addr_type(l) && is_addr_type(r))
            return type_int();                               /* (1) p - q is a number of elements (8.2.1) */
        if (is_addr_type(l)) return type_ptr(l->base_size);  /* (2) p + i, p - i */
        if (node->op == '+' && is_addr_type(r)) return type_ptr(r->base_size);   /* (3) i + p */
    }
    return type_int();
```

- (1) A `-` with addresses on both sides (`p - q`) is a number of elements, so `int`.
- (2) If the left is an address (`p + i`, `p - i`), the same pointer type as the left.
- (3) A `+` with an address on the right (`i + p`) is the same pointer type as the right.

`type_ptr(n)` makes the type of a pointer to something of size n (6.1.3). Even when the left is an array, as in `a + 1`, it becomes a pointer type that inherits `base_size`.

(1) is placed before (2). In `p - q` the left is also an address, so if (2) came first it would match (2) and become a pointer type. Then the `+` in `(p - q) + 1` would be treated as pointer arithmetic, adding 4 instead of 1.

## Next

In Section 8.2, we deal with the difference between pointers, `p - q`, and pointer comparison.

---

**Next:** [8.2 Difference and comparison between pointers](02_diff_compare.md)
