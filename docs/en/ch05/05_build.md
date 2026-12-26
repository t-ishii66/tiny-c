# 5.5 Complete form and build

![](../../images/play-ch05-05-sunflowers.png)

We lay out the differences from Chapter 4, then build and run recursion. In the generated assembly for a nested call (`f(1) + f(2)`), we watch for **the moment padding is inserted**.

## 5.5.1 lexer.l — adding the comma

Just add one line for `,` to Chapter 4's version.

```flex
","         { return ','; }                           /* added */
```

## 5.5.2 parser.y — a big extension

There are many differences, so only the key points. The complete version is `steps/ch05/src/parser.y`.

```yacc
%type <node> ... param
%type <list> stmts func_defs params param_list args arg_list

program
    : func_defs                  { program = new_program($1); }
    ;

func_defs                                              /* added */
    : /* empty */                { $$ = NULL; }        /* added */
    | func_def func_defs         { $$ = new_node_list($1, $2); }   /* added */
    ;                                                  /* added */

func_def
    : INT IDENT '(' params ')' '{' stmts '}'           /* params added */
                                 { $$ = new_func_def($2, $4, new_block($7)); }
    ;

params                                                 /* added */
    : /* empty */                { $$ = NULL; }        /* added */
    | param_list                 { $$ = $1; }          /* added */
    ;                                                  /* added */
param_list                                             /* added */
    : param                      { $$ = new_node_list($1, NULL); }     /* added */
    | param ',' param_list       { $$ = new_node_list($1, $3); }       /* added */
    ;                                                  /* added */
param                                                  /* added */
    : INT IDENT                  { $$ = new_ident($2); }               /* added */
    ;                                                  /* added */

primary
    : INT_LIT                    { $$ = new_int_lit($1); }
    | IDENT                      { $$ = new_ident($1); }
    | IDENT '(' args ')'         { $$ = new_call($1, $3); }    /* added */
    | '(' expr ')'               { $$ = $2; }
    ;

args                                                   /* added */
    : /* empty */                { $$ = NULL; }        /* added */
    | arg_list                   { $$ = $1; }          /* added */
    ;                                                  /* added */
arg_list                                               /* added */
    : expr                       { $$ = new_node_list($1, NULL); }     /* added */
    | expr ',' arg_list          { $$ = new_node_list($1, $3); }       /* added */
    ;                                                  /* added */
```

`%expect 1` (dangling-else) carries over from Chapter 4.

## 5.5.3 ast.h — two new node kinds, two new fields

```c
typedef enum {
    /* ... same as Chapter 4 ... */
    NODE_CALL,           /* added */
    NODE_FUNC_DEF,       /* signature changed (params added) */
    NODE_BLOCK,
    NODE_PROGRAM,        /* added */
} NodeKind;

struct Node {
    /* ... existing ... */
    NodeList *params;    /* added: NODE_FUNC_DEF */
    NodeList *args;      /* added: NODE_CALL */
};

Node *new_call(char *name, NodeList *args);                  /* added */
Node *new_func_def(char *name, NodeList *params, Node *body);/* signature changed */
Node *new_program(NodeList *funcs);                          /* added */
```

## 5.5.4 ast.c — constructors and print_ast

Add `new_call` and `new_program`. Change `new_func_def` to receive params. Add cases for `NODE_CALL` and `NODE_PROGRAM` to `print_ast`, and also display the parameter list for `NODE_FUNC_DEF`.

The complete version is `steps/ch05/src/ast.c`.

## 5.5.5 codegen.c — a major overhaul

We **redesign** the `codegen.c` we've been growing since Chapter 3.

Main changes:

- **Two-phase codegen**: build the symbol table first with `collect_locals`, then generate the body with `gen_func`.
- **Reserving in advance**: one `subq $aligned_frame, %rsp` in the prologue. No `subq` is emitted inside `var_decl`.
- **Tracking `stack_offset`**: increased and decreased by `emit_push`/`emit_pop`, and used to decide on padding at call time.
- **`gen_func`**: generates each function independently. Resets the symbol table and the frame.
- **Codegen for `NODE_CALL`**: push the arguments in reverse order → pop them into registers. Pad the alignment dynamically.
- **The `codegen` body**: generates, in a loop, the functions hanging under PROGRAM.

See `steps/ch05/src/codegen.c` for the complete version. An excerpt of just the key points:

```c
static const char *arg_regs64[] = {"%rdi", "%rsi", "%rdx", "%rcx", "%r8",  "%r9"};   /* added */
static const char *arg_regs32[] = {"%edi", "%esi", "%edx", "%ecx", "%r8d", "%r9d"};  /* added */

static int stack_offset;                                        /* added */

static void emit_push(void) {                                   /* added */
    fprintf(out, "  pushq %%rax\n");                            /* added */
    stack_offset++;                                             /* added */
}                                                               /* added */
static void emit_pop(const char *reg) {                         /* added */
    fprintf(out, "  popq %s\n", reg);                           /* added */
    stack_offset--;                                             /* added */
}                                                               /* added */

/* a case newly added inside gen_expr's switch */
case NODE_CALL: {                                               /* added */
    int pad = (stack_offset % 2) != 0;                          /* added */
    if (pad) {                                                  /* added */
        fprintf(out, "  subq $8, %%rsp\n");                     /* added */
        stack_offset++;                                         /* added */
    }                                                           /* added */
    int n_args = push_args(node->args);                         /* added */
    for (int i = 0; i < n_args; i++)                            /* added */
        emit_pop(arg_regs64[i]);                                /* added */
    fprintf(out, "  movl $0, %%eax\n");                         /* added */
    fprintf(out, "  call %s\n", node->name);                    /* added */
    if (pad) {                                                  /* added */
        fprintf(out, "  addq $8, %%rsp\n");                     /* added */
        stack_offset--;                                         /* added */
    }                                                           /* added */
    return;                                                     /* added */
}                                                               /* added */

static void gen_func(Node *fn) {                                /* added */
    locals = NULL; frame_size = 0; stack_offset = 0;            /* added */
    for (NodeList *l = fn->params; l; l = l->next)              /* added */
        add_local(l->node->name);                               /* added */
    collect_locals(fn->body);                                   /* added */
    int aligned = (frame_size + 15) & ~15;                      /* added */

    fprintf(out, "  .globl %s\n", fn->name);                    /* added */
    fprintf(out, "%s:\n", fn->name);                            /* added */
    fprintf(out, "  pushq %%rbp\n");                            /* added */
    fprintf(out, "  movq %%rsp, %%rbp\n");                      /* added */
    if (aligned > 0) fprintf(out, "  subq $%d, %%rsp\n", aligned);  /* added */

    int i = 0;                                                  /* added */
    for (NodeList *l = fn->params; l; l = l->next) {            /* added */
        int off = find_local(l->node->name);                    /* added */
        fprintf(out, "  movl %s, -%d(%%rbp)\n", arg_regs32[i], off);  /* added */
        i++;                                                    /* added */
    }                                                           /* added */
    gen_stmt(fn->body);                                         /* added */
    fprintf(out, "  movl $0, %%eax\n  leave\n  ret\n");         /* added: implicit return */
}                                                               /* added */

void codegen(Node *prog, FILE *output) {                        /* changed: Chapter 4 emitted the prologue directly here */
    out = output;
    label_count = 0;
    fprintf(out, "  .text\n");
    for (NodeList *l = prog->stmts; l; l = l->next)             /* changed: single function → loop over functions */
        gen_func(l->node);                                      /* changed */
}
```

## 5.5.6 main.c / Makefile — no changes

## 5.5.7 Build and run

```bash
$ cd steps/ch05
$ make
mkdir -p build
gcc -Wall -g -Isrc -Ibuild -c -o build/ast.o src/ast.c
gcc -Wall -g -Isrc -Ibuild -c -o build/codegen.o src/codegen.c
gcc -Wall -g -Isrc -Ibuild -c -o build/main.o src/main.c
bison -d -o build/parser.tab.c src/parser.y
gcc -Wall -g -Isrc -Ibuild -c -o build/parser.tab.o build/parser.tab.c
flex -o build/lex.yy.c src/lexer.l
gcc -Wall -g -Isrc -Ibuild -Wno-unused-function -c -o build/lex.yy.o build/lex.yy.c
gcc -o tinyc build/ast.o build/codegen.o build/main.o build/parser.tab.o build/lex.yy.o
```

A function with arguments:

```bash
$ cat > test.c <<'EOF'
int add(int a, int b) {
    return a + b;
}
int main() {
    return add(3, 4);
}
EOF
$ ./tinyc test.c > test.s && gcc -o test test.s && ./test; echo $?
7
```

Factorial:

```bash
$ cat > test.c <<'EOF'
int fact(int n) {
    if (n <= 1) return 1;
    return n * fact(n - 1);
}
int main() {
    return fact(5);
}
EOF
$ ./tinyc test.c > test.s && gcc -o test test.s && ./test; echo $?
120
```

Fibonacci:

```bash
$ cat > test.c <<'EOF'
int fib(int n) {
    if (n < 2) return n;
    return fib(n - 1) + fib(n - 2);
}
int main() {
    return fib(10);
}
EOF
$ ./tinyc test.c > test.s && gcc -o test test.s && ./test; echo $?
55
```

Mutual recursion:

```bash
$ cat > test.c <<'EOF'
int is_even(int n) {
    if (n == 0) return 1;
    return is_odd(n - 1);
}
int is_odd(int n) {
    if (n == 0) return 0;
    return is_even(n - 1);
}
int main() {
    return is_even(10);   // 1
}
EOF
$ ./tinyc test.c > test.s && gcc -o test test.s && ./test; echo $?
1
```

At the point where `is_odd` is called, `is_odd` is **not defined yet** (it is defined later). tiny-c does no semantic analysis, so it works without problems even with a forward reference.

## 5.5.8 Generated assembly for a nested call ── the moment padding is inserted

We look at the real generated assembly for the `f(1) + f(2)` we traced in 5.4.5.

```
# compute f(2)
movl $2, %eax            # arg = 2
pushq %rax               # so=1
popq %rdi                # so=0
movl $0, %eax
call f                   # ★ so=0 (16-aligned), no padding needed
pushq %rax               # save the result of f(2), so=1

# now it's f(1)'s turn
subq $8, %rsp            # ★★ padding! so=1 (odd) → make it so=2 to align
movl $1, %eax            # arg = 1
pushq %rax               # so=3
popq %rdi                # so=2
movl $0, %eax
call f                   # ★ so=2 (16-aligned), OK
addq $8, %rsp            # remove the padding, so=1
popq %rcx                # get f(2) back, so=0
addl %ecx, %eax          # eax = f(1) + f(2)
```

At the point of the first `call f` (= `f(2)`), `stack_offset = 0`, which is even → no padding at all.

After that, `pushq %rax` (saving the result of f(2)) makes `stack_offset = 1`.

Before the second `call f` (= `f(1)`), `stack_offset = 1` is detected → padding with `subq $8, %rsp`. After the call, it is removed with `addq $8, %rsp`.

## Next

In Chapter 6 we add **pointers and arrays**. `&x`, `*p`, `a[i]`, string literals, and global variables. Codegen that returns an address (`gen_addr`), the symmetry of `*` and `&`, and address calculation for array access.

---

**Next:** [Chapter 6 — Pointers and Arrays](../ch06/00_overview.md)
