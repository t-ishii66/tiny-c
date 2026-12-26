# 6.4 Complete form and build

![](../../images/play-ch06-04-rainbow.png)

We line up the main differences of Chapter 6, contrasted with Chapter 5. At the end, we run Hello, world and strlen.

## 6.4.1 lexer.l — new keywords, new tokens

Add the following to the Chapter 5 version:

```flex
"char"      { return CHAR; }                                  /* added */
"void"      { return VOID; }                                  /* added */
"&"         { return '&'; }                                   /* added */
"["         { return '['; }                                   /* added */
"]"         { return ']'; }                                   /* added */

'(\\.|[^\\'])'      { /* added: char literal */ ... return CHAR_LIT; }
\"([^"\\]|\\.)*\"   { /* added: string literal */ ... return STRING_LIT; }
```

The `unescape` helper handles `\n`, `\t`, `\\`, `\'`, `\"`, `\0`. The complete version is `steps/ch06/src/lexer.l`.

## 6.4.2 parser.y — types, pointers, arrays, globals

The main additions and changes:

```yacc
%token <int_val> INT_LIT CHAR_LIT
%token <name> IDENT
%token <str> STRING_LIT                                     /* added */
%token INT CHAR VOID RETURN IF ELSE WHILE                   /* CHAR VOID added */
%token EQ_OP NE_OP LE_OP GE_OP

%type <type> type                                           /* added */

program
    : top_levels                                            { program = new_program($1); }
    ;

top_levels                                                  /* added (func_defs renamed and extended) */
    : /* empty */
    | top_level top_levels                                  { $$ = new_node_list($1, $2); }
    ;

top_level                                                   /* added */
    : func_def
    | type IDENT ';'                                        { $$ = new_global_var_decl($2, $1); }
    | type IDENT '[' INT_LIT ']' ';'                        { $$ = new_global_var_decl($2, type_array($1->base_size, $4)); }
    ;

type                                                        /* added */
    : INT                                                   { $$ = type_int(); }
    | CHAR                                                  { $$ = type_char(); }
    | VOID                                                  { ... }
    | INT '*'                                               { $$ = type_ptr(4); }
    | CHAR '*'                                              { $$ = type_ptr(1); }
    ;

func_def
    : type IDENT '(' params ')' '{' stmts '}'               /* changed: INT → type */
                                                            { $$ = new_func_def($2, $4, new_block($7)); }
    ;

param
    : type IDENT                                            /* changed: INT → type */
    ;

stmt
    : ...
    | type IDENT '=' expr ';'                               /* changed: INT → type */
    | type IDENT '[' INT_LIT ']' ';'                        /* added */
    | ...
    ;

unary
    : ...
    | '&' unary                                             /* added */
    | '*' unary                                             /* added */
    ;

primary
    : INT_LIT                                               { ... }
    | CHAR_LIT                                              { ... }                  /* added */
    | STRING_LIT                                            { ... }                  /* added */
    | IDENT
    | IDENT '(' args ')'
    | IDENT '[' expr ']'                                    { ... }                  /* added */
    | '(' expr ')'
    ;
```

## 6.4.3 ast.h — the Type struct and new nodes

```c
typedef enum {
    /* same as Chapter 5 + */
    NODE_CHAR_LIT,        /* added */
    NODE_STRING_LIT,      /* added */
    NODE_GLOBAL_VAR_DECL, /* added */
    NODE_INDEX,           /* added */
    /* ... */
} NodeKind;

typedef struct Type Type;          /* added */
struct Type {                      /* added */
    int is_pointer;                /* added */
    int is_array;                  /* added */
    int base_size;                 /* added */
    int array_size;                /* added */
};                                 /* added */

struct Node {
    /* ... existing ... */
    Type *type;                    /* added: VAR_DECL, GLOBAL_VAR_DECL, IDENT(param) */
    char *str_val;                 /* added: NODE_STRING_LIT */
    int str_len;                   /* added */
};

/* Type constructors added */
Type *type_int(void);
Type *type_char(void);
Type *type_ptr(int base_size);
Type *type_array(int base_size, int n);
int type_size(Type *t);

/* Node constructors added */
Node *new_char_lit(int val);
Node *new_string_lit(char *str, int len);
Node *new_global_var_decl(char *name, Type *type);
Node *new_index(Node *base, Node *idx);
/* new_var_decl signature changed: type argument added */
Node *new_var_decl(char *name, Type *type, Node *init);
```

