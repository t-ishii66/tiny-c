# 6.2 lvalue and rvalue — the world of `gen_addr`

![](../../images/play-ch06-02-toy-tea.png)

The left and right sides of `x = 5`, the left and right sides of `*p = 10`, `a[i]` — the viewpoint that lets us handle all of these uniformly is **lvalue / rvalue**. Chapter 6's codegen computes these two in separate functions.

## 6.2.1 Review: rvalues are the world up to Chapter 5

As introduced on the Chapter 6 cover, the essence of the distinction is **"whether it has an address"**:

- **rvalue** — just a value, with no address (`42`, `x + 1`, `f(2)`, and so on)
- **lvalue** — a place that has an address (`x`, `*p`, `a[i]`, and so on)

Up to Chapter 5, the promise of `gen_expr` was "put **the value of the expression** in `%eax` (or `%rax`)". Whether it is `x + 1`, `f(2)`, or `42`, when it finishes the value is held in `%eax` — this is an rvalue (the address doesn't matter, only the value).

In Chapter 3 there was exactly one lvalue-like operation: in `NODE_ASSIGN`, when the left side is an `IDENT`, find the offset with `find_local(name)` and write with `movl %eax, -off(%rbp)`. This was special handling **"limited to the lvalue called a variable"**.

In Chapter 6, the **places that have an address** (= lvalues) increase:

- `x` (the address of the variable's slot, since Chapter 3)
- `*p` (the memory p points to, new)
- `a[i]` (the address of the i-th element of an array, new)

We want to handle all of these with "**a function that computes an address**". That is **`gen_addr`**.

## 6.2.2 Where an lvalue is needed — only two places in tiny-c

Chapter 6's codegen consists of the following two functions:

```c
/* gen_expr: puts the expression's VALUE in %eax/%rax (rvalue) */
static void gen_expr(Node *node);

/* gen_addr: puts the lvalue's ADDRESS in %rax */
static void gen_addr(Node *node);
```

**In tiny-c, "an address is needed" in only the following 2 places** (= the places that require an lvalue):

1. **The left side of `NODE_ASSIGN`** — we need the address to write to
2. **The operand of the `&` operator** — we want to return the address itself as a value

In every other context (`return x;`, `y = x + 1;`, the `x` inside `f(x)`, and so on), the expression is used **as a value**. The `x` placed there is still an lvalue; it's just that what the user side asks for is a value, not a place. The value is prepared by `gen_expr`. Inside, it gets the address with `gen_addr` and then loads from there (6.2.6).

What `gen_stmt` calls is always `gen_expr`; `gen_addr` is never called directly.

## 6.2.3 The lvalue / rvalue correspondence table — note the difference between `int x` and `char *p`

Once pointers and arrays come in, there are **multiple places that have an address**. The difference between a type with only one place, like `int x`, and a type with two places, like `char *p` (the pointer variable itself, and what it points to), changes the number of lvalue / rvalue combinations.

### The case of `int x;` — one place with an address

| Notation | lvalue (address) | rvalue (value) |
|------|------------------|-------------|
| `x` | `&x` (the address of the x variable's slot) | the int loaded from x's slot |

### The case of `char *p;` — two places with an address

**Two places that have an address** are involved with the pointer variable `p`:
- **`p`'s own slot** — the 8-byte area allocated as the pointer variable. Its address is `&p`
- **What `p` points to** — the memory indicated by the contents of `p` (= the address of another place). Its address is the value of `p` itself

Each has an lvalue / rvalue:

| Notation | lvalue (address) | rvalue (value) | Example |
|------|------------------|-------------|----|
| `p` | `&p` (the address of the p variable's slot) | the address value loaded from p's slot | lvalue: `p = some_addr;` / rvalue: `q = p;` |
| `*p` | the rvalue of `p` itself (= the address it points to)| the char loaded from that address | lvalue: `*p = 'x';` / rvalue: `c = *p;` |

The point to notice: **the lvalue of `*p` matches the rvalue of `p`**. With `char c = 'x'; char *p = &c;`, let's line up the values we put in `%rax`.

![The values put in %rax for char c = 'x'; char *p = &c;: the address of p's slot (the rvalue of &p, and also the lvalue of p), the address of c (p; the rvalue of p, and also the lvalue of *p), and 'x' (the rvalue of *p) are connected from left to right by one load each. From p, * moves one step right (*p) and & moves one step left (&p)](../../images/diagrams/en/fig-6-1.svg)

Each load, going from left to right, gives the value one step to the right. The lvalue (place) of an expression sits one step to the left of that expression's rvalue (value). The rvalue of `p` is the address of `c` in the middle, which is one step to the left of `'x'`, the value of `*p` — in other words, it is also the lvalue of `*p`.

`*` moves one step to the right (adds one load), and `&` moves back one step to the left (removes one load). Only the direction is reversed, so we say "`&` and `*` are symmetric".

> **Alice**: No matter how many times I read about pointers, my head gets all tangled up...
>
> **Bob**: `*` just follows one step, and `&` just goes back one step. That's why `&*p` comes back to `p`.
>
> **Alice**: So `&*&*&*p` is `p` too?
>
> **Bob**: Yes. But write code like that and people will hate you.
>
> **Alice**: Heh heh.

### The case of `int a[5];` — the array-specific rule (decay)

> **decay (implicit array → pointer conversion)**: a rule of the C language spec that when you **use an array name as a value** in an expression, it is automatically treated as "the address of the first element" (= a pointer value). In `int a[5]; int *p = a;`, the `a` is converted to `&a[0]` and assigned to `p`. The array itself has no "value as an rvalue"; in an rvalue context it turns into an address — that is what decay is.

| Notation | lvalue (address) | rvalue (value) |
|------|------------------|-------------|
| `a` | `&a` = the array's starting address | the rvalue **decays to an address** (= same as the lvalue)|
| `a[i]` | the array's starting address + `i` × element size | the value loaded from that address |

### Summary of the rules

- **`gen_addr` takes care of everything up to computing the address**, and **`gen_expr` is that with a load stacked on top**
- With a pointer variable, you need to keep in mind the **2 levels** `p` and `*p`
- The rvalue of an array name becomes the same as its lvalue through decay — this is a peculiarity of C

In the following items, we first look at getting the address of each notation on the **lvalue side** (6.2.4), then **the side that uses lvalues** (6.2.5), and finally the **rvalue side** (6.2.6).

## 6.2.4 The lvalue side — getting the address (`gen_addr`)

The promise of `gen_addr`: **put the address of the target (lvalue) in `%rax`**. All three cases — `IDENT`, `*`, `a[i]` — keep this promise when they return.

```c
static void gen_addr(Node *node) {
    switch (node->kind) {
    case NODE_IDENT: { ... }                  /* 6.2.4.1 */
    case NODE_UNARY: if (node->op == '*') ... /* 6.2.4.2 */
    case NODE_INDEX: { ... }                  /* 6.2.4.3 */
    default:
        fprintf(stderr, "not an lvalue\n");
        exit(1);
    }
}
```

Reaching the `default` case is the error "tried to take the address of a node that is not an lvalue".

### 6.2.4.1 The address of an `IDENT` (variables such as `x`, `p`, `a`)

```c
/* inside gen_addr's switch — lvalue side, puts the address in %rax */
case NODE_IDENT: {
    LVar *v = find_var(node->name);
    if (v->is_global)
        fprintf(out, "  leaq %s(%%rip), %%rax\n", v->name);    /* %rax = address of the global variable */
    else
        fprintf(out, "  leaq -%d(%%rbp), %%rax\n", v->offset); /* %rax = address of the local variable */
    return;
}
```

`int x`, `int *p`, and `int a[5]` are all handled with **the same single instruction** as an IDENT.

Note that in tiny-c **every variable is allocated on the stack in 8-byte units** (to keep the offset calculation simple, `add_local` does `round_up_8` inside). When the type size is not a multiple of 8, it is extended by that much padding:

| Declaration | Type size | After extending to 8-byte units | Result of `gen_addr(IDENT)` (`%rax`) |
|------|----------|--------------------|----------------------------------|
| `int x` | 4 | 8 | the starting address of `x`'s slot |
| `int *p` | 8 | 8 | `&p` (`p`'s own slot, not what it points to. The address of what it points to is 6.2.4.2) |
| `int a[5]` | 20 | 24 | the address of the array's first byte (= `&a[0]`)|

Local variables are taken with `-off(%rbp)`, and global variables with `name(%rip)` (a PC-relative reference).

**The trick for arrays**: `int a[5]` has a type size of 20 bytes, and extended to 8-byte units it occupies 24 bytes. `add_local` at variable registration time increases `frame_size` by 24 bytes and sets `v->offset` to "the difference between the array's first byte and %rbp". So `leaq -off(%rbp), %rax` alone gives `&a[0]`. A subscript calculation like `a + i * element size` does not appear here — that is the job of `NODE_INDEX`, which handles `a[i]` (6.2.4.3).

### 6.2.4.2 The address of `*p`

The address of `*p` is the address that `p` points to, that is, the **value** of `p` (in the figure in 6.2.3, the rvalue of `p` was the lvalue of `*p`). So `gen_addr` only has to call `gen_expr` on `p` to get its value.

```c
/* inside gen_addr's switch — lvalue side, puts the address of *p in %rax */
case NODE_UNARY:
    if (node->op == '*') {
        /* address of *p = value of p. Both the left side of `*p = 10;` and `&(*p)` go through here */
        gen_expr(node->operand);
        return;
    }
    break;
```

When `p` is at `-8(%rbp)`, `gen_expr(p)` emits the following 2 instructions. It gets `&p` with the same `leaq` as in 6.2.4.1, and loads once to get the value of `p`.

```asm
  leaq -8(%rbp), %rax     # &p (p's own slot)
  movq (%rax), %rax       # load: value of p = address of *p
```

### 6.2.4.3 The address of `a[i]` (the `[]` syntax — for arrays and pointers alike)

What we handle here is `NODE_INDEX` in the AST, that is, when **the `[]` syntax** is used. Whether the lhs is **an array name `a`** or **a pointer `p`**, it becomes the same `NODE_INDEX` node and comes to this 6.2.4.3:

- `a[i]` → `NODE_INDEX(a, i)` → 6.2.4.3
- `p[i]` → `NODE_INDEX(p, i)` → 6.2.4.3
- `*(p + i)` → `NODE_UNARY * → NODE_BINARY +` → **does not come to 6.2.4.3**. In tiny-c it is a compile error (described below)

The address of `a[i]` is found by adding `i` × element size to the base address. This calculation is done inside `gen_addr`, but the base address is found by calling `gen_expr`, not `gen_addr`, on the lhs. That's because the base address is the **value** of the lhs. The value of an array `a` becomes the address of its first element, `&a[0]`, through decay (6.2.6.1), and the value of a pointer `p` is the address it points to itself. If we called `gen_addr`, for `p` we would get back the address of `p`'s own slot, `&p`.

```c
/* inside gen_addr's switch — lvalue side, puts the address of a[i] in %rax */
case NODE_INDEX: {
    Type *t = expr_type(node->lhs);
    int es = t->base_size;                     /* element size */
    gen_expr(node->lhs);                       /* base = value of lhs (&a[0] by decay for an array, the value itself for a pointer) */
    emit_push();                               /* save the base */
    gen_expr(node->rhs);                       /* %eax = i */
    fprintf(out, "  movslq %%eax, %%rax\n");   /* sign-extend to 64 bits */
    if (es != 1)
        fprintf(out, "  imulq $%d, %%rax\n", es);  /* %rax = i * element size (no multiply needed for char) */
    emit_pop("%rcx");                          /* %rcx = base */
    fprintf(out, "  addq %%rcx, %%rax\n");     /* %rax = base + i * element size = &a[i] */
    return;
}
```

For the **subscript `i`** of `a[i]` or `p[i]` (the `rhs` of `NODE_INDEX`), you can write **any expression** — an integer literal (`a[5]`), a variable (`a[n]`), a calculation (`a[j+1]`), or a function call (`a[f()]`). `gen_expr(node->rhs)` computes the value of the subscript into `%eax` at run time, so it works even if the subscript is not determined at compile time.

The element size can also be obtained with the same expression for arrays and pointers. The `base_size` field of the `Type` struct (`ast.h`) holds "the size of what the pointer points to" or "the element size of the array", so `t->base_size` gives the correct element size:

- Array name `a` (type `int[5]`) — `base_size` = 4 (the size of the array element `int`). The base is `&a[0]`, which `gen_expr(a)` returns through decay.
- Pointer `p` (type `int *`) — `base_size` = 4 (the size of the pointed-to `int`). The base is the value of `p`, which `gen_expr(p)` returns.

On top of that, it computes base + `i` × element size and puts the address in `%rax`.

Examples with concrete values:
- The address of `a[2]` with `int a[5]`: `&a[0] + 2 × 4 = &a[0] + 8` bytes
- The address of `s[3]` with `char *s`: `s + 3 × 1 = s + 3` bytes

These are not compile-time calculations; the generated assembly evaluates the same expression at run time. Even when the index is a constant, as in `a[2]`, tiny-c deliberately does not fold it and emits `imulq $4, %rax` (optimization is introduced in Chapter 7).

### The path to 6.2.4.3

That `gen_expr` is the entry point is a premise of all of Section 6.2 (see 6.2.2). For `a[i] = X;`, we come to `case NODE_INDEX` as the left side of ASSIGN by the following path:

![The call path of codegen for a[i] = ...: case NODE_INDEX finds the base with gen_expr(IDENT a) (it is an array, so it decays to &a[0])](../../images/diagrams/en/fig-6-2.svg)

### `*(p + i)` is made a compile error

In C, `*(p + i)` also points to the same element as `p[i]`. But the Chapter 6 tiny-c does not handle using `+` / `-` on pointers (**pointer arithmetic**). If either side of `+` / `-` is a pointer or an array, it stops with a compile error. `*(a + i)` and the difference between pointers `p - q` also give the same error.

```c
/* inside gen_expr's switch — + / - on pointers is an error */
case NODE_BINARY:
    if ((op is '+' or '-') && (lhs or rhs is a pointer/array)) {
        fprintf(stderr, "pointer arithmetic is not supported (use a[i])\n");
        exit(1);
    }
    ...                     /* int with int stays the addl / subl from Chapter 2 */
```

For accessing elements, writing `a[i]` / `p[i]` is enough. Pointer arithmetic is covered in Chapter 8 (Section 8.1).

## 6.2.5 The side that uses lvalues — `NODE_ASSIGN` and `&`

What actually uses the "address" obtained in 6.2.4 is ASSIGN and `&`.

### 6.2.5.1 `NODE_ASSIGN`

**ASSIGN always needs the address of the left side** — because writing a value there is the job of assignment. Whatever the form of the left side (`x` / `*p` / `a[i]`), it first calls `gen_addr(node->lhs)` to get the lvalue's address, saves it, and then computes the right side.

```c
/* inside gen_expr's switch — uses an lvalue internally to write */
case NODE_ASSIGN: {
    gen_addr(node->lhs);    /* compute the address of lhs (6.2.4) */
    emit_push();            /* save it on the stack */
    gen_expr(node->rhs);    /* value of rhs into %eax (6.2.6) */
    emit_pop("%rcx");       /* %rcx = lhs address */
    Type *t = expr_type(node->lhs);
    int sz = t->is_pointer ? 8 : t->base_size;
    emit_store(sz);         /* *(%rcx) = %eax / %rax */
    return;
}
```

`x = 5;`, `p = some_addr;`, `*p = 10;`, `a[i] = 7;` — all the same pattern. **Whether it is an lvalue or not is concentrated into `gen_addr` emitting a "not an lvalue" error**.

### 6.2.5.2 The `&` operator

The value of `&x` is "the address of `x`". This is `gen_addr(x)` itself:

```c
/* inside gen_expr's switch — returns the rvalue of &x (an address value) */
case NODE_UNARY:
    if (node->op == '&') {
        gen_addr(node->operand);    /* %rax = address of x */
        return;
    }
    ...
```

It just calls `gen_addr` inside `gen_expr`. An ordinary identifier read (`gen_expr(x)`, 6.2.6.1) would go on to load the value from the address obtained with `gen_addr` (= refer to the address in `%rax`, read the contents of the memory that address points to, and overwrite `%rax` with it), but `&x` skips that load. As a result, **the address stays in `%rax` as is, and the data that address points to is not touched**.

## 6.2.6 The rvalue side — getting the value (`gen_expr`)

The side that puts the **value** of each notation (`x` / `*p` / `a[i]`) in `%eax` / `%rax`. The basic pattern is "get the address with `gen_addr`, then load from there".

### 6.2.6.1 Reading an `IDENT` as a value (array decay too)

What we handle here is `case NODE_IDENT` in `gen_expr`'s `switch` — the place that reads a single identifier, like `x`, `p`, or `a`, as a value. In Chapter 3, `movl -off(%rbp), %eax` alone was enough. In Chapter 6 we look at the variable's type, and it splits two ways.

- **Scalars and pointers** (`int x`, `int *p`): find the variable's address with `gen_addr`, and load from there.
- **Arrays** (`int a[5]`): find the array's address with `gen_addr`, and **return without loading**.

```c
/* inside gen_expr's switch — rvalue side, puts the identifier's value in %eax/%rax */
case NODE_IDENT: {
    LVar *v = find_var(node->name);
    if (v->type->is_array) {
        /* array names decay: value = address of the first element */
        gen_addr(node);
        return;
    }
    /* scalar or pointer: get the address and load */
    gen_addr(node);
    emit_load(type_size(v->type));
    return;
}
```

The array branch is C's **array → pointer decay** (6.2.3) itself. When you use an array name as a value, it becomes the address of the first element. Because the "value" and the "address" of an array are the same, the table in 6.2.3 described the rvalue of `a` as "decays to an address".

The result of `gen_addr` is the address of the first element as it is, because an array is its elements lined up with no gaps. Looking at `int a[3];`, the start of array `a` is also, as it is, the start of `a[0]`.

![The layout of int a[3] on the stack: a[0], a[1], a[2] are lined up 4 bytes each. &a and &a[0] are both -16(%rbp). The contents of a are 12 bytes and do not fit whole into %rax](../../images/diagrams/en/fig-6-3.svg)

The `&a` that `gen_addr(IDENT a)` finds (`leaq -16(%rbp), %rax`) is, as in the figure, the same value as `&a[0]`. On the other hand, an array has no value that can be read into `%rax`. The contents of `a` are 12 bytes, and they don't fit whole into `%rax` (8 bytes). Even if we loaded, we would just read the 8 bytes of `a[0]` and `a[1]` joined together as a single number.

#### Why it can stop at just the address

`gen_expr`, which is supposed to find a value, returns the address as is without loading. The reason this adds up is that the one calling `gen_expr(IDENT a)` is always the **parent node** above it in the tree, and the parent **uses that value as an address**. Let's look at `return a[1];`.

![The tree for return a[1];: the parent INDEX calls gen_expr on the child IDENT a, and &a[0] comes back (IDENT a returns with only gen_addr and does not load). INDEX adds 1 × 4 to it and loads, finding a[1]. The rhs is INT_LIT 1](../../images/diagrams/en/fig-6-4.svg)

```asm
  leaq -16(%rbp), %rax    # gen_expr(IDENT a): %rax = &a[0] by decay. No load
  pushq %rax              # INDEX: save the base
  movl $1, %eax           #   subscript 1
  movslq %eax, %rax
  imulq $4, %rax          #   1 × 4
  popq %rcx
  addq %rcx, %rax         #   %rax = &a[1]
  movl (%rax), %eax       # read just once, at the INDEX stage (6.2.6.3)
```

The `IDENT a` stage is only the `leaq` on the first line, and it does not read. Reading happens at the stage of the parent `INDEX`, where the element's address has been determined.

Other parents are the same: for `int *p = a;` it is stored into `p`, and for `foo(a)` it is passed as a pointer argument. In every case, the value received is used as an address.

When the contents of an element are needed, they are read at the parent's stage. So `gen_expr(IDENT a)` may finish its job as soon as it returns the address.

### 6.2.6.2 Reading `*p` as a value

The value of `*p` is "the value read from the address stored in p".

```c
/* inside gen_expr's switch — rvalue side, puts the value of *p in %eax/%rax */
case NODE_UNARY:
    if (node->op == '*') {
        gen_expr(node->operand);    /* %rax = value of p (= the address it points to) */
        Type *t = expr_type(node->operand);
        emit_load(t->base_size);    /* read from that address */
        return;
    }
    ...
```

The size for `emit_load` is "the element size of what p points to". 4 bytes for `int *p`, 1 byte for `char *s`.

Compared with `gen_addr(*p)` seen in 6.2.4.2, the only difference is "whether or not a load is put on top". This is what "`*` adds a load" means.

### 6.2.6.3 Reading `a[i]` as a value

```c
/* inside gen_expr's switch — rvalue side, puts the value of a[i] in %eax/%rax */
case NODE_INDEX: {
    /* put the element address in %rax with gen_addr, then load from there */
    gen_addr(node);                            /* %rax = &a[i] (6.2.4.3) */
    Type *t = expr_type(node->lhs);
    emit_load(t->base_size);                   /* %rax = value of a[i] */
    return;
}
```

It just puts one level of load on top of the `gen_addr` seen in 6.2.4.3.

### Contrasting the same `a[2]` as rvalue / lvalue

| Source | Path | Final value of `%rax` | What follows |
|--------|------|--------------|---------|
| `int b = a[2];` (right side, rvalue) | `gen_expr(NODE_INDEX)` → `gen_addr` internally → then load | the **value** of `a[2]` | store into `b`'s slot |
| `a[2] = 3;` (left side, lvalue) | ASSIGN calls `gen_addr(NODE_INDEX)` directly | the **address** of `a[2]` | compute the right side `3` and store to that address |

**Up to the address calculation, they are exactly the same**. The only difference is "after the address calculation, does a load follow to read the value / does a store follow to write". The symmetry of lvalue / rvalue makes `gen_addr` stand out as a shared part.

## 6.2.7 Size-specific load / store

### `emit_load`

```c
static void emit_load(int sz) {
    if (sz == 1)      fprintf(out, "  movsbl (%%rax), %%eax\n");
    else if (sz == 4) fprintf(out, "  movl (%%rax), %%eax\n");
    else              fprintf(out, "  movq (%%rax), %%rax\n");
}
```

`movsbl` (move-sign-extend-byte-to-long) sign-extends 1 byte and puts it into the 4-byte `%eax`. The char value gets signed extension, but for tiny-c's string processing this choice is no problem (it only handles values in the ASCII range).

### `emit_store`

```c
static void emit_store(int sz) {
    if (sz == 1)      fprintf(out, "  movb %%al, (%%rcx)\n");
    else if (sz == 4) fprintf(out, "  movl %%eax, (%%rcx)\n");
    else              fprintf(out, "  movq %%rax, (%%rcx)\n");
}
```

- `movb`: 1-byte store (char)
- `movl`: 4-byte store (int)
- `movq`: 8-byte store (pointer)

`%al` is the lowest 1 byte of `%rax`, `%eax` is the lower 4 bytes, and `%rax` as a whole is 8 bytes. We use different parts of the same register to write with the appropriate size.

> **Alice**: `%al`, `%eax`, and `%rax` — three whole names, and it's the same box?
>
> **Bob**: They're nested. The lower half of `%rax` is `%eax`, and the very bottom byte of that is `%al`.
>
> **Alice**: Like Russian nesting dolls!

## Summary

- An lvalue is required in only 2 places: **the left side of `NODE_ASSIGN`** and **the operand of `&`**. Everything else is an rvalue context.
- `gen_expr` computes the **rvalue (value)**, and `gen_addr` computes the **lvalue (address)** — both put the result in `%rax` (or `%eax`).
- A pointer variable `p` has **2 places** (`p` itself and what `*p` points to). Unlike a type with only a single place such as `int x`, `p` and `*p` each have an lvalue / rvalue.
- An array name **decays** in an rvalue context (becomes the address of the first element) — `gen_expr(IDENT array)` is a shortcut to `gen_addr`.
- ASSIGN absorbs the form of the left side (`x` / `*p` / `a[i]`) with `gen_addr(lhs)`. The case analysis on the lhs disappears.
- The size of load/store (`movb`/`movl`/`movq`, with `movsbl` sign-extending on load) is determined by the type.
- **In a word**: rvalue = lvalue + load. `&` removes a load, `*` adds a load.

## Next

In the next section, 6.3, we look at how to handle global variables (`.bss`) and string literals (`.rodata`) — that is, data that lives **outside the stack**.

---

**Next:** [6.3 Global variables and string literals](03_globals_strings.md)
