#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "ast.h"
#include "codegen.h"

static FILE *out;
static int label_count;
static int stack_offset;

/* Symbol tables. LVar is internal to codegen.c — the AST never references it. */
typedef struct LVar LVar;
struct LVar {
    char *name;
    int offset;        /* positive; -offset(%rbp) for locals */
    Type *type;
    int is_global;     /* if 1, name is a global symbol; offset unused */
    LVar *next;
};

static LVar *locals;         /* in-scope locals (head = innermost recent decl) */
static LVar *globals;        /* program-wide globals */
static int frame_size;       /* current allocated frame depth */
static int max_frame_size;   /* peak across all scopes — used for prologue backpatch */

/* Block scope: the locals list itself represents the in-scope set.
   On scope enter, save the locals head and frame_size; on exit, restore
   both — that truncates locals (so block-internal names go out of scope)
   and rewinds frame_size (so sibling blocks reuse stack slots). The
   prologue's `subq $N` is written with max_frame_size (the peak), which
   we update inside add_local. */
#define MAX_SCOPE 64
static LVar *scope_top[MAX_SCOPE];   /* locals head at scope entry */
static int frame_save[MAX_SCOPE];    /* frame_size at scope entry */
static int scope_depth;

static void enter_scope(void) {
    if (scope_depth >= MAX_SCOPE) {
        fprintf(stderr, "scope nesting too deep\n");
        exit(1);
    }
    scope_top[scope_depth] = locals;
    frame_save[scope_depth] = frame_size;
    scope_depth++;
}

static void exit_scope(void) {
    scope_depth--;
    locals = scope_top[scope_depth];
    frame_size = frame_save[scope_depth];
}

/* String literal table — emit them in .rodata */
typedef struct StrLit StrLit;
struct StrLit {
    char *str;
    int len;
    int label;
    StrLit *next;
};
static StrLit *strs;
static int str_count;

static const char *arg_regs64[] = {"%rdi", "%rsi", "%rdx", "%rcx", "%r8",  "%r9"};
static const char *arg_regs32[] = {"%edi", "%esi", "%edx", "%ecx", "%r8d", "%r9d"};

/* Round up size to multiple of 8 (for stack slot allocation). */
static int round_up_8(int n) { return (n + 7) & ~7; }

static int new_label(void) { return label_count++; }

static void emit_push(void) {
    fprintf(out, "  pushq %%rax\n");
    stack_offset++;
}
static void emit_pop(const char *reg) {
    fprintf(out, "  popq %s\n", reg);
    stack_offset--;
}

/* Allocate a slot for a local. Redeclaration check is bounded by the current
   scope (head ↓ to scope_top[depth-1]), so duplicates in different scopes
   are allowed. frame_size grows; sibling scopes reuse slots because
   exit_scope rewinds frame_size. max_frame_size tracks the peak. */
static LVar *add_local(char *name, Type *type) {
    LVar *bound = (scope_depth > 0) ? scope_top[scope_depth - 1] : NULL;
    for (LVar *v = locals; v != bound; v = v->next) {
        if (strcmp(v->name, name) == 0) {
            fprintf(stderr, "redeclared variable: %s\n", name);
            exit(1);
        }
    }
    int sz = round_up_8(type_size(type));
    frame_size += sz;
    if (frame_size > max_frame_size) max_frame_size = frame_size;
    LVar *v = calloc(1, sizeof(LVar));
    v->name = name;
    v->type = type;
    v->offset = frame_size;
    v->next = locals;
    locals = v;
    return v;
}

static void add_global(char *name, Type *type) {
    for (LVar *v = globals; v; v = v->next)
        if (strcmp(v->name, name) == 0) {
            fprintf(stderr, "redeclared global: %s\n", name);
            exit(1);
        }
    LVar *v = calloc(1, sizeof(LVar));
    v->name = name;
    v->type = type;
    v->is_global = 1;
    v->next = globals;
    globals = v;
}

/* Look up variable: locals first (the list contains only currently in-scope
   entries — exit_scope truncates), then globals. Innermost shadowing wins
   because the most recent decl is at the head. */
