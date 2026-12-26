# 7.4 Peephole optimization

![](../../images/play-ch07-04-swings.png)

Peephole optimization (peephole = a small hole to peek through) is a simple post-processing step that looks over the generated asm from top to bottom through **a window about as wide as a peephole**, rewriting wasteful patterns as it goes. In tiny-c, the peephole is **2 adjacent lines**, or **the block after `ret`**.

## 7.4.1 Its place in the pipeline (a review of memstream)

The mechanism of accumulating the assembly output in a memory buffer with `open_memstream` was already introduced in Section 7.2 for backpatching. The peephole reuses **this same buffer** — it rides along as a post-processing step that scans once over the asm codegen has finished writing and rewrites it before it flows out to stdout.

![codegen → memory buffer → peephole → stdout](../../images/diagrams/en/fig-7-4.svg)

The flow of `main.c` is:

```c
char *buf = NULL;
size_t len = 0;
FILE *mem = open_memstream(&buf, &len);
codegen(program, mem);     /* backpatching is also completed here */
fclose(mem);
peephole(buf, (int)len, stdout);   /* added in this section: line-by-line rewriting */
```

codegen itself is **unchanged**. We just insert a peephole function, which reads the buffer's contents and rewrites them, between codegen and stdout.

## 7.4.2 Splitting into lines

The peephole is easy to understand if you think "line by line". We split the buffer on `\n` and put it into an array:

```c
static char *lines[MAX_LINES];
static int n_lines;

static void split_lines(const char *buf, int len) {
    /* split buf on \n and store into lines[] */
}
```

Each `lines[i]` is one line (including the trailing `\n`). The peephole works on `lines[]`, setting positions it wants to rewrite to NULL or replacing them with a different string. At the end, only the non-NULL lines are flushed to `stdout`.

## 7.4.3 Pattern 1: `pushq %rax; popq %reg` → `movq %rax, %reg`

The most noticeable waste in the assembly that tiny-c's codegen outputs is in the last part of passing arguments for a function call:

```asm
movl $4, %eax
pushq %rax
movl $3, %eax
pushq %rax    ← push arg 1
popq %rdi     ← pop right after it
popq %rsi
movl $0, %eax
call f
```

**Right after** the last `pushq %rax` comes `popq %rdi`. This is "just moving the value put in `%rax` to `%rdi` by way of the stack" — a straight `movq %rax, %rdi` will do.

```asm
movl $4, %eax
pushq %rax
movl $3, %eax
movq %rax, %rdi   ← 2 lines become 1
popq %rsi
movl $0, %eax
call f
```

Implementation:

```c
for (int i = 0; i + 1 < n_lines; i++) {
    if (strcmp(lines[i], "  pushq %rax\n") != 0) continue;

    /* pushq %rax; popq REG → movq %rax, REG */
    if (strncmp(lines[i+1], "  popq ", 7) == 0) {
        char reg[16];
        sscanf(lines[i+1] + 7, "%15s", reg);
        free(lines[i]); free(lines[i+1]);
        char *combined = malloc(64);
        snprintf(combined, 64, "  movq %%rax, %s\n", reg);
        lines[i] = combined;
        lines[i+1] = NULL;
        i++;
    }
}
```

"lines[i] is `pushq %rax\n`, and lines[i+1] has the form `popq REG\n`" — we look for this pattern with strcmp / strncmp, and when it matches, replace lines[i] with a `movq` instruction and set lines[i+1] to NULL.

> **Alice**: So ever since Chapter 2, we've been stacking things on the table and grabbing them right back the next instant?
>
> **Bob**: There are quite a few spots like that. An adjacent `pushq` and `popq` can just be a single `movq` hand-off.
>
> **Alice**: And all this time I've been walking to the kitchen and back...

## 7.4.4 Pattern 2: `pushq %rax; popq %rax` → delete

This can also be handled in the same framework — if we push and then immediately pop into the same register, the push/pop pair itself is meaningless, so we delete both.

The implementation sits next to pattern 1:

```c
if (strcmp(lines[i+1], "  popq %rax\n") == 0) {
    free(lines[i]);   lines[i]   = NULL;
    free(lines[i+1]); lines[i+1] = NULL;
    i++;
    continue;
}
```

This pattern doesn't come up much in tiny-c's normal codegen, but it can appear as a result of expressions shrinking through AST optimization. We put it in as "insurance".

## 7.4.5 Pattern 3: removing dead code after `ret`

What was introduced in Chapter 5, "**always emit `movl $0, %eax; leave; ret` at the end of `gen_func`**" (to prevent falling off the end) — in a function that has an explicit `return` statement, this becomes unreachable (dead code).

