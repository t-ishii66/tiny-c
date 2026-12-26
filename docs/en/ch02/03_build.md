# 2.3 Complete Forms and Build

![](../../images/play-ch02-03-watering.png)

We lay out the whole Chapter 2 source along with its diff from Chapter 1. Then we build, run, and follow the generated assembly.

## 2.3.1 lexer.l — five tokens added

```flex
%{
#include "ast.h"
#include "parser.tab.h"
%}

%option noyywrap

%%
"int"       { return INT; }
"return"    { return RETURN; }
[0-9]+      { yylval.int_val = atoi(yytext); return INT_LIT; }
[a-zA-Z_][a-zA-Z0-9_]*  { yylval.name = strdup(yytext); return IDENT; }
"+"         { return '+'; }
"-"         { return '-'; }
"*"         { return '*'; }
"/"         { return '/'; }
"%"         { return '%'; }
"("         { return '('; }
")"         { return ')'; }
"{"         { return '{'; }
"}"         { return '}'; }
";"         { return ';'; }
[ \t\n]+    { /* skip whitespace */ }
"//".*      { /* skip line comments */ }
.           { fprintf(stderr, "unknown char: %c\n", *yytext); exit(1); }
%%
```

The diff from Chapter 1 is only five lines. The tokens `+ - * / %` are added.

## 2.3.2 parser.y — introducing the expression hierarchy

```yacc
%{
#include <stdio.h>
#include <stdlib.h>
#include "ast.h"

extern int yylex(void);
void yyerror(const char *s) { fprintf(stderr, "parse error: %s\n", s); exit(1); }

Node *program;  /* parser result */
%}

%union {
    int int_val;
    char *name;
    Node *node;
    NodeList *list;
}

%token <int_val> INT_LIT
%token <name> IDENT
%token INT RETURN

%type <node> func_def stmt expr add_expr mul_expr unary primary
%type <list> stmts

%%

program
    : func_def          { program = $1; }
    ;

func_def
    : INT IDENT '(' ')' '{' stmts '}'
                        { $$ = new_func_def($2, new_block($6)); }
    ;

stmts
    : /* empty */       { $$ = NULL; }
    | stmt stmts        { $$ = new_node_list($1, $2); }
    ;

stmt
    : RETURN expr ';'   { $$ = new_return($2); }
    ;

expr
    : add_expr          { $$ = $1; }                            /* changed: Chapter 1 had : INT_LIT */
    ;

add_expr                                                        /* added */
    : mul_expr                  { $$ = $1; }                    /* added */
    | add_expr '+' mul_expr     { $$ = new_binary('+', $1, $3); }/* added */
    | add_expr '-' mul_expr     { $$ = new_binary('-', $1, $3); }/* added */
    ;                                                           /* added */

mul_expr                                                        /* added */
    : unary                     { $$ = $1; }                    /* added */
    | mul_expr '*' unary        { $$ = new_binary('*', $1, $3); }/* added */
    | mul_expr '/' unary        { $$ = new_binary('/', $1, $3); }/* added */
    | mul_expr '%' unary        { $$ = new_binary('%', $1, $3); }/* added */
    ;                                                           /* added */

unary                                                           /* added */
    : primary                   { $$ = $1; }                    /* added */
    | '-' unary                 { $$ = new_unary('-', $2); }    /* added */
    ;                                                           /* added */

primary                                                         /* added */
    : INT_LIT                   { $$ = new_int_lit($1); }       /* added */
    | '(' expr ')'              { $$ = $2; }                    /* added */
    ;                                                           /* added */

%%
```

In Chapter 1 there was only the one line `expr : INT_LIT`. In Chapter 2 we extend it to five layers. We also add `add_expr mul_expr unary primary` to the `%type` declaration.

## 2.3.3 ast.h — two node types added

```c
#ifndef AST_H
#define AST_H

typedef enum {
    NODE_INT_LIT,
    NODE_BINARY,     /* added: lhs op rhs */
    NODE_UNARY,      /* added: op operand */
    NODE_RETURN,
    NODE_FUNC_DEF,
    NODE_BLOCK,
} NodeKind;

typedef struct Node Node;
typedef struct NodeList NodeList;

struct NodeList {
    Node *node;
    NodeList *next;
};

struct Node {
    NodeKind kind;

    int int_val;       /* NODE_INT_LIT */
    char op;           /* NODE_BINARY, NODE_UNARY: added */
    Node *lhs;         /* NODE_BINARY: added */
    Node *rhs;         /* NODE_BINARY: added */
    Node *operand;     /* NODE_UNARY:  added */
    char *name;        /* NODE_FUNC_DEF */
    Node *body;        /* NODE_FUNC_DEF */
    Node *expr;        /* NODE_RETURN */
    NodeList *stmts;   /* NODE_BLOCK */
};

Node *new_int_lit(int val);
Node *new_binary(char op, Node *lhs, Node *rhs);   /* added */
Node *new_unary(char op, Node *operand);           /* added */
Node *new_return(Node *expr);
Node *new_block(NodeList *stmts);
Node *new_func_def(char *name, Node *body);

NodeList *new_node_list(Node *node, NodeList *next);

void print_ast(Node *node, int indent);

#endif
```

