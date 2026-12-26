# 7.3 Block scope

![](../../images/play-ch07-03-camping.png)

In C, `{ ... }` is not just a grouping of statements; it is also a **scope** that delimits the lifetime of the variables declared inside it. In separate blocks, as in `{ int x = 1; } { int x = 2; }`, a variable with the same name can be redeclared — tiny-c up to Chapter 6 rejected this as a "redeclaration error". In this section we remove that restriction.

**This assumes the previous section (backpatching)**. If you add scopes to Chapter 6's two-phase codegen, you get the complexity of tracking the same scope state **in sync** in both Phase 1 (collect) and Phase 2 (generate). Because the previous section made things single-pass, scope operations only need to be built into the flow of codegen **once**.

How `locals` and the stack frame change when entering and leaving a block is shown with a figure in B.4 in [Appendix B](../appendix/b_symtab.md).

## 7.3.1 Data structure — tracking scopes

The state we add for scope management is the following:

```c
#define MAX_SCOPE 64
static LVar *scope_top[MAX_SCOPE];   /* locals head when entering the scope */
static int frame_save[MAX_SCOPE];    /* frame_size when entering the scope */
static int scope_depth;

static int max_frame_size;           /* the largest frame_size reached so far */
```

The idea is simple:

- **The `locals` linked list** always represents "only the variables visible right now"
- When **entering** a scope, save the current `locals` head and `frame_size`
- When **leaving** a scope, restore the saved values (= locals is rolled back, and frame_size goes back too)

`scope_top[scope_depth]` is "**the locals head at the moment we entered that scope**" — when leaving, we just put this value back into `locals`, and the variables declared inside the block automatically drop off the list. `frame_save[scope_depth]` follows the same idea, letting sibling blocks **reuse the same stack slots**.

However, rewinding `frame_size` would lose the value we should use for the prologue's `subq $N` — so we separately track "the largest `frame_size` ever reached so far" with **`max_frame_size`**. Backpatching uses this `max_frame_size` to rewrite `subq`.

## 7.3.2 The 2 functions for scope operations

```c
static void enter_scope(void) {
    scope_top[scope_depth] = locals;
    frame_save[scope_depth] = frame_size;
    scope_depth++;
}

static void exit_scope(void) {
    scope_depth--;
    locals = scope_top[scope_depth];      /* roll back → variables in the block become invisible */
    frame_size = frame_save[scope_depth]; /* rewind → sibling blocks reuse the slots */
}
```

Just 6 lines. **`enter_scope`** saves the current state, and **`exit_scope`** just restores it. With this, "the variables declared in this scope" automatically disappear from `locals`, and the `frame_size` they took up is released too.

## 7.3.3 The scope boundary of `add_local`

Rejecting redeclarations within a scope while allowing same-name declarations in another scope — this is achieved just by controlling the **scan range** of `add_local`'s duplicate check:

```c
static LVar *add_local(char *name, Type *type) {
    LVar *bound = (scope_depth > 0) ? scope_top[scope_depth - 1] : NULL;
    for (LVar *v = locals; v != bound; v = v->next) {   /* scan only the current scope */
        if (strcmp(v->name, name) == 0) {
            fprintf(stderr, "redeclared variable: %s\n", name);
            exit(1);
        }
    }
    int sz = round_up_8(type_size(type));
    frame_size += sz;
    if (frame_size > max_frame_size) max_frame_size = frame_size;  /* update the peak */
    LVar *v = calloc(1, sizeof(LVar));
    v->name = name; v->type = type; v->offset = frame_size;
    v->next = locals; locals = v;
    return v;
}
```

The scan range is the half-open interval **head ↓ scope_top[depth-1]** — it covers only "the variables already declared in this scope". It doesn't touch anything beyond that (variables of outer scopes), so **shadowing** (the phenomenon where, when you declare a different variable in an inner scope with the same name as a variable in the outer scope, the outer variable is temporarily hidden) works correctly (even if there is an outer variable with the same name, there is no redeclared error, and the new variable is registered in a separate slot).

## 7.3.4 Building it into codegen

