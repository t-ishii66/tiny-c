# 4.2 Codegen for comparisons and logical negation

![](../../images/play-ch04-02-blanket-fort.png)

How do we express "expressions that return a truth value", like `a < b` or `!x`, in assembly? Three new instructions appear: **`cmpl`**, **`setcc`**, and **`movzbl`**.

## 4.2.1 C has no bool type (neither does tiny-c)

The result of C's comparison operators `<` `<=` `>` `>=` `==` `!=` is an **`int`**. 1 if true, 0 if false.

```c
int x = (3 < 5);       // x = 1
int y = (10 == 11);    // y = 0
```

tiny-c is the same. The value of a comparison expression is an `int`, 0 or 1. The value of an expression goes into **`%eax`, as promised**.

Logical negation `!` is the same. `!0` is 1, and `!nonzero` is 0.

In other words, "computing a truth value" comes down entirely to "writing 0 or 1 into `%eax`".

## 4.2.2 The comparison instruction `cmpl`

x86 has an instruction for comparing two values: `cmpl src, dst`.

- Behavior: internally computes `dst - src` (the result is thrown away).
- Side effect: reflects the result in the **flags register**.
  - ZF (zero flag): 1 if the result is 0 (= `dst == src`)
  - SF (sign flag): 1 if the result is negative (signed)
  - OF (overflow), CF (carry), and others are also set

In other words, it is an instruction that "doesn't actually subtract, but updates only the flags **as if** it had subtracted".

Example:

```
movl $5, %eax      # eax = 5
movl $3, %ecx      # ecx = 3
cmpl %ecx, %eax    # internally: eax - ecx = 5 - 3 = 2
                   #   ZF=0, SF=0  (the result is positive)
```

By having subsequent instructions read these flags, we can make use of the "comparison result".

## 4.2.3 Conditional set `setcc`

The `setXX` family of instructions **sets an 8-bit register to 0 or 1** depending on the state of the flags. The `XX` part is the condition name.

| Instruction | Condition | Set if true |
|------|------|------------|
| `sete`  | ZF == 1 (equal) | result of `==` |
| `setne` | ZF == 0 (not equal) | result of `!=` |
| `setl`  | signed less than | result of `<` (signed) |
| `setle` | signed less or equal | result of `<=` |
| `setg`  | signed greater than | result of `>` |
| `setge` | signed greater or equal | result of `>=` |

The "l" in `setl` is "less". `setle` is "less or equal". `setg` is "greater".

**The destination (operand) of these instructions is limited to 8-bit registers**. You can't specify the 32-bit `%eax` directly; instead you use `%al`, which refers to its lower 8 bits:

```
cmpl %ecx, %eax    # compare
setl %al           # %al = 1 if %eax < %ecx else 0
```

> **Alice**: `3 < 5` is "true", right? So where do you keep that "true"?
>
> **Bob**: There's no special box just for "true". `setl` just writes a 1 into `%al`. ...All the truth in the world fits in one byte.
>
> **Alice**: Uh-huh.

## 4.2.4 Zero extension `movzbl`

Even if we update only `%al`, **old garbage** remains in the upper 24 bits of `%eax`. To make all of `%eax` 0 or 1, we zero-extend `%al` into `%eax`.

```
movzbl %al, %eax   # %eax = (32-bit unsigned extension of %al)
```

`movzbl` = "**mov** **z**ero-extend **b**yte to **l**ong". It copies the lower 8 bits into a 32-bit register and fills the upper 24 bits with 0.

Now `%eax` holds exactly 0 or 1. We've matched the convention "the value of an expression is in `%eax`".

## 4.2.5 Putting the three-instruction comparison set together

The full pattern for `a < b`:

```
gen_expr(rhs)         # eax = b
pushq %rax
gen_expr(lhs)         # eax = a
popq %rcx             # ecx = b
                      # now: eax = a, ecx = b
cmpl %ecx, %eax       # eax - ecx = a - b, update flags
setl %al              # %al = 1 if a < b
movzbl %al, %eax      # %eax = 1 or 0
```

The pattern established in Chapter 2, "evaluate rhs → push → evaluate lhs → pop", stays as is. The only change is that the final operation goes from `addl` to the three instructions `cmpl + setl + movzbl`.