static LVar *find_var(char *name) {
    for (LVar *v = locals; v; v = v->next)
        if (strcmp(v->name, name) == 0) return v;
    for (LVar *v = globals; v; v = v->next)
        if (strcmp(v->name, name) == 0) return v;
    return NULL;
}

/* Add a string literal to the table, return its label number. */
static int add_string(char *str, int len) {
    StrLit *s = calloc(1, sizeof(StrLit));
    s->str = str;
    s->len = len;
    s->label = str_count++;
    s->next = strs;
    strs = s;
    return s->label;
}

/* Forward */
static void gen_expr(Node *node);
static void gen_addr(Node *node);
static void gen_stmt(Node *node);

/* Pointers and arrays both act as an address. */
static int is_addr_type(Type *t) {
    return t && (t->is_pointer || t->is_array);
}

static Type *expr_type(Node *node);

/* The member named by s.x; the left side must be a struct (not a pointer). */
static Member *member_of(Node *node) {
    Type *t = expr_type(node->lhs);
    if (!t->st || t->is_pointer || t->is_array) {
        fprintf(stderr, "left of .%s is not a struct\n", node->name);
        exit(1);
    }
    return find_member(t->st, node->name);
}

/* Type of an expression — needed for choosing load size and array decay.
   We track variable types in symbol tables; for derived expressions we
   infer from operator structure. */
static Type *expr_type(Node *node) {
    switch (node->kind) {
    case NODE_INT_LIT:
    case NODE_CHAR_LIT:
        return type_int();
    case NODE_STRING_LIT:
        return type_ptr(1);
    case NODE_IDENT: {
        LVar *v = find_var(node->name);
        if (!v) { fprintf(stderr, "undeclared: %s\n", node->name); exit(1); }
        return v->type;
    }
    case NODE_UNARY:
        if (node->op == '&')
            return type_ptr_to(expr_type(node->operand));
        if (node->op == '*')
            return type_base(expr_type(node->operand));   /* the pointee */
        return type_int();
    case NODE_INDEX:
        return type_base(expr_type(node->lhs));           /* the element */
    case NODE_MEMBER:
        return member_of(node)->type;
    case NODE_ASSIGN:
        return expr_type(node->lhs);
    case NODE_BINARY:
        /* p + i, i + p, p - i keep the pointer's type */
        if (node->op == '+' || node->op == '-') {
            Type *l = expr_type(node->lhs), *r = expr_type(node->rhs);
            if (node->op == '-' && is_addr_type(l) && is_addr_type(r))
                return type_int();               /* p - q is a count */
            if (is_addr_type(l)) return type_ptr_to(l);
            if (node->op == '+' && is_addr_type(r)) return type_ptr_to(r);
        }
        return type_int();
    case NODE_CALL:
    default:
        return type_int();
    }
}

/* Load the value at the address currently in %rax, using size `sz`.
   Result placed in %eax (4-byte) or %rax (8-byte). */
static void emit_load(int sz) {
    if (sz == 1)      fprintf(out, "  movsbl (%%rax), %%eax\n");
    else if (sz == 4) fprintf(out, "  movl (%%rax), %%eax\n");
    else              fprintf(out, "  movq (%%rax), %%rax\n");
}

/* Store the value in %eax/%rax to the address in %rcx, using size `sz`. */
static void emit_store(int sz) {
    if (sz == 1)      fprintf(out, "  movb %%al, (%%rcx)\n");
    else if (sz == 4) fprintf(out, "  movl %%eax, (%%rcx)\n");
    else              fprintf(out, "  movq %%rax, (%%rcx)\n");
}

/* Bytes to load or store for a value of type t. A whole struct is not a
   value in tiny-c: read and write its members (s.x), or take its address (&s).
   An array is not one either: it is read as its address (decay), never stored. */
static int value_size(Type *t) {
    if (t->is_array) {
        fprintf(stderr, "array cannot be assigned (assign to its elements)\n");
        exit(1);
    }
    if (t->st && !t->is_pointer) {
        fprintf(stderr, "struct value is not supported (use s.x or &s)\n");
        exit(1);
    }
    return t->is_pointer ? 8 : t->base_size;
}