```asm
main:
  ...
  movl $42, %eax    ← from return 42
  leave
  ret               ← the function exits here
  movl $0, %eax     ← not reached
  leave             ← not reached
  ret               ← not reached
.globl set          ← from here, the next function (label)
set:
  ...
```

After `ret`, until the next label is reached, it's "code that is never executed" — there's no problem deleting it.

Implementation:

```c
int dead = 0;
for (int i = 0; i < n_lines; i++) {
    if (!lines[i]) continue;
    if (!dead) {
        if (strcmp(lines[i], "  ret\n") == 0) dead = 1;
        continue;
    }
    /* dead state */
    if (!is_instr_line(lines[i])) {
        /* reached a label line or a directive → leave the dead state */
        dead = 0;
        continue;
    }
    /* instruction line → delete */
    free(lines[i]);
    lines[i] = NULL;
}
```

"When you see `ret`, enter the dead state; delete instruction lines; when a label or directive comes, leave the dead state" — that's all.

`ret` also appears **in the middle of a function**. For example, when each branch of an `if` does an early return, as in `if (cond) return 1; else return 2;`, a `ret` comes out somewhere other than the end of the function too:

```asm
  cmpl $0, %eax
  je .Lelse_0
  movl $1, %eax        ← then clause
  leave
  ret                  ← a ret in the middle
  jmp .Lendif_0        ← not reached, and gets deleted
.Lelse_0:              ← the dead state is cleared here
  movl $2, %eax
  leave
  ret
.Lendif_0:
  ...
```

The `jmp .Lendif_0` after `ret` is unreachable (because the function exits just before it). It is deleted as an instruction line while still in the dead state. At the next label, `.Lelse_0:`, the dead state is cleared — even if it can't be reached by the straight-line control flow of `ret`, **a label can be the jump target of a `jmp` / `je` from somewhere else**, so the code after a label has to be treated as "possibly reachable" and kept. This way the code of the `else` clause properly stays. **"A ret in the middle" and "a ret at the end" are handled by the same rule**.

`is_instr_line` is a helper that decides **"is this a line with an executable instruction"**:

- Starts with whitespace (it's indented) → looks like an instruction
- But if the first non-whitespace character is `.`, it's a **directive** (`.text` `.globl` `.section` and so on) — not an instruction
- If it doesn't start with whitespace, it's a **label** (`main:` `.LS0:` and so on)

If directives or labels were misjudged as "instructions", even `.section .rodata` would get deleted. We classify carefully.

```c
static int is_instr_line(const char *line) {
    if (!line) return 0;
    if (line[0] != ' ' && line[0] != '\t') return 0;  /* label */
    const char *p = line;
    while (*p == ' ' || *p == '\t') p++;
    if (*p == '.') return 0;                          /* directive */
    if (*p == '\n' || *p == '\0') return 0;           /* empty line */
    return 1;
}
```

## 7.4.6 The limits of the peephole

Quite a lot of waste still remains that this approach, which looks only at two adjacent lines, cannot remove. For example:

```asm
leaq -8(%rbp), %rax    ← &x
pushq %rax              ← save addr
movl $5, %eax           ← compute rhs
popq %rcx               ← restore addr to %rcx
movl %eax, (%rcx)       ← *rcx = eax
```

This is the code generated for `int x = 5;`. Inside `leaq -8(%rbp), %rax; ...; movl %eax, (%rcx)`, the `pushq` and `popq` are **apart** (with `movl $5, %eax` in between), so the adjacent-2-line peephole can't find it. It really ought to take just the single line `movl $5, -8(%rbp)`.

To get this:

- Treat "**an assignment whose rhs is an immediate**" specially at the AST level (emit `movl $C, addr` directly in codegen).
- Or a peephole after codegen that follows the correspondence between push and pop with **a window of 3 to 4 lines** (more complex).

tiny-c's peephole has only 2 kinds: adjacent 2 lines, and the block after `ret`.

## 7.4.7 The peephole passes don't depend on order

The 3 patterns we implemented **don't interfere with each other**:

- Fusing pushq/popq is a replacement of 2 adjacent lines, and doesn't affect the deletion after ret.
- The deletion after ret only deletes the lines after it, and doesn't affect the push/pop fusion.

So whether `peephole_pushpop()` or `peephole_dead_after_ret()` is called first doesn't affect the result. In complex optimizations, the order changes the result (→ pass scheduling).

## Next

In the last section, 7.5, we line up the diff of the whole of `optimize.c` and the changes to `main.c`, and show a before-and-after demo.

---

**Next:** [7.5 Complete form and build](05_build.md)
