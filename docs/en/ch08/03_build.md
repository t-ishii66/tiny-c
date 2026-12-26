# 8.3 The complete form and building

![](../../images/play-ch08-03-hilltop.png)

Here we list the changes added to the compiler completed in Chapter 7 (optimization, backpatching, block scope, peephole) (line counts exclude blank lines). At the end, we run a program and read the generated assembly.

| File | Change | Added | Removed |
|----------|------|------|------|
| `codegen.c` | **Pointer arithmetic** (8.1.3, 8.2.1), the type of `p + i` (8.1.4), **pointer comparison in 64 bits** (8.2.2) | 85 | 16 |
| `lexer.l`, `parser.y`, `ast.h`, `ast.c`, `optimize.c`, `main.c`, `Makefile` | No change | 0 | 0 |

Only `codegen.c` changes. Since there is no new syntax, we don't touch the lexer or the parser. `p + i` since Chapter 2, and `p < q` since Chapter 4, were already the same `NODE_BINARY` trees. The only difference is which instructions are emitted from that tree.

**Chapter 7's backpatching, block scope, peephole, and AST optimization also keep working as they are, without any changes.** The total source goes from 1,545 lines to 1,617 lines, including blank lines.

## 8.3.1 codegen.c — 4 changes

| Purpose | Contents | Explanation |
|------|------|------|
| Pointer ± integer | `gen_ptr_arith` (new function). Replace the error at the entrance of `NODE_BINARY` in `gen_expr` with a call to it | 8.1.3 |
| Difference between pointers | `gen_ptr_diff` (new function) | 8.2.1 |
| Type of an expression | `NODE_BINARY` in `expr_type` returns a pointer type for `p + i` and `int` for `p - q` | 8.1.4 |
| 64-bit comparison | `cmpq` in `emit_compare`, `emit_cmp_zero` (new function). Called from `if` / `while` / `!` | 8.2.2 |

The breakdown of the 16 removed lines is as follows.

- The pointer arithmetic error that remained through Chapter 7 (4 lines including comments)
- The first 3 lines of `emit_compare` (rewritten to take `node` and choose between `cmpq` and `cmpl`)
- The 6 calls to `emit_compare` (changed to pass `node`)
- The 3 lines of `cmpl $0` in `if` / `while` / `!` (replaced with calls to `emit_cmp_zero`)

The complete version is `steps/ch08/src/codegen.c`.

## 8.3.2 Building and running

Let's try it with a program that uses all the parts of this chapter. It puts 1 through 5 into `a`, reverses the order by bringing two pointers in from both ends, and then adds them up.

```c
// walk.c
int sum(int *p, int *end) {
    int s = 0;
    while (p < end) {
        s = s + *p;
        p = p + 1;
    }
    return s;
}

int length(char *s) {
    char *p = s;
    while (*p) {
        p = p + 1;
    }
    return p - s;
}

void reverse(int *lo, int *hi) {
    while (lo < hi) {
        int t = *lo;
        *lo = *hi;
        *hi = t;
        lo = lo + 1;
        hi = hi - 1;
    }
}

int main() {
    int a[5];
    int *p = a;
    int i = 0;
    while (i < 5) {
        *(p + i) = i + 1;
        i = i + 1;
    }
    reverse(a, a + 4);
    printf("sum %d, a[0] %d, length %d\n", sum(a, a + 5), a[0], length("hello"));
    return 0;
}
```

```bash
$ cd steps/ch08
$ make
$ ./tinyc walk.c > walk.s && gcc -o walk walk.s && ./walk
sum 15, a[0] 5, length 5
```

### Examples that are errors

```bash
$ ./tinyc plus.c
unsupported pointer arithmetic
$ ./tinyc diff.c
pointer types differ in p - q
```

(`plus.c` is a program containing `*(p + q)`, and `diff.c` one containing `p - s` for `int *p` and `char *s`)

### Working together with Chapter 7's mechanisms

```c
// opt.c
int main() {
    int a[3];
    int *p = a;
    *(p + (1 + 1)) = 40;
    *(p + 0) = 2;
    return a[2] + a[0];
}
```

