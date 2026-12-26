# 5.4 Codegen for function calls

![](../../images/play-ch05-04-paper-boats.png)

We translate `f(a, b, c)` into assembly. There are three things to do.

1. Evaluate the arguments `a, b, c` and load them into `%rdi, %rsi, %rdx`.
2. Align `%rsp` to 16.
3. `call f`.

It looks easy, but it takes some care so that evaluating the arguments **doesn't destroy one another**, plus **dynamic adjustment** of the alignment.

## 5.4.1 The difficulty of evaluating arguments

Here again is the correspondence between arguments and registers fixed by the ABI:

| Argument number | 64-bit | 32-bit |
|---------|---------|---------|
| 1 | `%rdi` | `%edi` |
| 2 | `%rsi` | `%esi` |
| 3 | `%rdx` | `%edx` |
| 4 | `%rcx` | `%ecx` |
| 5 | `%r8`  | `%r8d` |
| 6 | `%r9`  | `%r9d` |

The first thing that comes to mind is "evaluate them in order and put them directly into the registers".

```c
gen_expr(args[0]); movl %eax, %edi
gen_expr(args[1]); movl %eax, %esi
gen_expr(args[2]); movl %eax, %edx
```

But this breaks. If what's inside `gen_expr(args[1])` is **another function call**, that call ends up overwriting `%rdi`. `%rdi` is caller-saved, so once a function has been called, it may have been used.

```c
f(g(1), 2)
```

Evaluation:
1. Compute `g(1)` → `%eax = g(1)`, `movl %eax, %edi`
2. Compute `2` → `%eax = 2`, `movl %eax, %esi`
3. `call f`

No problem here. But:

```c
f(2, g(1))
```

Evaluation:
1. Compute `2` → `%eax = 2`, `movl %eax, %edi` (`%rdi = 2`)
2. Compute `g(1)` → in the course of calling `g`, this **overwrites `%rdi`**
3. `call f` ── but `%rdi` is already broken

With this, the arguments aren't passed correctly.

## 5.4.2 The solution — push everything onto the stack, then popq

Step by step, we do this:

```
Evaluate every argument, pushq-ing it onto the stack after each evaluation.
Once they are all evaluated, take them out into registers with popq.
```

This solves the "registers you mustn't touch" problem. Once a value has been saved on the stack with push, then no matter what function gets called afterward and clobbers `%rdi`, we can still take out the correct value with popq in the end.

The order takes a little care. The register order is `%rdi (1st), %rsi (2nd), %rdx (3rd), ...`. If you push "from the left", the last one pushed = the one sitting on top is the Nth argument. Popping takes them out starting from the Nth. Putting that into `%rdi` (the 1st) is wrong.

The right way: **push the arguments in reverse order**. The last one pushed becomes the 1st argument, and popq neatly fits them, from the top, into `%rdi`, `%rsi`, ... in order.

```
push args[N-1]    # push the Nth first (it ends up at the bottom)
push args[N-2]
...
push args[1]
push args[0]      # push the 1st last (on top)

popq %rdi         # 1st → %rdi
popq %rsi         # 2nd → %rsi
...
popq arg_regs[N-1]
```

Writing the implementation recursively makes it straightforward.

```c
static int push_args(NodeList *l) {
    if (!l) return 0;
    int n = push_args(l->next);   /* push the tail first */
    gen_expr(l->node);
    emit_push();
    return n + 1;
}
```

It recurses to the end of the NodeList and pushes on the way back, so as a result **the last argument is pushed first**. The first argument sits at the top of the stack.

## 5.4.3 Tracking alignment — `stack_offset`

Before a call, `%rsp` must be 16-aligned. But we have to track **statically** how far `%rsp` is off at the current point.

Every argument push moves `%rsp` by 8 bytes. A binary op's `pushq %rax` moves it too. Each time, we need to remember "whether the alignment is even or odd".

So we introduce an integer variable called `stack_offset`. It is **a number representing the current difference of `%rsp`, in units of 8 bytes, taking the point after the function's prologue as 0**.

```c
static int stack_offset;

static void emit_push(void) {
    fprintf(out, "  pushq %%rax\n");
    stack_offset++;
}
static void emit_pop(const char *reg) {
    fprintf(out, "  popq %s\n", reg);
    stack_offset--;
}
```