/* Generate the ADDRESS of an lvalue. Result in %rax. */
static void gen_addr(Node *node) {
    switch (node->kind) {
    case NODE_IDENT: {
        LVar *v = find_var(node->name);
        if (!v) { fprintf(stderr, "undeclared: %s\n", node->name); exit(1); }
        if (v->is_global)
            fprintf(out, "  leaq %s(%%rip), %%rax\n", v->name);
        else
            fprintf(out, "  leaq -%d(%%rbp), %%rax\n", v->offset);
        return;
    }
    case NODE_UNARY:
        if (node->op == '*') {
            /* &(*p) == p */
            gen_expr(node->operand);
            return;
        }
        break;
    case NODE_INDEX: {
        /* &a[i] = (base address of a) + i * elem_size */
        Type *t = expr_type(node->lhs);
        int es = elem_size(t);
        /* Get base address: for arrays, gen_addr of IDENT (the array storage);
           for pointers, gen_expr of IDENT (the address it holds). */
        Node *base = node->lhs;
        if (base->kind == NODE_IDENT) {
            LVar *v = find_var(base->name);
            if (v && v->type && v->type->is_array)
                gen_addr(base);          /* array decays to its address */
            else
                gen_expr(base);          /* pointer: load its value (address) */
        } else {
            gen_expr(base);
        }
        emit_push();                     /* save base */
        gen_expr(node->rhs);             /* %eax = i */
        fprintf(out, "  movslq %%eax, %%rax\n");          /* sign-extend to 64-bit */
        if (es != 1)
            fprintf(out, "  imulq $%d, %%rax\n", es);     /* %rax = i * elem_size */
        emit_pop("%rcx");                /* %rcx = base */
        fprintf(out, "  addq %%rcx, %%rax\n");            /* %rax = base + i*elem */
        return;
    }
    case NODE_MEMBER: {
        /* &s.x = &s + offset of x (p->x arrives here as (*p).x) */
        Member *m = member_of(node);
        gen_addr(node->lhs);
        if (m->offset != 0)
            fprintf(out, "  addq $%d, %%rax\n", m->offset);
        return;
    }
    default: break;
    }
    fprintf(stderr, "not an lvalue\n");
    exit(1);
}

/* Emit cmp + setcc + movzbl for comparison ops.
   Pointers are compared in 64 bits (cmpq), ints in 32 bits (cmpl). */
static void emit_compare(Node *node, const char *setcc) {
    if (is_addr_type(expr_type(node->lhs)) || is_addr_type(expr_type(node->rhs)))
        fprintf(out, "  cmpq %%rcx, %%rax\n");
    else
        fprintf(out, "  cmpl %%ecx, %%eax\n");
    fprintf(out, "  %s %%al\n", setcc);
    fprintf(out, "  movzbl %%al, %%eax\n");
}

/* Compare the value of `node` (already in %eax/%rax) with 0.
   Used by if / while / !, so that `if (p)` looks at all 64 bits of p. */
static void emit_cmp_zero(Node *node) {
    if (is_addr_type(expr_type(node)))
        fprintf(out, "  cmpq $0, %%rax\n");
    else
        fprintf(out, "  cmpl $0, %%eax\n");
}

/* Recursively push args (last to first), so first arg ends up on top. */
static int push_args(NodeList *l) {
    if (!l) return 0;
    int n = push_args(l->next);
    gen_expr(l->node);
    emit_push();
    return n + 1;
}

/* Pointer difference p - q: the byte distance divided by the element size. */
static void gen_ptr_diff(Node *node) {
    int es = elem_size(expr_type(node->lhs));
    if (elem_size(expr_type(node->rhs)) != es) {
        fprintf(stderr, "pointer types differ in p - q\n");
        exit(1);
    }
    gen_expr(node->rhs);
    emit_push();
    gen_expr(node->lhs);                 /* %rax = p */
    emit_pop("%rcx");                    /* %rcx = q */
    fprintf(out, "  subq %%rcx, %%rax\n");            /* %rax = bytes between */
    if (es != 1) {
        fprintf(out, "  cqto\n");                     /* sign-extend into %rdx:%rax */
        fprintf(out, "  movq $%d, %%rcx\n", es);
        fprintf(out, "  idivq %%rcx\n");              /* %rax = bytes / elem_size */
    }
}

