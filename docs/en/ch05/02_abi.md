# 5.2 System V AMD64 ABI

![](../../images/play-ch05-02-drawing.png)

The agreement for calling a function ── where to put the arguments, where to take the return value from, and which registers may be clobbered across a call ── is called the **calling convention**, or **ABI**. The one used on x86-64 Linux is the **System V AMD64 ABI**.

> **"Aren't arguments passed on the stack?"**
>
> Under the custom of the 32-bit x86 era (**cdecl**), the caller passed every argument by `pushl`ing it onto the stack ── many people remember it that way. But with x86-64 (AMD64), things changed: the general-purpose registers went from 8 to 16, and the design decision was made that the first few arguments are **faster to pass in registers**. The System V AMD64 ABI is built on this policy.
>
> tiny-c targets x86-64 Linux, so it has to follow this convention. `printf` and all the other libc functions are exposed with the System V ABI, so **adopting a different scheme of our own would make libc impossible to call**. Passing in registers instead of on the stack is not a choice; it's a given.

## 5.2.1 The core of the ABI — register assignment

### Integer arguments

The first **6** integer arguments (or integer-compatible values, including pointers) are placed in the following registers, in order:

| Argument number | 64-bit | 32-bit |
|---------|---------|---------|
| 1 | `%rdi` | `%edi` |
| 2 | `%rsi` | `%esi` |
| 3 | `%rdx` | `%edx` |
| 4 | `%rcx` | `%ecx` |
| 5 | `%r8`  | `%r8d` |
| 6 | `%r9`  | `%r9d` |

The 7th and later are pushed on the stack. tiny-c limits it to **at most 6**, so stack passing is not handled.

The side calling `add(3, 4)` does this:

```
movl $3, %edi           # arg 1 = 3
movl $4, %esi           # arg 2 = 4
call add
```

The called side gets its arguments by reading `%edi` and `%esi`.

> **Alice**: `%rdi` `%rsi` `%rdx` `%rcx` `%r8` `%r9`... does this order mean anything?
>
> **Bob**: No reason worth memorizing. But every Linux compiler sticks to this order. It's the same as "red means stop" from Chapter 1.
>
> **Alice**: We've got way too many traffic lights.

### Return value

An integer return value goes in **`%rax`** (the lower `%eax` for 32 bits).

Our codegen's convention, "the value of an expression is in `%eax`", was designed **to match this ABI**. With `return expr;`, just doing `leave; ret` after `gen_expr(expr)` naturally leaves the value in the right place, `%eax`.

## 5.2.2 caller-saved and callee-saved

Registers are split into two kinds depending on whether the "caller" or the "callee" is responsible for preserving them.

### caller-saved (volatile)
Registers the callee **may freely overwrite**. The caller has to save, by itself, any "values it can't afford to lose" before the call.

- `%rax`, `%rcx`, `%rdx`, `%rsi`, `%rdi`, `%r8`, `%r9`, `%r10`, `%r11`

It makes sense that the argument-passing registers (`%rdi` to `%r9`) are all caller-saved ── arguments are throwaway, so it's no problem for the callee to trash them.

### callee-saved (non-volatile)
If the callee uses these, it is responsible for **saving them and restoring the same values when it returns**.

- `%rbx`, `%rbp`, `%rsp`, `%r12`, `%r13`, `%r14`, `%r15`

It's important that `%rbp` is callee-saved. That's why the **first line** of a function's prologue is `pushq %rbp` ── it always saves the caller's `%rbp` and restores it with `leave`. Without this, all of the caller's local variable accesses would break.

`%rsp` is also callee-saved (though rather than "save and restore" in the usual sense, it comes back naturally). What was `subq`'d in the prologue is restored by the epilogue's `leave` (= `movq %rbp, %rsp; popq %rbp`).

### What tiny-c uses

- Passing arguments: uses `%rdi` to `%r9` (caller-saved, per the convention).
- Return value: `%rax` (caller-saved, per the convention).
- Temporary values: only `%rax` and `%rcx` (both caller-saved).
- Frame pointer: `%rbp` (callee-saved, saved in the prologue).

The callee-saved registers (`%rbx`, `%r12` to `%r15`) are **not used**. Using them could optimize code generation (fewer stack pushes/pops), but callee-saved registers need saving, which makes things complicated. tiny-c is for education, so simplicity comes first.