`<= > >= == !=` have exactly the same shape; only the `setl` part is replaced with a different instruction.

```c
case '<':   emit_compare("setl");  return;
case OP_LE: emit_compare("setle"); return;
case '>':   emit_compare("setg");  return;
case OP_GE: emit_compare("setge"); return;
case OP_EQ: emit_compare("sete");  return;
case OP_NE: emit_compare("setne"); return;
```

`emit_compare` is a small helper that emits the three instructions:

```c
static void emit_compare(const char *setcc) {
    fprintf(out, "  cmpl %%ecx, %%eax\n");
    fprintf(out, "  %s %%al\n", setcc);
    fprintf(out, "  movzbl %%al, %%eax\n");
}
```

A single helper neatly ties together the six comparison operations.

## 4.2.6 Watch the operand order of cmpl

In AT&T syntax, `cmpl src, dst` computes **`dst - src`**. It is the same order as `addl`, `subl`, and so on (the operation is on the right-hand register).

`cmpl %ecx, %eax` computes `eax - ecx`. In our code generation, `eax = lhs` and `ecx = rhs`, so the flags are set by the sign of `lhs - rhs`.

- When `lhs < rhs`, `lhs - rhs < 0`, and `setl %al` gives 1 from the flags.
- When `lhs > rhs`, `lhs - rhs > 0`, and `setg %al` gives 1.
- When `lhs == rhs`, `lhs - rhs == 0`, and `sete %al` gives 1.

Just as intended. Combined with Chapter 2's convention, "evaluate the rhs first → rhs in ecx", the meaning lines up naturally.

If you write it in the reverse order (`cmpl %eax, %ecx`), the sign of the flags is flipped, and every comparison is turned inside out. **Because we keep the order established in Chapter 2 (rhs → ecx, lhs → eax), comparisons can be written naturally too**.

## 4.2.7 Logical negation `!`

`!x` is equivalent to `x == 0`. The implementation is the same too:

```
gen_expr(operand)     # eax = x
cmpl $0, %eax         # update flags for eax - 0
sete %al              # %al = 1 if eax == 0
movzbl %al, %eax      # %eax = 1 or 0
```

`cmpl $0, %eax` means "compare `%eax` with 0". The following `sete` gives "1 if equal".

It is almost the same pattern as a binary comparison. The only differences are that the right operand is the immediate `$0`, and that no stack push/pop is needed.

```c
case '!':
    fprintf(out, "  cmpl $0, %%eax\n");
    fprintf(out, "  sete %%al\n");
    fprintf(out, "  movzbl %%al, %%eax\n");
    return;
```

We just add one case to the switch for unary operators.

## 4.2.8 The whole of the comparison codegen (additions to gen_expr)

```c
static void gen_expr(Node *node) {
    switch (node->kind) {
    /* ... cases from Chapter 3 ... */
    case NODE_UNARY:
        gen_expr(node->operand);
        switch (node->op) {
        case '-':
            fprintf(out, "  negl %%eax\n");
            return;
        case '!':                                    /* added */
            fprintf(out, "  cmpl $0, %%eax\n");       /* added */
            fprintf(out, "  sete %%al\n");            /* added */
            fprintf(out, "  movzbl %%al, %%eax\n");   /* added */
            return;                                   /* added */
        }
        ...
    case NODE_BINARY:
        gen_expr(node->rhs);
        fprintf(out, "  pushq %%rax\n");
        gen_expr(node->lhs);
        fprintf(out, "  popq %%rcx\n");
        switch (node->op) {
        /* ... + - * / % from Chapter 2 ... */
        case '<':   emit_compare("setl");  return;   /* added */
        case OP_LE: emit_compare("setle"); return;   /* added */
        case '>':   emit_compare("setg");  return;   /* added */
        case OP_GE: emit_compare("setge"); return;   /* added */
        case OP_EQ: emit_compare("sete");  return;   /* added */
        case OP_NE: emit_compare("setne"); return;   /* added */
        }
        ...
    }
}
```

## Next

In the next Section 4.3, we deal with how that truth value is used for **branching** ── the jump instructions `je` and `jmp`, and **labels**.

---

**Next:** [4.3 Codegen for if and while](03_control.md)
