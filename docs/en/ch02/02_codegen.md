# 2.2 Managing Intermediate Values with the Stack

![](../../images/play-ch02-02-board-game.png)

How do we calculate an expression with several operators, like `2 + 3 * 4`, using just the one register `%eax`? The answer is **use the stack**.

## 2.2.1 Remembering Chapter 1's codegen

Chapter 1's `gen_expr` had only one case.

```c
static void gen_expr(Node *node) {
    switch (node->kind) {
    case NODE_INT_LIT:
        fprintf(out, "  movl $%d, %%eax\n", node->int_val);
        break;
    }
}
```

"The value of an expression is ultimately put in `%eax` and returned" ── that was the promise. For an integer literal, `movl $42, %eax` and done.

In Chapter 2 we add the cases `NODE_BINARY` and `NODE_UNARY` here. The promise doesn't change. **When you gen_expr an expression, the result goes into `%eax`**.

## 2.2.2 What's troublesome about binary operations

Turning `2 + 3` into assembly gives this.

```
movl $2, %eax       # eax = 2
movl $3, %ecx       # ecx = 3
addl %ecx, %eax     # eax = eax + ecx = 5
```

But this only works when both operands are integer literals.

What do we do when both sides are themselves expressions, as in `(1 + 2) + (3 + 4)`?

- Calculate the left side `(1 + 2)` in `%eax` → `%eax = 3`
- Calculate the right side `(3 + 4)` in `%eax` → `%eax = 7`
- ...But where did the left side's `3` go? We overwrote `%eax`.

If we try to keep "when you gen_expr an expression, it goes into `%eax`", the previous value disappears when we calculate another expression. We're short of registers.

The tool that solves this is **the stack**.

> **Alice**: I calculated the right side, and the left side I'd put in `%eax` vanished...
>
> **Bob**: If there's nowhere to keep the value in `%eax`, write it on a slip of paper and stack it on the kitchen table next door. Stacking it is `pushq`, and taking one off the top is `popq`.

## 2.2.3 Saving intermediate values on the stack

The stack is a special memory region whose addresses decrease with each function call. `%rsp` (stack pointer) points to the current top. The CPU manipulates the stack with the instructions `pushq` and `popq`.

```
pushq %rax     # rsp -= 8;  *(rsp) = rax;
popq  %rcx     # rcx = *(rsp);  rsp += 8;
```

`pushq` saves a register's value on the stack, and `popq` takes it out. Last in, first out (LIFO).

With this, we can temporarily save the value of `%eax`, do another calculation, and get it back later. **The number of registers is limited, but the stack is orders of magnitude larger** ── as a place to save intermediate values, it never leaves us stuck.

## 2.2.4 The standard pattern for binary operations

For a binary operation ── that is, the form **left (lhs) operator right (rhs)** (`a + b` or `x * y`) ── the generation pattern is this.

```
gen_expr(rhs)         # %eax = value of the right operand
pushq %rax            # save the right value on the stack
gen_expr(lhs)         # %eax = value of the left operand
popq %rcx             # take the saved right value out into %ecx
                      # at this point:  %eax = left, %ecx = right
addl %ecx, %eax       # %eax = left + right
```

The point is the order. **Calculate the right side first and save it on the stack, and calculate the left side afterward**.

### Why this order?

What we want to do in the first place is "**generate every binary operator with the same pattern**". `+ - * / %` differ in meaning, but we want to keep the code-generation framework common ── otherwise we'd end up writing separate handling for each kind of operator.

What we decide for that is to unify "**which register holds the left operand's value and which holds the right operand's value, just before the operation**". In tiny-c we unify on the arrangement:

- Left operand (lhs) → `%eax`
- Right operand (rhs) → `%ecx`

Why this arrangement? The value of an expression is kept in `%eax`, as the promise says. AT&T's `subl %ecx, %eax` is `%eax = %eax - %ecx`, that is, the result overwrites the register on the left (`%eax`). So **if `%eax` holds lhs, the result of `lhs - rhs` stays right there in `%eax`** ── matching the promise.

If we only thought about the commutative `+` and `*`, left and right could be swapped, but with the non-commutative `-`, `/`, `%` (and the comparison operators that come later), the meaning changes unless the order is kept. So we fix the arrangement convention regardless of the operator.

### At the implementation level

To create the state "just before the operation, `%eax = lhs`, `%ecx = rhs`", we order things like this:

1. First calculate `rhs` → `%eax = rhs` → save it on the stack
2. Next calculate `lhs` → `%eax = lhs` (rhs isn't clobbered by the evaluation, because it's already saved)
3. Pop the saved `rhs` into `%ecx`
4. Now `%eax = lhs`, `%ecx = rhs`. All that's left is writing `addl`/`subl`/... in one line

To sum up.

| Instruction | Meaning (AT&T syntax) |
|------|----------------|
| `addl %ecx, %eax` | `eax = eax + ecx` |
| `subl %ecx, %eax` | `eax = eax - ecx` |
| `imull %ecx, %eax` | `eax = eax * ecx` |

Addition, subtraction and multiplication all three follow the same pattern. Just change the instruction.

## 2.2.5 It doesn't break even with nested expressions

Does this pattern really work in a case like `(1 + 2) + (3 + 4)`?