## 5.2.3 16-byte stack alignment

This is the rule in the ABI that needs the most care.

> **Right before a `call` instruction, `%rsp` must be aligned to a 16-byte boundary**.

Why is alignment needed? The callee assumes that after the function prologue (after `pushq %rbp` and before the `subq`), **`%rsp` is a multiple of 16**. x86-64 has **instructions that operate on the assumption that "the memory address is a multiple of 16"**, and if one of them runs while the alignment is off, it causes a segmentation fault. They are also used inside standard libraries such as `printf`, so if you don't keep the alignment, even a seemingly simple call crashes.

To sort out the roles:

```
caller's duty: align %rsp to 16 before the call
              (the call instruction pushes an 8-byte return address, so at the callee's entry it is off by 8 for a moment)
callee first:  pushq %rbp pushes another 8 bytes → back to 16-aligned
callee's subq: subq only a multiple of 16 → 16-aligned inside the local area too
```

Unless you keep to this, function calls will break somewhere (even if they seem to work).

## 5.2.4 The prologue and epilogue, once more

The prologue and epilogue we've been writing since Chapter 1 are, in truth, a direct implementation of what the ABI requires.

```
prologue:
  pushq %rbp           # save the callee-saved %rbp
  movq %rsp, %rbp      # new frame base
  subq $N, %rsp        # reserve the local area (N is a multiple of 16)

epilogue:
  leave                # = movq %rbp, %rsp; popq %rbp
  ret                  # jump to the return address at the top of the stack
```

`pushq %rbp` is mandated by the ABI (preserving a callee-saved register). The amount of `subq` is an ABI constraint (a multiple of 16). `leave; ret` is the corresponding reverse operation.

tiny-c up to Chapter 4 grew the stack one at a time with `subq $8, %rsp` for each variable. Since it went by 8, it was 16-aligned or not depending on the number of local variables ── in other words, **alignment was not guaranteed**. Up to Chapter 4 it still worked ── **because there were no calls**. As long as there are no calls, a broken alignment doesn't cause a segmentation fault.

Once function calls arrive in Chapter 5, **16-alignment suddenly becomes mandatory**. The lazy approach up to Chapter 4 won't do. In the next Section 5.3, we redesign how the frame is built.

## 5.2.5 Variadic functions and `%al`

When calling a variadic function like `printf("%d %d", a, b)`, the ABI imposes an extra rule:

> When calling a function that takes variable arguments, put "**the number of floating-point arguments passed in XMM registers**" in `%al` (= the lower 8 bits of `%rax`).

A function like `printf` has no way, at the ABI level, of knowing how many floats/doubles are in the `...`, so a hint is passed in `%al`. If you pass only integers, `%al = 0`.

tiny-c doesn't handle floating point, so it **always emits `movl $0, %eax`** right before a `call`. This makes `%al = 0`. Even for a function that isn't variadic, `%al = 0` is harmless.

```
movl $0, %eax        # %al = 0  (XMM regs used = 0)
call printf
```

With this, `printf` can be called safely (we'll actually run it in Chapter 6, when string literals become available). tiny-c always emits this one line for ordinary function calls too ── there's no need to tell whether a function is variadic, so the code stays simple.

## 5.2.6 The whole picture of a function call

Turning "follow the ABI" into an implementation gives the following steps.

```
[caller]
  1. load the arguments into %rdi, %rsi, %rdx, %rcx, %r8, %r9
  2. make sure %rsp is 16-aligned (pad if it is off)
  3. movl $0, %eax  (insurance for the variadic ABI)
  4. call name
  5. the return value is in %rax

[callee]
  1. pushq %rbp; movq %rsp, %rbp  (set up the frame)
  2. subq $N, %rsp  (N = a multiple of 16)
  3. copy %edi, %esi, ... into their corresponding stack slots
  4. run the function body
  5. put the return value in %eax
  6. leave; ret
```

That's all of it. In Sections 5.3 and 5.4, we turn each of these into an implementation.

## Next

In the next Section 5.3, we replace the lazy frame allocation used up to Chapter 4 with **reserving in advance (pre-pass)**, and guarantee 16-alignment.

---

**Next:** [5.3 Redesigning the stack frame](03_frame.md)