/* Pointer arithmetic: p + i, i + p, p - i (and p - q, handed to gen_ptr_diff).
   Same steps as a[i] in gen_addr: scale i by the element size,
   then add in 64 bits so the upper half of the address survives. */
static void gen_ptr_arith(Node *node) {
    Node *ptr = node->lhs, *idx = node->rhs;
    if (node->op == '-' && is_addr_type(expr_type(ptr)) && is_addr_type(expr_type(idx))) {
        gen_ptr_diff(node);
        return;
    }
    if (!is_addr_type(expr_type(ptr))) {    /* i + p */
        ptr = node->rhs;
        idx = node->lhs;
    }
    if (is_addr_type(expr_type(idx)) || (node->op == '-' && ptr == node->rhs)) {
        fprintf(stderr, "unsupported pointer arithmetic\n");
        exit(1);
    }
    int es = elem_size(expr_type(ptr));
    gen_expr(ptr);                       /* %rax = address */
    emit_push();
    gen_expr(idx);                       /* %eax = i */
    fprintf(out, "  movslq %%eax, %%rax\n");          /* sign-extend to 64-bit */
    if (es != 1)
        fprintf(out, "  imulq $%d, %%rax\n", es);     /* %rax = i * elem_size */
    emit_pop("%rcx");                    /* %rcx = address */
    if (node->op == '+') {
        fprintf(out, "  addq %%rcx, %%rax\n");        /* %rax = p + i*elem */
    } else {
        fprintf(out, "  subq %%rax, %%rcx\n");        /* %rcx = p - i*elem */
        fprintf(out, "  movq %%rcx, %%rax\n");
    }
}

static void gen_expr(Node *node) {
    switch (node->kind) {
    case NODE_INT_LIT:
        fprintf(out, "  movl $%d, %%eax\n", node->int_val);
        return;
    case NODE_CHAR_LIT:
        fprintf(out, "  movl $%d, %%eax\n", node->int_val);
        return;
    case NODE_STRING_LIT: {
        int n = add_string(node->str_val, node->str_len);
        fprintf(out, "  leaq .LS%d(%%rip), %%rax\n", n);
        return;
    }
    case NODE_IDENT: {
        LVar *v = find_var(node->name);
        if (!v) { fprintf(stderr, "undeclared: %s\n", node->name); exit(1); }
        if (v->type && v->type->is_array) {
            /* Array name decays to its address */
            gen_addr(node);
            return;
        }
        gen_addr(node);
        emit_load(value_size(v->type));
        return;
    }
    case NODE_ASSIGN: {
        int sz = value_size(expr_type(node->lhs));
        gen_addr(node->lhs);
        emit_push();
        gen_expr(node->rhs);
        emit_pop("%rcx");
        emit_store(sz);
        return;
    }
    case NODE_UNARY:
        if (node->op == '&') {
            gen_addr(node->operand);
            return;
        }
        if (node->op == '*') {
            gen_expr(node->operand);
            emit_load(value_size(expr_type(node)));
            return;
        }
        gen_expr(node->operand);
        switch (node->op) {
        case '-':
            fprintf(out, "  negl %%eax\n");
            return;
        case '!':
            emit_cmp_zero(node->operand);
            fprintf(out, "  sete %%al\n");
            fprintf(out, "  movzbl %%al, %%eax\n");
            return;
        }
        fprintf(stderr, "unknown unary op\n");
        exit(1);
    case NODE_INDEX: {
        /* a[i] is *(&a[i]) */
        gen_addr(node);
        emit_load(value_size(expr_type(node)));
        return;
    }
    case NODE_MEMBER:
        /* s.x is *(&s.x) */
        gen_addr(node);
        if (expr_type(node)->is_array)
            return;                      /* array member decays to its address */
        emit_load(value_size(expr_type(node)));
        return;
    case NODE_BINARY:
        if ((node->op == '+' || node->op == '-') &&
            (is_addr_type(expr_type(node->lhs)) || is_addr_type(expr_type(node->rhs)))) {
            gen_ptr_arith(node);
            return;
        }
        gen_expr(node->rhs);
        emit_push();
        gen_expr(node->lhs);
        emit_pop("%rcx");
        switch (node->op) {
        case '+': fprintf(out, "  addl %%ecx, %%eax\n"); return;
        case '-': fprintf(out, "  subl %%ecx, %%eax\n"); return;
        case '*': fprintf(out, "  imull %%ecx, %%eax\n"); return;
        case '/':
            fprintf(out, "  cdq\n");
            fprintf(out, "  idivl %%ecx\n");
            return;
        case '%':
            fprintf(out, "  cdq\n");
            fprintf(out, "  idivl %%ecx\n");
            fprintf(out, "  movl %%edx, %%eax\n");
            return;
        case '<':   emit_compare(node, "setl");  return;
        case OP_LE: emit_compare(node, "setle"); return;
        case '>':   emit_compare(node, "setg");  return;
        case OP_GE: emit_compare(node, "setge"); return;
        case OP_EQ: emit_compare(node, "sete");  return;
        case OP_NE: emit_compare(node, "setne"); return;
        }
        fprintf(stderr, "unknown binary op\n");
        exit(1);
    case NODE_CALL: {
        int pad = (stack_offset % 2) != 0;
        if (pad) {
            fprintf(out, "  subq $8, %%rsp\n");
            stack_offset++;
        }
        int n_args = push_args(node->args);
        if (n_args > 6) {
            fprintf(stderr, "too many arguments (max 6): %s\n", node->name);
            exit(1);
        }
        for (int i = 0; i < n_args; i++)
            emit_pop(arg_regs64[i]);
        fprintf(out, "  movl $0, %%eax\n");
        fprintf(out, "  call %s\n", node->name);
        if (pad) {
            fprintf(out, "  addq $8, %%rsp\n");
            stack_offset--;
        }
        return;
    }
    default:
        fprintf(stderr, "unknown expr\n");
        exit(1);
    }
}

