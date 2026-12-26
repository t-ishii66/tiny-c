# 6.3 Global variables and string literals

![](../../images/play-ch06-03-water-play.png)

Up to Chapter 5, all data was **on the stack**: local variables inside a function's frame, and temporary values from push/pop. In Chapter 6, for the first time, we put data **outside the stack** — global variables in `.bss`, and string literals in `.rodata`.

## 6.3.1 A few ELF sections

An executable on x86-64 Linux (ELF format) is divided into several **sections**. The ones used in the assembly that tiny-c outputs are the following:

| Section | Use | Properties |
|----------|------|------|
| `.text`     | function bodies (executable code) | readable + executable |
| `.bss`      | zero-initialized data | readable and writable, no bytes are written to the file (filled with zeros at load time)|
| `.rodata`   | read-only data (constants) | read only, not executable |
| `.data`     | initialized data | readable and writable (not used in tiny-c)|

Until now there was only `.text`. In Chapter 6 the remaining two appear as well.

## 6.3.2 Global variables: `.bss`

In tiny-c, global variables such as `int g;` have **no initializer** — they are zero-initialized. That is exactly what `.bss` is for.

Example assembly output:

```asm
  .bss
  .globl g
g:
  .zero 4

  .globl arr
arr:
  .zero 40
```

- `.bss` switches the section.
- `.globl g` makes it externally visible (visible to the linker).
- `g:` is a **label** (it gives a name to that position).
- `.zero 4` reserves a 4-byte zero area (in the ELF, what is recorded is not an actual byte sequence but "just the size").

`int g;` is 4 bytes, `int arr[10];` is 40 bytes, `char *gp;` is 8 bytes — the `.zero` argument changes with the size of the type.

## 6.3.3 Accessing globals: `name(%rip)`

Local variables were referenced with `-off(%rbp)`. Globals are referenced with **PC-relative addressing**:

```asm
  leaq g(%rip), %rax       # %rax = address of g
  movl (%rax), %eax        # read the value of g

  movl %eax, g(%rip)       # write to g (the direct form works too)
```

`g(%rip)` is a mechanism in which the linker resolves "the relative offset from `%rip` (the instruction pointer) to `g`". It works correctly even when the executable is loaded at an arbitrary address (**position-independent code**, PIC).

tiny-c's `gen_addr(IDENT g)` determines whether the variable is global or local and emits the appropriate instruction:

```c
if (v->is_global)
    fprintf(out, "  leaq %s(%%rip), %%rax\n", v->name);
else
    fprintf(out, "  leaq -%d(%%rbp), %%rax\n", v->offset);
```

Because `gen_addr` absorbs the difference between global and local, nothing in `gen_expr` or `NODE_ASSIGN` needs to change. This too is an effect of the lvalue abstraction.

## 6.3.4 Extending the symbol table

We keep two symbol tables, one for locals and one for globals:

```c
static LVar *locals;     /* per-function */
static LVar *globals;    /* program-wide */
```

Add an `is_global` flag and a `Type *type` to the `LVar` struct:

```c
struct LVar {
    char *name;
    int offset;        /* for locals: -offset(%rbp) */
    Type *type;
    int is_global;     /* 1 means %rip-relative; offset is not used */
    LVar *next;
};
```

You might think: if the two lists are kept separately, isn't `is_global` unnecessary? The reason is that `find_var` searches across both lists and returns **a unified `LVar*`** — the receiving side (`gen_addr` and so on) holds only that one `LVar*`, so the LVar itself needs to carry "which list it came from".

`find_var(name)` searches locals → globals in that order. If there is a local with the same name, it takes priority — **shadowing between local and global** matches C. Note that Chapter 6 does not handle block scope; inside a function there is one flat table (declaring a local of the same name in another block is a redeclaration error). This is introduced in Chapter 7.

At the entry to codegen:

1. Go around the whole program once, and register every `NODE_GLOBAL_VAR_DECL` in the `globals` table.
2. After that, `gen_func` the functions in order. Each function resets `locals`, while globals remain accessible.

Now, from inside a function body, you can write to a global as in `g = 42`.

## 6.3.5 String literals: `.rodata`

A string literal `"hello"` is **read-only data**. We put it in `.rodata`. Each literal gets a unique label `.LSn`, and the code refers to its address.

```asm
  .section .rodata
.LS0:
  .byte 104, 101, 108, 108, 111, 0
```

The `.byte` directive puts a byte sequence of the given values at that position. `104, 101, ...` are the ASCII of `'h'`, `'e'`, .... The final `0` is the C string terminator `'\0'`.

There is also a handy directive, `.string "hello"`, but tiny-c writes the bytes directly (to avoid differences in how escape sequences are interpreted).

The **value** of a string is "the starting address of that data":

```asm
  leaq .LS0(%rip), %rax      # %rax = address of "hello"
```

This is what gets assigned to `char *s` or passed as an argument to `printf`.

## 6.3.6 Managing string literals

To distinguish multiple string literals, during code generation we keep adding them to a **string literal table**, and at the end output them all together to `.rodata`:

```c
typedef struct StrLit {
    char *str;
    int len;
    int label;        /* number for .LS0, .LS1, ... */
    StrLit *next;
} StrLit;

static StrLit *strs;
static int str_count;

static int add_string(char *str, int len) {
    StrLit *s = calloc(1, sizeof(StrLit));
    s->str = str;
    s->len = len;
    s->label = str_count++;
    s->next = strs;
    strs = s;
    return s->label;
}
```

`gen_expr(NODE_STRING_LIT)` calls `add_string` to get a label number, and emits `leaq .LSn(%rip), %rax`.

```c
case NODE_STRING_LIT: {
    int n = add_string(node->str_val, node->str_len);
    fprintf(out, "  leaq .LS%d(%%rip), %%rax\n", n);
    return;
}
```

Finally, at the end of `codegen()`, we switch to `.rodata` and line up all the literals in the form `.LS0`, `.LS1`, ....

The correspondence between the `strs` chain and `.rodata` is shown with a figure in B.6 in [Appendix B](../appendix/b_symtab.md).

## 6.3.7 Handling char values

A character literal `'a'` is treated as an `int` value (97). In the AST it is `NODE_CHAR_LIT(int_val=97)`. codegen just emits `movl $97, %eax` — it can be treated the same as `INT_LIT`.

```c
case NODE_CHAR_LIT:
    fprintf(out, "  movl $%d, %%eax\n", node->int_val);
    return;
```

For `char c = 'A';`:
- The right side `'A'` is `movl $65, %eax` (a 4-byte value)
- The left side `c` is of type `char` → a 1-byte store with `movb %al, (%rcx)`
- `%al` is the lowest 1 byte of `%eax`, so the value 65 of `'A'` is written as is

For `return c;`:
- Read `c`: `movsbl -off(%rbp), %eax` (sign-extend 1 byte to 4 bytes)
- Return the 65 in `%eax` as the return value

## 6.3.8 Size-specific spill of function arguments

In Chapter 5, argument spill was `movl %edi, -off(%rbp)` (4 bytes), period. In Chapter 6, a pointer argument such as `char *s` is passed as 8 bytes, so we need a branch:

```c
int sz = t->is_pointer ? 8 : 4;
if (sz == 8)
    fprintf(out, "  movq %s, -%d(%%rbp)\n", arg_regs64[i], v->offset);
else
    fprintf(out, "  movl %s, -%d(%%rbp)\n", arg_regs32[i], v->offset);
```

The `s` in `int strlen(char *s)` is a `char *` (pointer), so `movq %rdi, -8(%rbp)`. The `v` in `int set(int v)` is an `int`, so `movl %edi, -8(%rbp)`.

## 6.3.9 It all connects: Hello, world

```c
int main() {
    char *s = "hello";
    printf("%s\n", s);
    return 0;
}
```

1. Parser: receives `STRING_LIT "hello"` and stores it in a node.
2. Start of codegen: the `.text` section, the `main:` label, the prologue.
3. `char *s = "hello";`:
   - `gen_addr(s)` → `leaq -8(%rbp), %rax`, saved with `pushq %rax`.
   - `gen_expr(STRING_LIT "hello")` → gets label 0 with `add_string`, `leaq .LS0(%rip), %rax` (`%rax` = address of `"hello"`).
   - `popq %rcx` (`%rcx` = address of `s`'s slot).
   - store with `movq %rax, (%rcx)` — the address of `"hello"` is written into `s`'s slot.
4. `printf("%s\n", s);`:
   - push_args **pushes the arguments in reverse order** (so that the first argument is pushed last and ends up at the top of the stack).
   - First push arg 2 = `s`: `gen_expr(s)` → `leaq -8(%rbp), %rax; movq (%rax), %rax`, push.
   - Next push arg 1 = `"%s\n"`: `gen_expr(STRING_LIT "%s\n")` → label 1 with `add_string`, `leaq .LS1(%rip), %rax`, push.
   - pop `%rdi` ← top of the stack = address of `"%s\n"` (= arg 1), pop `%rsi` ← the one below = value of s (= address of `"hello"`, arg 2).
   - `movl $0, %eax; call printf`.
5. `return 0;` → `movl $0, %eax; leave; ret`.
6. End of codegen:
   - The `.bss` section (empty in this program).
   - Switch to `.section .rodata` and emit `.LS0: .byte 104, 101, 108, 108, 111, 0` and `.LS1: .byte 37, 115, 10, 0`.

The whole generated assembly is shown in [6.4.7](04_build.md).

Link it, run it, and `hello` is printed. The moment tiny-c became a language that "**can call printf**".

> **Alice**: Hello, world came out! Took six whole chapters, though.
>
> **Bob**: One line to use it, six chapters to build it.
>
> **Alice**: So we've finally caught up with page one of a beginner's book.

## Summary

- Global variables are allocated in the `.bss` section with `name: .zero N`, and referenced with `leaq name(%rip), %rax`.
- The difference between global / local is absorbed by `gen_addr`.
- String literals go in `.rodata` with a unique label `.LSn:`, and their value (an address) is taken with `leaq .LSn(%rip), %rax`.
- A character literal `'a'` is just an integer value. Stores into a `char` variable use `movb`, loads use `movsbl`.
- Spill of pointer arguments uses `movq` (8 bytes).

## Next

In the next section, 6.4, we line up the complete form of all the files and go all the way through the Hello, world demo.

---

**Next:** [6.4 Complete form and build](04_build.md)