Two in `NodeKind`, four fields, two constructor declarations. The `Node` struct is naively "all the fields of every kind lined up", so we just add the new node kinds.

## 2.3.4 ast.c — two constructors + print_ast extended

```c
#include <stdio.h>
#include <stdlib.h>
#include "ast.h"

Node *new_int_lit(int val) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_INT_LIT;
    n->int_val = val;
    return n;
}

Node *new_binary(char op, Node *lhs, Node *rhs) {                /* added */
    Node *n = calloc(1, sizeof(Node));                           /* added */
    n->kind = NODE_BINARY;                                       /* added */
    n->op = op;                                                  /* added */
    n->lhs = lhs;                                                /* added */
    n->rhs = rhs;                                                /* added */
    return n;                                                    /* added */
}                                                                /* added */

Node *new_unary(char op, Node *operand) {                        /* added */
    Node *n = calloc(1, sizeof(Node));                           /* added */
    n->kind = NODE_UNARY;                                        /* added */
    n->op = op;                                                  /* added */
    n->operand = operand;                                        /* added */
    return n;                                                    /* added */
}                                                                /* added */

Node *new_return(Node *expr) { /* same as Chapter 1 */ }
Node *new_block(NodeList *stmts) { /* same as Chapter 1 */ }
Node *new_func_def(char *name, Node *body) { /* same as Chapter 1 */ }
NodeList *new_node_list(Node *node, NodeList *next) { /* same as Chapter 1 */ }

static void indent(int level) {
    for (int i = 0; i < level; i++) printf("  ");
}

void print_ast(Node *node, int level) {
    if (!node) return;
    indent(level);
    switch (node->kind) {
    case NODE_INT_LIT:
        printf("INT_LIT %d\n", node->int_val);
        break;
    case NODE_BINARY:                                            /* added */
        printf("BINARY %c\n", node->op);                         /* added */
        print_ast(node->lhs, level + 1);                         /* added */
        print_ast(node->rhs, level + 1);                         /* added */
        break;                                                   /* added */
    case NODE_UNARY:                                             /* added */
        printf("UNARY %c\n", node->op);                          /* added */
        print_ast(node->operand, level + 1);                     /* added */
        break;                                                   /* added */
    case NODE_RETURN:
        printf("RETURN\n");
        print_ast(node->expr, level + 1);
        break;
    case NODE_FUNC_DEF:
        printf("FUNC_DEF %s\n", node->name);
        print_ast(node->body, level + 1);
        break;
    case NODE_BLOCK:
        printf("BLOCK\n");
        for (NodeList *l = node->stmts; l; l = l->next)
            print_ast(l->node, level + 1);
        break;
    }
}
```

The actual source omits nothing (see `steps/ch02/src/ast.c`). Here, so that the diff is visible, the parts that are the same as Chapter 1 are left out.

## 2.3.5 codegen.c — two cases added to gen_expr

`gen_stmt` and the `codegen` function are the same as in Chapter 1. Only `gen_expr` gets bigger.