The scope operations are called in 3 places:

```c
case NODE_BLOCK:
    enter_scope();
    for (NodeList *l = node->stmts; l; l = l->next)
        gen_stmt(l->node);
    exit_scope();
    return;
```

And at the head of `gen_func` we enter the function scope, and leave it at the end:

```c
static void gen_func(Node *fn) {
    locals = NULL;
    frame_size = 0;
    max_frame_size = 0;
    scope_depth = 0;
    /* ... prologue + subq placeholder ... */

    enter_scope();   /* function scope: the parameters live here */
    /* ... add_local + spill for the parameters ... */
    gen_stmt(fn->body);
    exit_scope();

    /* ... epilogue ... */

    /* backpatch: fill in subq with max_frame_size */
    int aligned_frame = (max_frame_size + 15) & ~15;
    ...
}
```

Points:

- For backpatching, use **`max_frame_size`, not `frame_size`**. When leaving a scope, `frame_size` is rewound, but `max_frame_size`, as the place we save to, keeps holding "the largest value ever reached".
- Because it is single-pass, the scope operations also ride on the straight-line flow of codegen. With Chapter 6's two-phase design there would be complexity like "reproducing Phase 1's scope state in Phase 2", but that's not there.

## 7.3.5 Example: slot reuse

```c
int main() {
    { int a = 1; int b = 2; }   /* a, b */
    { int c = 3; int d = 4; }   /* c, d (← same slots as a, b) */
    return 0;
}
```

How it runs:

| Step | locals (head→) | frame_size | max_frame_size |
|---------|---------------|-----------|----------------|
| enter function scope | (empty) | 0 | 0 |
| enter the first `{` | (empty) | 0 | 0 |
| `int a` | a | 8 | 8 |
| `int b` | b → a | 16 | 16 |
| leave the first `}` | (empty) | 0 | 16 ← peak is kept |
| enter the second `{` | (empty) | 0 | 16 |
| `int c` | c | 8 | 16 |
| `int d` | d → c | 16 | 16 |
| leave the second `}` | (empty) | 0 | 16 |

In the end, `max_frame_size = 16`. Backpatching fills in `subq $16, %rsp` — 4 variables, yet the stack only needs 16 bytes.

> **Alice**: There are 4 whole variables, and 16 bytes of stack is enough?
>
> **Bob**: Once the first block is done, `a` and `b` give up their seats to `c` and `d`.
>
> **Alice**: Like a restaurant with fast table turnover.
>
> **Bob**: And the place is only as big as its busiest hour.

## 7.3.6 Shadowing an outer variable

```c
int main() {
    int x = 5;          // outer scope
    { int x = 10;       // inner scope. Hides the outer x
      return x;         // → 10
    }
    return x;           // not reached here, but would be 5 if it were
}
```

When `int x = 10;` is declared inside, `add_local`'s duplicate check scans **the half-open interval up to scope_top[2] = the outer x** (= the inner locals are empty), so no collision is detected. A new LVar is created in a separate slot (offset = 16) and pushed onto the head of `locals`.

For the inner `return x;`, `find_var("x")` searches **from the head of locals**, so the inner x (offset 16, value 10) is found first.

When `exit_scope` runs at the inner `}`, `locals` is rolled back to the outer x, and `frame_size` also goes back to 8. After this, `find_var("x")` returns the outer x (offset 8, value 5).

## 7.3.7 Chapter 6's choice vs. Chapter 7's choice

| | Up to Chapter 6 | Chapter 7 |
|---|------------|-----------|
| Block scope | not handled (a flat table) | yes |
| `{ int x=1; }{ int x=2; }` | redeclaration error | OK |
| Slot reuse | none | yes (in sibling blocks) |
| Range of `add_local`'s check | all of locals | current scope only |

## Next

In the next section, 7.4, we look at the last piece of optimization — **peephole optimization**, which looks over the generated asm and rewrites adjacent instructions. Like the single pass (backpatching), this too is a device that runs on the memory buffer.

---

**Next:** [7.4 Peephole optimization](04_peephole.md)