At the start of a function, `stack_offset = 0`. `%rsp` is 16-aligned.

- `stack_offset` is even → the 8-byte shifts are an even number, so `%rsp` is on a multiple of 16 (16-aligned)
- `stack_offset` is odd → it is shifted by an odd number of 8-byte units, so `%rsp` is 8 bytes off from a multiple of 16 (8-misaligned)

## 5.4.4 Padding at call time

Before emitting a `call`, if `stack_offset` is odd (that is, `%rsp` is 8-misaligned), we lower it by 8 bytes with `subq $8, %rsp` to fix it to 16-aligned. After the call, we put it back with `addq $8, %rsp`.

```c
case NODE_CALL: {
    int pad = (stack_offset % 2) != 0;
    if (pad) {
        fprintf(out, "  subq $8, %%rsp\n");
        stack_offset++;       /* update the tracked value too */
    }

    int n_args = push_args(node->args);
    if (n_args > 6) { /* ... error ... */ }
    for (int i = 0; i < n_args; i++)
        emit_pop(arg_regs64[i]);

    fprintf(out, "  movl $0, %%eax\n");    /* variadic ABI */
    fprintf(out, "  call %s\n", node->name);

    if (pad) {
        fprintf(out, "  addq $8, %%rsp\n");
        stack_offset--;
    }
    return;
}
```

The `arg_regs64[] = {"%rdi", "%rsi", "%rdx", "%rcx", "%r8", "%r9"}` used here is the **64-bit version** of the `arg_regs32[]` (`%edi`, `%esi`, ...) we saw on the callee side in Section 5.3. The caller takes values off the stack with `popq` (a 64-bit instruction), so it uses the 64-bit names, while the callee saves the int into its slot with `movl` (a 32-bit instruction), so it uses the 32-bit names ── that's the asymmetry. Why this adds up is explained in **5.4.6 (The 32-bit argument issue and the caller / callee mismatch)**.

The key points here:

- **The flag `pad`, which says whether to emit padding**, is decided by `stack_offset` at the start of the call.
- The padding is emitted before push_args. push_args balances an equal number of pushes and pops, so it doesn't change `stack_offset` (it goes up temporarily and comes back).
- At the moment of the call, `stack_offset` is even after padding → `%rsp` is 16-aligned.

## 5.4.5 Checking that it works with nested calls

Let's follow the codegen for `f(1) + f(2)` (a typical nested call). In the comments, `so` is short for `stack_offset`, and `PAD` is short for the padding seen in 5.4.4 (the operation that aligns to 16 with `subq $8, %rsp`). **The PAD check is done only at the moment we enter a `CALL`** (specifically, right after `gen_expr` enters the `NODE_CALL` branch, before pushing the arguments) ── in other situations (memory loads, addition and subtraction, and so on), it's no problem if `%rsp` is temporarily misaligned (because no call is crossed).

```c
gen_expr(BINARY +, lhs=f(1), rhs=f(2)):
  gen_expr(rhs = CALL f(2)):       # start handling NODE_CALL
    stack_offset = 0 (even), no pad
    push_args([2]):
      gen_expr(2)                # eax=2
      emit_push                  # so=1
      return 1                   # number of arguments pushed
    emit_pop %rdi                # so=0
    movl $0, %eax                # variadic ABI
    call f                       # so=0 even → 16-aligned ✓
  emit_push                      # so=1, save the result of f(2)
  gen_expr(lhs = CALL f(1)):     # start handling NODE_CALL
    (the emit_push just before saved the result of f(2), so so stays at 1)
    start handling the CALL with stack_offset = 1 (odd) → insert PAD to align before the call f that comes later
    subq $8, %rsp                # so=2 (PAD: kept until the later call)
    push_args([1]):
      gen_expr(1)                # eax=1
      emit_push                  # so=3
      return 1                   # number of arguments pushed
    emit_pop %rdi                # so=2
    movl $0, %eax                # variadic ABI
    call f                       # so=2 even → 16-aligned ✓
    addq $8, %rsp                # so=1 (PAD removed)
  emit_pop %rcx                  # so=0
  addl %ecx, %eax                # eax = f(1) + f(2)
```