## 6.4.4 codegen.c — a major overhaul

New:

- **`gen_addr`**: puts the address of an lvalue (IDENT, `*p`, `a[i]`) in `%rax`.
- **`expr_type`**: infers the type of an expression (variable → symbol table, `&` → pointer promotion, `*` → pointer demotion).
- **`emit_load(sz)` / `emit_store(sz)`**: 1/4/8-byte reads and writes, by size.
- **The `globals` table**: the symbol table for global variables.
- **The `strs` table**: string literals. Placed in `.rodata` with `.LSn:` labels.
- **The pointer arithmetic error**: if either side of `+` / `-` is a pointer or an array, it prints `pointer arithmetic is not supported (use a[i])` and stops (6.2.4.3). Whether something is a pointer or an array is decided by `is_addr_type`.

The main cases of `gen_expr`:

```c
case NODE_IDENT: {
    LVar *v = find_var(node->name);
    if (v->type->is_array) {
        gen_addr(node);              /* arrays decay */
        return;
    }
    gen_addr(node);
    emit_load(type_size(v->type));   /* scalar/pointer load */
    return;
}
case NODE_UNARY:
    if (node->op == '&') { gen_addr(node->operand); return; }
    if (node->op == '*') {
        gen_expr(node->operand);
        emit_load(expr_type(node->operand)->base_size);
        return;
    }
    /* - and ! are the same as Chapter 4 */
case NODE_INDEX:
    gen_addr(node);
    emit_load(expr_type(node->lhs)->base_size);
    return;
case NODE_ASSIGN:
    gen_addr(node->lhs);
    emit_push();
    gen_expr(node->rhs);
    emit_pop("%rcx");
    emit_store(...);
    return;
case NODE_STRING_LIT:
    int n = add_string(node->str_val, node->str_len);
    fprintf(out, "  leaq .LS%d(%%rip), %%rax\n", n);
    return;
```

The `codegen()` body:

```c
void codegen(Node *prog, FILE *output) {
    /* Phase 1: register globals first */
    for (NodeList *l = prog->stmts; l; l = l->next)
        if (l->node->kind == NODE_GLOBAL_VAR_DECL)
            add_global(l->node->name, l->node->type);

    /* .text — functions */
    fprintf(out, "  .text\n");
    for (NodeList *l = prog->stmts; l; l = l->next)
        if (l->node->kind == NODE_FUNC_DEF)
            gen_func(l->node);

    /* .bss — global variables */
    int has_globals = 0;
    for (NodeList *l = prog->stmts; l; l = l->next) {
        Node *n = l->node;
        if (n->kind != NODE_GLOBAL_VAR_DECL) continue;
        if (!has_globals) { fprintf(out, "  .bss\n"); has_globals = 1; }
        fprintf(out, "  .globl %s\n", n->name);
        fprintf(out, "%s:\n", n->name);
        fprintf(out, "  .zero %d\n", type_size(n->type));
    }

    /* .rodata — string literals */
    if (strs) {
        fprintf(out, "  .section .rodata\n");
        for (StrLit *s = strs; s; s = s->next)
            emit_string_literal(s);
    }
}
```

The complete version is `steps/ch06/src/codegen.c`.

## 6.4.5 main.c / Makefile — no change

## 6.4.6 Build and run

```bash
$ cd steps/ch06
$ make
$ cat hello.c
int main() {
    char *s = "hello";
    printf("%s\n", s);
    return 0;
}

$ ./tinyc hello.c > hello.s
$ gcc -o hello hello.s
$ ./hello
hello
```

The compiler that in Chapter 1 could only do `return 42;` has, after 6 chapters, come as far as printing a string with `printf`.

### Pointer operations

```bash
$ cat ptr.c
int main() {
    int x = 5;
    int *p = &x;
    *p = 10;
    return x;
}
$ ./tinyc ptr.c > ptr.s && gcc -o ptr ptr.s && ./ptr; echo $?
10
```

### Arrays