```c
gen_expr(outer BINARY)
  // calculate the right operand (3+4)
  gen_expr(right BINARY)
    gen_expr(4)         → movl $4, %eax
    pushq %rax            // [4] in stack
    gen_expr(3)         → movl $3, %eax
    popq %rcx             // ecx = 4
    addl %ecx, %eax       // eax = 3+4 = 7
  pushq %rax              // [7] in stack
  // calculate the left operand (1+2)
  gen_expr(left BINARY)
    gen_expr(2)         → movl $2, %eax
    pushq %rax            // [2, 7] in stack
    gen_expr(1)         → movl $1, %eax
    popq %rcx             // ecx = 2;  stack: [7]
    addl %ecx, %eax       // eax = 1+2 = 3
  popq %rcx               // ecx = 7
  addl %ecx, %eax         // eax = 3+7 = 10
```

The stack moves `[7]` → `[2, 7]` → `[7]` → `[]`.

The `pushq`/`popq` at each level form a pair, so the stack stays balanced. **Each level of the recursion reserves the stack space it uses by itself, and releases it by itself**.

## 2.2.6 Only division and remainder are special

Up through `+ - *`, two-operand instructions are enough, but `/ %` alone look different. x86's `idivl` instruction behaves as follows.

- It divides a quadword (64 bits) by the divisor.
- The divisor is the register given as the argument. Example: `idivl %ecx`.
- The dividend is **always put in `%edx:%eax`** (`%edx` is the upper 32 bits, `%eax` the lower 32 bits).
- The result's **quotient goes into `%eax`, and the remainder into `%edx`**.

What we handle are 32-bit integers, but `idivl` only has the 64-bit ÷ 32-bit form. So a preprocessing step is needed that widens the 32-bit dividend in `%eax` to 64 bits in `%edx:%eax`.

What does this is the instruction **`cdq`** (Convert Doubleword to Quadword). It spreads the sign bit of `%eax` across all of `%edx` (if `%eax` is positive, `%edx = 0`; if negative, `%edx = -1` (= 0xFFFFFFFF)). With this, `%edx:%eax` becomes a correct signed 64-bit value.

```
gen_expr(rhs)         # eax = divisor
pushq %rax
gen_expr(lhs)         # eax = dividend
popq %rcx             # ecx = divisor
cdq                   # sign-extend eax into edx:eax
idivl %ecx            # eax = dividend/divisor,  edx = remainder
```

For the remainder `%`, we add `movl %edx, %eax` at the end to move the remainder into `%eax`. This is to follow the promise "the value of an expression is in `%eax`".

```
cdq
idivl %ecx
movl %edx, %eax       # remainder into eax
```

## 2.2.7 Unary minus

`-x` takes just one `negl %eax`.

```c
case NODE_UNARY:
    gen_expr(node->operand);   // eax = value of operand
    fprintf(out, "  negl %%eax\n");   // eax = -eax
    return;
```

`negl` is an instruction that flips the sign using two's complement. It doesn't touch the stack.

## 2.2.8 The whole gen_expr for Chapter 2

Only three `case`s have been added.

```c
static void gen_expr(Node *node) {
    switch (node->kind) {
    case NODE_INT_LIT:
        fprintf(out, "  movl $%d, %%eax\n", node->int_val);
        return;
    case NODE_UNARY:                                                    /* added */
        gen_expr(node->operand);                                        /* added */
        fprintf(out, "  negl %%eax\n");                                 /* added */
        return;                                                         /* added */
    case NODE_BINARY:                                                   /* added */
        gen_expr(node->rhs);                                            /* added */
        fprintf(out, "  pushq %%rax\n");                                /* added */
        gen_expr(node->lhs);                                            /* added */
        fprintf(out, "  popq %%rcx\n");                                 /* added */
        switch (node->op) {                                             /* added */
        case '+': fprintf(out, "  addl %%ecx, %%eax\n"); return;        /* added */
        case '-': fprintf(out, "  subl %%ecx, %%eax\n"); return;        /* added */
        case '*': fprintf(out, "  imull %%ecx, %%eax\n"); return;       /* added */
        case '/':                                                       /* added */
            fprintf(out, "  cdq\n");                                    /* added */
            fprintf(out, "  idivl %%ecx\n");                            /* added */
            return;                                                     /* added */
        case '%':                                                       /* added */
            fprintf(out, "  cdq\n");                                    /* added */
            fprintf(out, "  idivl %%ecx\n");                            /* added */
            fprintf(out, "  movl %%edx, %%eax\n");                      /* added */
            return;                                                     /* added */
        }
    default:
        fprintf(stderr, "unknown expr\n");
        exit(1);
    }
}
```

Neither `gen_stmt` nor the `codegen` function changes at all from Chapter 1.

## 2.2.9 Why push `%rax` while handling 32-bit values?

`pushq %rax` pushes the whole 64-bit register. What `movl $4, %eax` writes is the lower 32 bits (`%eax`), but on x86-64 a write to `%eax` **automatically clears the upper 32 bits to zero**. So `%rax` as a whole also holds the correct value (zero in the upper half, the integer value in the lower half).

The unit of the stack is 8 bytes, so we use the 64-bit `pushq`. `pushl`, which would push only 32 bits, can't be used on x86-64 in the first place (the operand-size rules are different).

## Next

In the last section, 2.3, we lay out the complete forms of `lexer.l` `parser.y` `ast.h/c` `codegen.c`, then build and run.

---

**Next:** [2.3 Complete Forms and Build](03_build.md)
