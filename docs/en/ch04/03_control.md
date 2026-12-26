# 4.3 Codegen for if and while

![](../../images/play-ch04-03-cherry-blossoms.png)

Both `if` and `while` written in C are ultimately translated into only the following two kinds.

- **Unconditional jump** (`jmp`): always jumps somewhere else.
- **Conditional jump** (`je`, `jne`, `jl`, ...): jumps or doesn't jump depending on the state of the flags.

The compiler's job is to translate the control structures of the source code into **jumps and labels**.

## 4.3.1 Labels and jumps

A **label** is "the name of a jump destination" in assembly.

```
.Lhello:           # this is the label ".Lhello"
   ...instructions...
   jmp .Lhello     # jump unconditionally to .Lhello
```

The `.Lhello:` line is not an instruction; it just "gives a name to this spot". `jmp .Lhello` is an instruction that rewrites the CPU's `%rip` (instruction pointer) to that position.

Names starting with `.L` are, by convention, **local labels** (markers that aren't shown to the linker and stay within the file). We append a number to make them unique within the function.

```c
/* codegen.c */
static int label_count;
static int new_label(void) { return label_count++; }
```

Every call to `new_label()` returns a unique integer. If we build it into label names like `.Lelse_3` and `.Lendif_3`, they won't collide.

## 4.3.2 The conditional jump you'll use most — `je`

`je` (jump if equal) is an instruction that jumps **when ZF (zero flag) is set**. Placed right after `cmpl` or `testl`, it jumps only if "they were equal" or "the result was zero".

```
cmpl $0, %eax       # compare %eax with 0. ZF=1 if equal
je   .Lzero         # go to .Lzero if ZF is set
```

This alone expresses "jump if `%eax` is 0".

In our codegen, the result of a comparison or condition expression is in **`%eax` as 0 or 1**. The meaning of `if (cond)` is "the then part if `cond` is true (nonzero), the else part if false (0)", so:

- "Jump somewhere else" when it's 0 = `cmpl $0, %eax; je destination`

The core of the translation of `if (cond)` (test the condition → jump somewhere else if false) can be expressed with just these 2 instructions. All that's left is to place labels at the destinations and lay out the bodies of the then and else parts, and it's done.

## 4.3.3 Translating if (without else)

```c
if (cond)
    body;
```

translates to this:

```
   gen_expr(cond)         # eax = value of cond
   cmpl $0, %eax           # compare with 0
   je   .Lendif_N           # skip body if cond is 0
   gen_stmt(body)
.Lendif_N:
```

If `cond` is 0, `je` jumps to `.Lendif_N` and skips the body. If it isn't 0, `je` falls through, the body is executed, and we naturally reach `.Lendif_N:`.

The label number `N` is issued just for this if. Even if there are several ifs in the same function, each has its own number, so they don't collide.

## 4.3.4 Translating if-else

```c
if (cond)
    then_body;
else
    else_body;
```

Translation:

```
   gen_expr(cond)
   cmpl $0, %eax
   je   .Lelse_N             # to else if false
   gen_stmt(then_body)
   jmp  .Lendif_N             # after then, go to end
.Lelse_N:
   gen_stmt(else_body)
.Lendif_N:
```

After executing then, we must always "skip over else" with `jmp .Lendif_N`. Without this, execution would continue straight into the body of else right after then.

There are two labels: `.Lelse_N` and `.Lendif_N`. They use the same number `N`, so the two labels belonging to one if statement visibly correspond.

Implementation:

```c
case NODE_IF: {
    int n = new_label();
    gen_expr(node->cond);
    fprintf(out, "  cmpl $0, %%eax\n");
    if (node->else_body) {
        fprintf(out, "  je .Lelse_%d\n", n);
        gen_stmt(node->then_body);
        fprintf(out, "  jmp .Lendif_%d\n", n);
        fprintf(out, ".Lelse_%d:\n", n);
        gen_stmt(node->else_body);
        fprintf(out, ".Lendif_%d:\n", n);
    } else {
        fprintf(out, "  je .Lendif_%d\n", n);
        gen_stmt(node->then_body);
        fprintf(out, ".Lendif_%d:\n", n);
    }
    return;
}
```

The shape changes depending on whether there is an `else` part. Without `else`, we don't use `.Lelse_N` and jump directly to `.Lendif_N`.

## 4.3.5 Translating while

```c
while (cond)
    body;
```

Translation:

```
.Lbegin_N:
   gen_expr(cond)
   cmpl $0, %eax
   je   .Lendwhile_N          # exit if false
   gen_stmt(body)
   jmp  .Lbegin_N             # after running the body, go back and test again
.Lendwhile_N:
```

The structure of the loop is made of three elements:

1. **`.Lbegin_N`**: the top of the loop. Before the condition check.
2. **`.Lendwhile_N`**: where the loop exits to. We jump here when the condition becomes false.
3. **`jmp .Lbegin_N`**: at the end of the body, go back to the top.

"Going back up" with the unconditional jump `jmp` is the essence of a loop. The conditional jump is merely a tool "for getting out".

Implementation:

```c
case NODE_WHILE: {
    int n = new_label();
    fprintf(out, ".Lbegin_%d:\n", n);
    gen_expr(node->cond);
    fprintf(out, "  cmpl $0, %%eax\n");
    fprintf(out, "  je .Lendwhile_%d\n", n);
    gen_stmt(node->body);
    fprintf(out, "  jmp .Lbegin_%d\n", n);
    fprintf(out, ".Lendwhile_%d:\n", n);
    return;
}
```

> **Alice**: So which instruction is the while?
>
> **Bob**: There isn't one. At the end you just `jmp` back to the label at the top.
>
> **Alice**: Aww, my beautifully indented while...

## 4.3.6 Nesting doesn't break it

Whether you put a while inside an if or an if inside a while, the label numbers are **unique every time thanks to `new_label()`**, so they don't collide.

```c
while (i < 10) {
    if (i == 5) {
        x = 100;
    }
    i = i + 1;
}
```

The assembly generated from this has roughly this structure.

```
.Lbegin_0:               # top of the while
    # ... evaluate cond ...
    je .Lendwhile_0
    # ... evaluate the if's cond ...
    cmpl $0, %eax
    je .Lendif_1         # ← new_label() issued 1 for the if
    # ... x = 100 ...
.Lendif_1:               # ← the same 1
    # ... i = i + 1 ...
    jmp .Lbegin_0
.Lendwhile_0:            # ← the 0 for the while
```

The outer while's `0` and the inner if's `1`. **`new_label()` returns a new number on every call, so the labels of nested structures never collide.** That's why it naturally works correctly.

## Next

In the final Section 4.4, we lay out the complete form of every file, then build and run.

---

**Next:** [4.4 Complete form and build](04_build.md)