```bash
$ cat arr.c
int main() {
    int a[5];
    a[0] = 10;
    a[1] = 20;
    a[2] = 30;
    return a[0] + a[1] + a[2];
}
$ ./tinyc arr.c > arr.s && gcc -o arr arr.s && ./arr; echo $?
60
```

### Global variables

```bash
$ cat g.c
int g;
int set(int v) { g = v; return 0; }
int main() {
    set(42);
    return g;
}
$ ./tinyc g.c > g.s && gcc -o g g.s && ./g; echo $?
42
```

### String processing (strlen)

```bash
$ cat strlen.c
int strlen(char *s) {
    int n = 0;
    while (s[n] != 0) n = n + 1;
    return n;
}

int main() {
    char *s = "hello";
    int len = strlen(s);
    printf("len=%d\n", len);
    return len;
}
$ ./tinyc strlen.c > strlen.s && gcc -o strlen strlen.s && ./strlen
len=5
$ echo $?
5
```

It reads one byte at a time with `s[n]` and counts up to the null terminator.

## 6.4.7 Reading the generated assembly for Hello, world

Converting `int main() { char *s = "hello"; printf("%s\n", s); return 0; }`:

```
  .text
  .globl main
main:
  pushq %rbp
  movq %rsp, %rbp
  subq $16, %rsp                # area for the local s (8 bytes + alignment)

  # char *s = "hello";
  leaq -8(%rbp), %rax           # &s
  pushq %rax
  leaq .LS0(%rip), %rax         # address of "hello"
  popq %rcx
  movq %rax, (%rcx)             # *(&s) = address of "hello" → assign to s

  # printf("%s\n", s);
  leaq -8(%rbp), %rax           # &s
  movq (%rax), %rax             # value of s = address of "hello"
  pushq %rax                    # push argument 2
  leaq .LS1(%rip), %rax         # address of "%s\n"
  pushq %rax                    # push argument 1
  popq %rdi                     # %rdi = "%s\n"
  popq %rsi                     # %rsi = s
  movl $0, %eax                 # variadic ABI
  call printf

  # return 0;
  movl $0, %eax
  leave
  ret
  movl $0, %eax                 # implicit return 0 at the end of the function (never reached)
  leave
  ret

  .section .rodata
.LS1:
  .byte 37, 115, 10, 0          # "%s\n\0"
.LS0:
  .byte 104, 101, 108, 108, 111, 0  # "hello\0"
```

`.LS0` and `.LS1` are placed in `.rodata`, their addresses are taken with `leaq ...(%rip), %rax`, lined up in `%rdi`/`%rsi`, and `printf` is called. Following the System V ABI, the stack is kept 16-aligned (thanks to allocating 16 bytes for the local `s`, it is 16-aligned right before `call printf`).

## 6.4.8 The tiny-c journey: what we have built so far

With Chapter 6, tiny-c covers almost all of the language spec we set at the start:

- Integer types (`int`, `char`), pointers, one-dimensional arrays, `void` return values
- Arithmetic, comparison, logical negation, assignment, and expressing precedence in the grammar
- Local variables (initializer required), global variables (zero-initialized)
- Control structures (`if`/`else`, `while`)
- Function definitions, up to 6 arguments, recursion, mutual recursion, calls to external functions such as `printf`
- Character literals, string literals
- Pointer operations (`&` `*` `[]`. Pointer arithmetic with `+` / `-` is made an error)

Over 6 chapters, we have built **the main mechanisms of a compiler** — lexer / parser / AST / codegen / lvalue-rvalue.

## Summary

- Pointers, arrays, global variables, string literals — we can now handle data outside the stack too.
- With the introduction of the `gen_addr` function, the symmetry of lvalue / rvalue is reflected explicitly in codegen.
- `&` removes a load, and `*` adds a load. Array names decay.
- Globals in `.bss`, string literals in `.rodata`, accessed `%rip`-relative.
- Size-specific load/store for char/int/pointer: `movsbl`/`movl`/`movq`, `movb`/`movl`/`movq`.
- Now that `printf` can be called, tiny-c has reached a practical subset of C.

---

**Next:** [Chapter 7 — Optimization, backpatching, scope](../ch07/00_overview.md)
