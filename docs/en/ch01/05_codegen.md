# 1.5 A Minimum of x86 Assembly and codegen.c

![](../../images/play-ch01-05-puddles.png)

The assembly we generate in Chapter 1 is only seven lines.

```asm
  .text
  .globl main
main:
  pushq %rbp
  movq %rsp, %rbp
  movl $42, %eax
  leave
  ret
```

We'll build up what each of these lines means, starting from the minimum of knowledge.


## 1.5.1 What is assembly?

What the CPU can execute directly is **machine code** (a sequence of binary instructions). A row of numbers like `0x48 0x89 0xe5`. Writing this directly is too much for a human.

So **assembly language** gives each machine instruction a **mnemonic** (a name that is easy for humans to read).

```
machine code:  48 89 e5
assembly:      movq %rsp, %rbp     ← easy for humans to read
```

Assembly and machine code have a **one-to-one correspondence**. If you write `movq %rsp, %rbp` in assembly, it is always converted into the byte sequence `48 89 e5`. What does this conversion is the **assembler** (`as`, or the one built into `gcc`).

In other words, assembly is "machine code you can read and write". If the compiler spits out assembly, the assembler and linker turn the rest into an executable for us.


## 1.5.2 Registers ── the CPU's work boxes

When the CPU calculates, it uses small storage areas called **registers**. Registers are inside the CPU and are overwhelmingly faster than memory. They are like a "workbench" where values are placed temporarily for calculation.

x86-64 has 16 general-purpose registers. They are **a group of 64-bit-wide registers whose names start with `r`**, called `%rax`, `%rbx`, `%rcx`... and so on. Chapter 1 uses only these three:

| Register | Width | Role |
|---------|----|------|
| `%rax` | 64 bits | The star of return values and calculations. Its lower 32 bits have the alias `%eax` |
| `%rsp` | 64 bits | Stack pointer. Points to the top of the stack |
| `%rbp` | 64 bits | Base pointer. The starting point of the function's stack frame |

The `%` at the head of a register name is the AT&T syntax convention.

The relationship between `%rax` and `%eax` is as follows:

![The nesting of %rax / %eax / %ax](../../images/diagrams/en/fig-1-13.svg)

Integers (`int`) are handled as 32 bits, so we use `%eax`; pointers and addresses need 64 bits, so we use `%rax` ── that is how they are used differently.


## 1.5.3 How instructions are written ── AT&T syntax

x86 assembly has two syntaxes, "Intel syntax" and "AT&T syntax". We use **AT&T syntax** (because gcc uses it by default). The Linux assembler `as` also defaults to AT&T syntax.

Features of AT&T syntax:

- Register names get a `%` (`%eax`)
- Immediate values (constants) get a `$` (`$42`)
- The operand order is **"source → destination"** (`mov src, dst`)
- A **size suffix** is attached to the end of the instruction name (`b`, `w`, `l`, `q` = 1, 2, 4, 8 bytes)

Examples:

```asm
movl $42, %eax        # set 42 into eax (4-byte transfer)
movq %rsp, %rbp       # copy the value of rsp into rbp (8-byte transfer)
pushq %rbp            # push the value of rbp onto the stack (8 bytes)
```

## 1.5.4 Functions and the stack ── where to put values

What is needed when calling a function:

1. **The return address** — when the called function finishes, it returns to the caller.
2. **A place for local variables**.
3. **A place to keep intermediate results of calculations** — registers are limited in number, so complex expressions need to save values aside.

What is used for these is the **stack**. The stack is a region of memory that grows each time a function is called and shrinks when it returns.

The x86-64 stack "**grows from top to bottom**". "Downward" in terms of addresses means **the direction in which the number gets smaller**. By convention, this is often drawn upside down and expressed as "the top of the stack is at the 'bottom'".

Here is a diagram of how the `pushq %rbp` we saw earlier actually moves the stack.

![The stack before and after pushq %rbp](../../images/diagrams/en/fig-1-14.svg)

`%rsp` is the register that points to **the top of the stack**. Pushing a value (`push`) moves `%rsp` down, and popping (`pop`) moves it back up. Concretely, `pushq %rbp` is a two-step operation: "move `%rsp` down 8 bytes, and write the value of `%rbp` at that location".