The first `call f(2)` has `so=0` when the call starts, so it is simply 16-aligned. At the moment the result of `f(2)` is saved with `pushq`, it becomes `so=1`, and right before the following `f(1)` CALL, **the odd value is detected and padding is inserted**. At the moment of the `call`, it is reliably 16-aligned.

Just by keeping a number called `stack_offset`, we can align correctly at any depth of nesting.

> **Alice**: In the assembly for `f(1) + f(2)`, there's a `subq $8, %rsp` only before the second `call`. Why?
>
> **Bob**: Because pushing the answer to `f(2)` left `%rsp` 8 bytes off. It's filler to keep the ABI's rule: "right before a `call`, it's a multiple of 16".

## 5.4.6 The 32-bit argument issue and the caller / callee mismatch

Looking over everything so far, you'll notice an interesting mismatch:

- The **caller** uses `pushq %rax` / `popq %rdi` (64-bit ops) for arguments.
- The **callee** (the spill part in Section 5.3) receives them with `movl %edi, -off(%rbp)` (a 32-bit op).

Is it OK to pass in 64 bits and receive in 32 bits? It is. This adds up thanks to **an important x86-64 rule**:

> **Writing to a 32-bit register (`%eax`, `%edi`, etc.) automatically clears the upper 32 bits of the corresponding 64-bit register (`%rax`, `%rdi`, etc.) to zero.**

Following the flow of passing an int:

1. caller: `movl $42, %eax` → `%rax = 0x00000000_0000002A` (the upper 32 are zero-extended)
2. caller: `pushq %rax` → push 8 bytes (upper 4 are zero, lower 4 are 42)
3. caller: `popq %rdi` → `%rdi = 0x00000000_0000002A`
4. callee: `movl %edi, -8(%rbp)` → reads only `%edi` (the lower 4 bytes = 42) and saves it in the slot

The callee **looks only at `%edi`**. The upper 32 bits being zero is just "how it turned out"; as far as the ABI is concerned, "the upper 32 bits of an integer argument are undefined" ── whatever the caller puts there, the callee ignores it. That's why this approach is correct.

To sum up:

| Value | caller | callee's spill |
|---|---|---|
| int (4 bytes) | `pushq %rax` (upper 32 zero-extended) → `popq %rdi` | `movl %edi, -off(%rbp)` |
| pointer (8 bytes) | `pushq %rax` → `popq %rdi` | `movq %rdi, -off(%rbp)` |

When pointers come in with Chapter 6, the callee side will need a `movq` branch, but in Chapter 5 there are only ints, so `movl` is the only option needed.

## 5.4.7 Handling the variadic ABI

`movl $0, %eax` right before the `call`. This makes `%al = 0` (number of XMM registers used = 0), so it's safe even when calling a variadic function like `printf`. It does no harm to functions that aren't variadic either, so tiny-c **always emits it**.

## 5.4.8 Why recursive calls work "naturally"

Take the factorial `fact` as the subject:

```c
int fact(int n) {
    if (n <= 1) return 1;
    return n * fact(n - 1);
}
```

When you call `fact(5)`, it calls itself further inside the function: `fact(4)`, then inside that `fact(3)`, and so on. Each call should have its own independent local variable, "its own `n`" ── so why does that work correctly?

Each function call pushes a new frame in its own prologue and updates `%rbp` to the base of that frame. `-8(%rbp)` is relative to the `%rbp` at that time, so it points to **a different memory location for each call**.

![The recursive frames of fact(5) → fact(4) → fact(3)](../../images/diagrams/en/fig-5-2.svg)

The `n` of `fact(3)` and the `n` of `fact(4)` have the same assembly notation, `-8(%rbp)`, but since `%rbp` is different, they point to different memory. As long as the prologue, the epilogue, and `%rbp` are used as the ABI says, recursion works without any special trick.

> **Alice**: So what special code did you write for recursion?
>
> **Bob**: None. A new frame is pushed on every call, so `fact(5)` and `fact(4)` each get their very own `n`.
>
> **Alice**: Ninja clones! And you didn't even lift a finger.

## Next

In the final Section 5.5, we lay out the complete form and read the moment padding is inserted in the generated assembly for a nested call (`f(1) + f(2)`).

---

**Next:** [5.5 Complete form and build](05_build.md)