static void gen_stmt(Node *node) {
    switch (node->kind) {
    case NODE_RETURN:
        if (node->expr) gen_expr(node->expr);
        else fprintf(out, "  movl $0, %%eax\n");
        fprintf(out, "  leave\n");
        fprintf(out, "  ret\n");
        return;
    case NODE_VAR_DECL: {
        /* Single pass: allocate the LVar here (with redeclared check + frame
           growth), making the name visible immediately. */
        LVar *v = add_local(node->name, node->type);
        if (!node->expr) return;  /* array or struct decl, no init */
        int sz = value_size(v->type);    /* a struct cannot be initialized */
        fprintf(out, "  leaq -%d(%%rbp), %%rax\n", v->offset);
        emit_push();
        gen_expr(node->expr);
        emit_pop("%rcx");
        emit_store(sz);
        return;
    }
    case NODE_EXPR_STMT:
        gen_expr(node->expr);
        return;
    case NODE_BLOCK:
        enter_scope();
        for (NodeList *l = node->stmts; l; l = l->next)
            gen_stmt(l->node);
        exit_scope();
        return;
    case NODE_IF: {
        int n = new_label();
        gen_expr(node->cond);
        emit_cmp_zero(node->cond);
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
    case NODE_WHILE: {
        int n = new_label();
        fprintf(out, ".Lbegin_%d:\n", n);
        gen_expr(node->cond);
        emit_cmp_zero(node->cond);
        fprintf(out, "  je .Lendwhile_%d\n", n);
        gen_stmt(node->body);
        fprintf(out, "  jmp .Lbegin_%d\n", n);
        fprintf(out, ".Lendwhile_%d:\n", n);
        return;
    }
    default:
        fprintf(stderr, "unknown stmt\n");
        exit(1);
    }
}

/* Width of the placeholder integer in `subq $N    , %rsp` — fixed so that the
   backpatched value has the same byte length as the placeholder. 10 digits
   covers any reasonable frame size (up to ~10 GB). */
#define SUBQ_FRAME_WIDTH 10

static void gen_func(Node *fn) {
    locals = NULL;
    frame_size = 0;
    max_frame_size = 0;
    stack_offset = 0;
    scope_depth = 0;

    fprintf(out, "  .globl %s\n", fn->name);
    fprintf(out, "%s:\n", fn->name);
    fprintf(out, "  pushq %%rbp\n");
    fprintf(out, "  movq %%rsp, %%rbp\n");

    /* Backpatch slot for the prologue's `subq $N, %rsp`. We don't know N yet
       (depends on max_frame_size which grows during the body), so write a
       fixed-width placeholder, remember its byte position, and overwrite the
       digits at the end of this function. */
    long subq_pos = ftell(out);
    fprintf(out, "  subq $%-*d, %%rsp\n", SUBQ_FRAME_WIDTH, 0);

    enter_scope();   /* function scope: parameters live here */

    /* Single-pass: parameters are added to locals and spilled in one loop. */
    int n_params = 0;
    int i = 0;
    for (NodeList *l = fn->params; l; l = l->next) {
        Type *pt = l->node->type;
        if (pt->st && !pt->is_pointer) {
            fprintf(stderr, "struct parameter is not supported (pass a pointer): %s\n", l->node->name);
            exit(1);
        }
        LVar *v = add_local(l->node->name, pt);
        Type *t = v->type;
        int sz = t->is_pointer ? 8 : 4;  /* int/char param spill as int (4 bytes) */
        if (sz == 8)
            fprintf(out, "  movq %s, -%d(%%rbp)\n", arg_regs64[i], v->offset);
        else
            fprintf(out, "  movl %s, -%d(%%rbp)\n", arg_regs32[i], v->offset);
        i++;
        n_params++;
    }
    if (n_params > 6) {
        fprintf(stderr, "too many parameters (max 6): %s\n", fn->name);
        exit(1);
    }

    /* Body: gen_stmt emits asm, grows frame_size in NODE_VAR_DECL, and
       enters/exits scopes in NODE_BLOCK so sibling scopes reuse slots. */
    gen_stmt(fn->body);

    exit_scope();

    /* Implicit return 0 */
    fprintf(out, "  movl $0, %%eax\n");
    fprintf(out, "  leave\n");
    fprintf(out, "  ret\n");

    /* Backpatch the prologue's subq with the now-known frame size peak. */
    int aligned_frame = (max_frame_size + 15) & ~15;
    long here = ftell(out);
    if (fseek(out, subq_pos, SEEK_SET) != 0) {
        fprintf(stderr, "backpatch: output stream is not seekable\n");
        exit(1);
    }
    fprintf(out, "  subq $%-*d, %%rsp\n", SUBQ_FRAME_WIDTH, aligned_frame);
    fseek(out, here, SEEK_SET);
}

/* Output a string literal as .LSn: with byte data. */
static void emit_string_literal(StrLit *s) {
    fprintf(out, ".LS%d:\n", s->label);
    fprintf(out, "  .byte ");
    for (int i = 0; i < s->len; i++) {
        if (i > 0) fprintf(out, ", ");
        fprintf(out, "%d", (unsigned char)s->str[i]);
    }
    fprintf(out, "\n");
}

void codegen(Node *prog, FILE *output) {
    out = output;
    label_count = 0;
    globals = NULL;
    strs = NULL;
    str_count = 0;

    /* First pass: register all globals (so functions can reference them). */
    for (NodeList *l = prog->stmts; l; l = l->next) {
        Node *n = l->node;
        if (n->kind == NODE_GLOBAL_VAR_DECL)
            add_global(n->name, n->type);
    }

    /* .text — functions */
    fprintf(out, "  .text\n");
    for (NodeList *l = prog->stmts; l; l = l->next) {
        Node *n = l->node;
        if (n->kind == NODE_FUNC_DEF)
            gen_func(n);
    }

    /* .bss — globals, zero-initialized */
    int has_globals = 0;
    for (NodeList *l = prog->stmts; l; l = l->next) {
        Node *n = l->node;
        if (n->kind != NODE_GLOBAL_VAR_DECL) continue;
        if (!has_globals) { fprintf(out, "  .bss\n"); has_globals = 1; }
        int sz = type_size(n->type);
        fprintf(out, "  .globl %s\n", n->name);
        fprintf(out, "%s:\n", n->name);
        fprintf(out, "  .zero %d\n", sz);
    }

    /* .rodata — string literals */
    if (strs) {
        fprintf(out, "  .section .rodata\n");
        for (StrLit *s = strs; s; s = s->next)
            emit_string_literal(s);
    }
}