`%rbp` is the register that points to **the starting point of the current function's frame**. When you ask inside a function "where are my local variables?", you can answer with a position relative to `%rbp`. `%rbp` doesn't move (doesn't change) from the time the function starts until it ends, so it makes a stable starting point.


## 1.5.5 The function prologue and epilogue

There is a **set routine** when implementing a function on x86-64. The processing always done at the function's entrance is called the **prologue**, and the processing done at the exit is called the **epilogue**.

### Prologue

```asm
pushq %rbp           # save the caller's rbp on the stack
movq %rsp, %rbp      # set the current rsp into rbp (start our own frame)
```

Line 1: `%rbp` holds the base of the caller's function. We save it on the stack so as not to destroy it.
Line 2: Set the current top of the stack into `%rbp`. This fixes the starting point of our own function's stack frame. From now on, `%rbp` does not move until our function ends.

### Epilogue

```asm
leave                # restore rbp and put rsp back
ret                  # jump to the return address
```

Line 1: `leave` is actually two instructions combined. `movq %rbp, %rsp` "puts rsp back to the bottom of our own frame", followed by `popq %rbp`, which "restores the caller's rbp that we saved".
Line 2: `ret` takes the return address off the stack and jumps there. This returns control to the caller.

Chapter 1 doesn't use local variables, so the prologue is just "saving and updating rbp", and the epilogue is just `leave` and `ret` ── a simple form. When variables appear in Chapter 3, the prologue gets a little more complicated (an instruction is added that reserves stack space for the frame).


## 1.5.6 How the return value is passed ── the %eax promise

When a C function returns a value, where is that value placed?

The answer is **the `%eax` register**. This is decided by the calling convention called the **System V AMD64 ABI**.

```
return 42;   →   movl $42, %eax    + return instruction
```

The lower 32 bits of `%rax` are `%eax`. The rule is that a 32-bit integer (`int`) return value is set in `%eax`. If `int` is enough for the value, this is fine. When we `ret` with 42 in `%eax`, the caller (the OS loader → libc's `_start` → the caller of `main`) concludes "main's return value is 42".

And the process's **exit code** (`exit code`) ends up being 42. That is the reason 42 comes out of `echo $?`.

"**For an `int` return value, set it in `%eax` and `ret`**".

> **Alice**: Why does the return value go in `%eax`? Wouldn't `%ebx` work?
>
> **Bob**: Same as "red means stop" at a traffic light. What matters isn't the logic, it's that everyone in the world follows the same rule.


## 1.5.7 The whole assembly

The seven lines once more.

```asm
  .text                  # from here on is the code area
  .globl main            # make main public to the outside
main:                    # entry label of the function main
  pushq %rbp             # ┐
  movq %rsp, %rbp        # ┴ prologue: set up the stack frame
  movl $42, %eax         # set the return value 42 into eax
  leave                  # ┐
  ret                    # ┴ epilogue: return to the caller
```

Lines starting with `.` are **directives** (instructions to the assembler). They are not CPU instructions, but directions like "from here on is the code area" or "please make this name visible from outside".

| Line | Kind | Meaning |
|----|-----|------|
| `.text` | Directive | Start of the code section |
| `.globl main` | Directive | Make `main` a name visible to the linker |
| `main:` | Label | Give this position the name `main` |
| `pushq %rbp` | Instruction | Save `%rbp` on the stack |
| `movq %rsp, %rbp` | Instruction | Start our own frame |
| `movl $42, %eax` | Instruction | Set the return value into `%eax` |
| `leave` | Instruction | Fold up the frame |
| `ret` | Instruction | Return to the caller |

Without the `main` label, the linker goes "where's `main`?". Without `.globl`, it isn't visible to the linker (it becomes a private name only within the same file).


## 1.5.8 Reading codegen.c

```c
#include <stdio.h>
#include <stdlib.h>
#include "ast.h"
#include "codegen.h"

static FILE *out;

/* Generate code for an expression — result goes into %eax */
static void gen_expr(Node *node) {
    switch (node->kind) {
    case NODE_INT_LIT:
        fprintf(out, "  movl $%d, %%eax\n", node->int_val);
        break;
    default:
        fprintf(stderr, "unknown expr\n");
        exit(1);
    }
}

/* Generate code for a statement */
static void gen_stmt(Node *node) {
    switch (node->kind) {
    case NODE_RETURN:
        gen_expr(node->expr);
        fprintf(out, "  leave\n");
        fprintf(out, "  ret\n");
        break;
    case NODE_BLOCK:
        for (NodeList *l = node->stmts; l; l = l->next)
            gen_stmt(l->node);
        break;
    default:
        fprintf(stderr, "unknown stmt\n");
        exit(1);
    }
}

/* Generate code for the entire program */
void codegen(Node *prog, FILE *output) {
    out = output;

    /* prog is a single function definition (for now) */
    fprintf(out, "  .text\n");
    fprintf(out, "  .globl %s\n", prog->name);
    fprintf(out, "%s:\n", prog->name);
    fprintf(out, "  pushq %%rbp\n");
    fprintf(out, "  movq %%rsp, %%rbp\n");
    gen_stmt(prog->body);
}
```

It consists of three functions. Let's look at them in order.

### `gen_expr` ── put the value of an expression in `%eax`

```c
static void gen_expr(Node *node) {
    switch (node->kind) {
    case NODE_INT_LIT:
        fprintf(out, "  movl $%d, %%eax\n", node->int_val);
        break;
    default:
        fprintf(stderr, "unknown expr\n");
        exit(1);
    }
}
```

Code generation for expressions. **There is one promise: put the result of evaluating the expression in `%eax`**.

In Chapter 1 the only expression is an integer literal. It just emits an instruction like `movl $42, %eax`.

The `%%` in `fprintf(out, "  movl $%d, %%eax\n", node->int_val)` is how printf outputs a literal `%`. We want to output the assembly-side register name `%eax` as is, so we write `%%eax`.

When expressions get more complex in Chapter 2, `gen_expr` grows considerably (handling for `+` and `*` is added). But **the promise doesn't change**: "put the value of the expression in `%eax`".

### `gen_stmt` ── turning statements into code

```c
static void gen_stmt(Node *node) {
    switch (node->kind) {
    case NODE_RETURN:
        gen_expr(node->expr);
        fprintf(out, "  leave\n");
        fprintf(out, "  ret\n");
        break;
    case NODE_BLOCK:
        for (NodeList *l = node->stmts; l; l = l->next)
            gen_stmt(l->node);
        break;
    default:
        fprintf(stderr, "unknown stmt\n");
        exit(1);
    }
}
```

Code generation for statements.

In the case of `NODE_RETURN`:
1. **First evaluate the expression** (`gen_expr(node->expr)`) ── this puts the return value in `%eax`.
2. Then emit `leave` and `ret`.

With just three lines, it "correctly implements `return 42;` as a return statement". It hands the subproblem of evaluating the expression to `gen_expr`, and only emits the "return" processing itself.

In the case of `NODE_BLOCK`:
It just processes the statements inside recursively, in list order. The block itself emits no code. This is exactly the "AST and recursion" pattern we saw in the previous section.

### `codegen` ── the entry point

```c
void codegen(Node *prog, FILE *output) {
    out = output;

    fprintf(out, "  .text\n");
    fprintf(out, "  .globl %s\n", prog->name);
    fprintf(out, "%s:\n", prog->name);
    fprintf(out, "  pushq %%rbp\n");
    fprintf(out, "  movq %%rsp, %%rbp\n");
    gen_stmt(prog->body);
}
```

The entry point called from `main.c`.

1. Save the output destination `FILE *` in a module-level static variable (so that `gen_expr` and `gen_stmt` can use it).
2. Emit the directives and the label (`.text`, `.globl main`, `main:`).
3. Emit the prologue.
4. Process the function body (block) with `gen_stmt`.

In Chapter 1 the program is just one function definition, so this simple construction is enough. When multiple functions appear in Chapter 5, this part is turned into a loop.

By the way, `prog->name` is the string `"main"`. It is the very identifier name received from `$2` in the bison action `new_func_def($2, ...)`. So the structure can also handle function names other than `main`.

### codegen.h

```c
#ifndef CODEGEN_H
#define CODEGEN_H

#include <stdio.h>
#include "ast.h"

void codegen(Node *program, FILE *out);

#endif
```

## 1.5.9 The shape of the tree matches the order of instructions

Let's put the AST of `int main() { return 42; }` side by side with the generated assembly.

```
AST:                       Assembly:
                           
                           .text
                           .globl main
FUNC_DEF main              main:
                             pushq %rbp
                             movq %rsp, %rbp
  BLOCK
    RETURN
      INT_LIT 42             movl $42, %eax
                             leave
                             ret
```

- The prologue comes from the `FUNC_DEF` node
- The `movl` comes from the `INT_LIT` under the `RETURN` node
- The epilogue comes from the `RETURN` node itself

When the AST is walked recursively, the visiting order naturally becomes the output order of the instructions. That "the shape of the tree" corresponds to "the order of instructions" is the fundamental reason a compiler can be written simply.


## Next

In the last section, 1.6, we look at `main.c` and the `Makefile` that tie these together, and complete the compiler.

---

**Next:** [1.6 main.c, Makefile, and Putting the Whole Thing Together](06_build.md)