```c
#include <stdio.h>
#include <stdlib.h>
#include "ast.h"
#include "codegen.h"

static FILE *out;

static void gen_expr(Node *node) {
    switch (node->kind) {
    case NODE_INT_LIT:
        fprintf(out, "  movl $%d, %%eax\n", node->int_val);
        return;
    case NODE_UNARY:                                                  /* added */
        gen_expr(node->operand);                                      /* added */
        fprintf(out, "  negl %%eax\n");                               /* added */
        return;                                                       /* added */
    case NODE_BINARY:                                                 /* added */
        gen_expr(node->rhs);                                          /* added */
        fprintf(out, "  pushq %%rax\n");                              /* added */
        gen_expr(node->lhs);                                          /* added */
        fprintf(out, "  popq %%rcx\n");                               /* added */
        switch (node->op) {                                           /* added */
        case '+': fprintf(out, "  addl %%ecx, %%eax\n"); return;      /* added */
        case '-': fprintf(out, "  subl %%ecx, %%eax\n"); return;      /* added */
        case '*': fprintf(out, "  imull %%ecx, %%eax\n"); return;     /* added */
        case '/':                                                     /* added */
            fprintf(out, "  cdq\n");                                  /* added */
            fprintf(out, "  idivl %%ecx\n");                          /* added */
            return;                                                   /* added */
        case '%':                                                     /* added */
            fprintf(out, "  cdq\n");                                  /* added */
            fprintf(out, "  idivl %%ecx\n");                          /* added */
            fprintf(out, "  movl %%edx, %%eax\n");                    /* added */
            return;                                                   /* added */
        }
        fprintf(stderr, "unknown binary op: %c\n", node->op);         /* added */
        exit(1);                                                      /* added */
    default:
        fprintf(stderr, "unknown expr\n");
        exit(1);
    }
}

static void gen_stmt(Node *node) { /* same as Chapter 1 */ }
void codegen(Node *prog, FILE *output) { /* same as Chapter 1 */ }
```

## 2.3.6 main.c / Makefile / codegen.h — no change

We use the ones from Chapter 1 as they are.

## 2.3.7 Build and run

```bash
$ cd steps/ch02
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

The build completed without trouble.

```bash
$ cat > test.c <<'EOF'
int main() {
    return 2 + 3 * 4;
}
EOF

$ ./tinyc --dump-ast test.c
FUNC_DEF main
  BLOCK
    RETURN
      BINARY +
        INT_LIT 2
        BINARY *
          INT_LIT 3
          INT_LIT 4

$ ./tinyc test.c > test.s
$ gcc -o test test.s
$ ./test ; echo $?
14
```

It works. `return 2 + 3 * 4;` really does return `14`.

You can try other things too.

```bash
$ echo 'int main() { return (10 - 3) * 2 + 100 / 4 % 7; }' > test.c
$ ./tinyc test.c > test.s && gcc -o test test.s && ./test; echo $?
18
# order of calculation:
#   (10-3)        = 7
#   7 * 2         = 14
#   100 / 4       = 25
#   25 % 7        = 4    (% is left-associative, so (100/4)%7)
#   14 + 4        = 18
```

Check it with `--dump-ast`, and you'll see the `*` chunk sitting on the left of `+` and the `%` chunk on the right, each on its own. The hierarchy of the grammar shows up as is in the shape of the AST.

> **Alice**: 18? That's not what I got in my head...
>
> **Bob**: `100 / 4 % 7` goes from the left. It's `(100 / 4) % 7`, so that part is 4.
>
> **Alice**: I lost to a calculator I built myself...

## 2.3.8 Following the generated assembly

Let's read the generated assembly for `return 2 + 3 * 4;` from the top.

```
  .text
  .globl main
main:
  pushq %rbp           # prologue
  movq %rsp, %rbp
  movl $4, %eax        # ── expression evaluation starts here ──
  pushq %rax           # save 4 on the stack (rhs of BINARY *)
  movl $3, %eax        # eax = 3 (lhs of BINARY *)
  popq %rcx            # ecx = 4 (the saved rhs)
  imull %ecx, %eax     # eax = 3 * 4 = 12   ← result of BINARY *
  pushq %rax           # save 12 on the stack (rhs of BINARY +)
  movl $2, %eax        # eax = 2 (lhs of BINARY +)
  popq %rcx            # ecx = 12 (the saved rhs)
  addl %ecx, %eax      # eax = 2 + 12 = 14  ← result of BINARY +
  leave                # epilogue
  ret                  # the 14 in eax is main's return value
```

The stack changes like this (left is older, right is newer).

![How the stack changes during evaluation](../../images/diagrams/en/fig-2-3.svg)

Each pair balances perfectly. By the time of `leave`, the stack is back to its state right after `pushq %rbp`.

You can also look at the correspondence between the AST and the generated assembly.

![Correspondence between the AST and the generated assembly](../../images/diagrams/en/fig-2-4.svg)

Leaves (`INT_LIT`) become `movl $N, %eax`, and internal nodes (`BINARY`) become their operation instruction. The instructions line up in the tree's **postorder**.

## Next

In Chapter 3, **variables** are added. You'll be able to write code like `int x = 1; int y = 2; return x + y;`. A mechanism comes in that takes places for variables on the stack frame and converts names into addresses.

---

**Next:** [Chapter 3 — Variables](../ch03/00_overview.md)