```bash
$ ./tinyc opt.c > opt.s && gcc -o opt opt.s && ./opt; echo $?
42
$ ./tinyc --no-opt opt.c > opt.s && gcc -o opt opt.s && ./opt; echo $?
42
```

- `p + (1 + 1)` is folded into `p + 2` by AST optimization (7.1.1), and then multiplied by the element size by the pointer arithmetic of 8.1.3.
- `p + 0` becomes `p` by algebraic simplification (7.1.2). With `--no-opt`, it goes through pointer arithmetic as `p + 0`, but since it just multiplies 0 and adds, the result is the same.

## 8.3.3 Reading the generated assembly

We read the output for `length` in the `walk.c` of 8.3.2. Since the element size of `char *` is 1, it takes a form where `imulq` and `idivq` don't appear.

```c
int length(char *s) {
    char *p = s;
    while (*p) {
        p = p + 1;
    }
    return p - s;
}
```

`s` is at `-8(%rbp)`, and `p` is at `-16(%rbp)`.

```asm
length:
  pushq %rbp
  movq %rsp, %rbp
  subq $16        , %rsp  # 16 bytes for s and p (the fixed width of the backpatch in 7.2.3)
  movq %rdi, -8(%rbp)     # argument s onto the stack

  leaq -16(%rbp), %rax    # char *p = s;
  pushq %rax
  leaq -8(%rbp), %rax
  movq (%rax), %rax
  popq %rcx
  movq %rax, (%rcx)       #   it's a pointer, so write 8 bytes

.Lbegin_1:                # while (*p)
  leaq -16(%rbp), %rax
  movq (%rax), %rax
  movsbl (%rax), %eax     #   read *p, 1 byte
  cmpl $0, %eax           #   *p is a char, so compare in 32 bits
  je .Lendwhile_1

  leaq -16(%rbp), %rax    # p = p + 1;
  pushq %rax
  leaq -16(%rbp), %rax
  movq (%rax), %rax       #   %rax = p
  pushq %rax
  movl $1, %eax
  movslq %eax, %rax       #   1 to 64 bits
  popq %rcx               #   element size is 1, so no imulq
  addq %rcx, %rax         #   %rax = p + 1
  popq %rcx
  movq %rax, (%rcx)
  jmp .Lbegin_1
.Lendwhile_1:

  leaq -8(%rbp), %rax     # return p - s;
  movq (%rax), %rax       #   %rax = s
  pushq %rax
  leaq -16(%rbp), %rax
  movq (%rax), %rax       #   %rax = p
  popq %rcx
  subq %rcx, %rax         #   difference in bytes. element size is 1, so no idivq
  leave
  ret
```

(The actual output has no blank lines or `#` comments. They were added for readability)

The condition of `while (*p)` is `*p` (a `char`), not `p`, so `emit_cmp_zero` emits the 32-bit `cmpl`. The instructions handling pointers (`movq`, `addq`, `subq`) and the instructions handling characters (`movsbl`, `cmpl`) are used according to the type.

## 8.3.4 What we've built so far

- **Pointer ± integer**: `p + i`, `i + p`, `p - i`. Multiply by the element size, compute in 64 bits
- **Difference between pointers**: `p - q`. Divide the difference in bytes by the element size
- **Pointer comparison**: compare `p < q`, `p == q`, `p != 0`, `if (p)` in 64 bits

## Summary

- `p + i` advances not `i` bytes but `i` elements. The element size is read from the `base_size` of the pointer's type.
- Pointer arithmetic is a copy of `NODE_INDEX`: `movslq` → `imulq $N` (N is the element size) → `addq`. `p - q` is `subq` → `cqto` → `idivq`.
- The type of `p + i` is the same pointer type as `p`, and the type of `p - q` is `int`. If `expr_type` doesn't know this, the size to read for `*(p + i)` can't be determined either.
- Addresses are 64 bits. Use `addq` / `cmpq`, not `addl` / `cmpl`. The zero-extension rule of 5.4.6 is convenient for `int`, but for addresses it erases the upper 32 bits.
- The only thing changed is `codegen.c`. From the same tree, it looks at the types of the operands and emits different instructions.

## Next

With this, the advanced chapter is over too.

---

**Next:** [Back to the top page](../../../README.md)
