#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "ast.h"

/* Type constructors */
Type *type_int(void) {
    Type *t = calloc(1, sizeof(Type));
    t->base_size = 4;
    return t;
}
Type *type_char(void) {
    Type *t = calloc(1, sizeof(Type));
    t->base_size = 1;
    return t;
}
Type *type_ptr(int base_size) {
    Type *t = calloc(1, sizeof(Type));
    t->is_pointer = 1;
    t->base_size = base_size;
    return t;
}
Type *type_array(Type *base, int n) {
    Type *t = calloc(1, sizeof(Type));
    t->is_array = 1;
    t->base_size = base->base_size;
    t->st = base->st;
    t->array_size = n;
    return t;
}
/* A struct type keeps no size of its own (base_size stays 0): the size is
   always read from the struct (st->size), which may be defined later. */
Type *type_struct(Struct *st) {
    Type *t = calloc(1, sizeof(Type));
    t->st = st;
    return t;
}
Type *type_ptr_to(Type *base) {
    Type *t = type_ptr(base->base_size);
    t->st = base->st;
    return t;
}
Type *type_base(Type *t) {
    Type *b = calloc(1, sizeof(Type));
    b->base_size = t->base_size;
    b->st = t->st;
    return b;
}
int type_size(Type *t) {
    if (!t) return 8;
    if (t->is_pointer) return 8;
    if (t->is_array) return elem_size(t) * t->array_size;
    return elem_size(t);
}
/* Size of T in T, T* or T[n]: base_size for char / int, st->size for a struct.
   Used for a[i], p + i, p - q and the size of struct variables. */
int elem_size(Type *t) {
    if (!t) return 4;
    if (t->st) {
        if (!t->st->members) {             /* never defined */
            fprintf(stderr, "struct %s is not defined yet\n", t->st->name);
            exit(1);
        }
        return t->st->size;
    }
    return t->base_size;
}

/* Struct table */
static Struct *structs;

Struct *get_struct(char *name) {
    for (Struct *s = structs; s; s = s->next)
        if (strcmp(s->name, name) == 0) return s;
    Struct *s = calloc(1, sizeof(Struct));   /* not defined yet (size 0) */
    s->name = name;
    s->next = structs;
    structs = s;
    return s;
}

/* Alignment of a member type: pointers 8, structs their own, others their size. */
static int align_of(Type *t) {
    if (t->is_pointer) return 8;
    if (t->st) return t->st->align;
    return t->base_size;
}

static int align_up(int n, int a) { return (n + a - 1) / a * a; }

/* A struct placed by value (a member, a variable, an array element) must be
   defined already: its size is needed right there. A pointer to it is fine
   (its element size is filled in later by elem_size).
   This also rejects "struct P { struct P inner; }": P is not defined yet. */
void require_defined(Type *t) {
    if (t->st && !t->is_pointer && !t->st->members) {
        fprintf(stderr, "struct %s is not defined yet (use a pointer)\n", t->st->name);
        exit(1);
    }
}

/* Lay out the members: place each at the next offset that fits its alignment,
   then round the total size up to the largest alignment. */
void define_struct(char *name, Member *members) {
    Struct *st = get_struct(name);
    if (st->members) { fprintf(stderr, "redefined struct: %s\n", name); exit(1); }
    if (!members) { fprintf(stderr, "struct %s has no members\n", name); exit(1); }
    int offset = 0, align = 1;
    for (Member *m = members; m; m = m->next) {
        require_defined(m->type);
        int a = align_of(m->type);
        offset = align_up(offset, a);
        m->offset = offset;
        offset += type_size(m->type);
        if (a > align) align = a;
    }
    st->members = members;
    st->align = align;
    st->size = align_up(offset, align);
}

Member *find_member(Struct *st, char *name) {
    for (Member *m = st->members; m; m = m->next)
        if (strcmp(m->name, name) == 0) return m;
    fprintf(stderr, "no member %s in struct %s\n", name, st->name);
    exit(1);
}

Member *new_member(char *name, Type *type, Member *next) {
    Member *m = calloc(1, sizeof(Member));
    m->name = name;
    m->type = type;
    m->next = next;
    return m;
}

Node *new_int_lit(int val) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_INT_LIT;
    n->int_val = val;
    return n;
}

Node *new_char_lit(int val) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_CHAR_LIT;
    n->int_val = val;
    return n;
}

Node *new_string_lit(char *str, int len) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_STRING_LIT;
    n->str_val = str;
    n->str_len = len;
    return n;
}

Node *new_binary(int op, Node *lhs, Node *rhs) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_BINARY;
    n->op = op;
    n->lhs = lhs;
    n->rhs = rhs;
    return n;
}

Node *new_unary(int op, Node *operand) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_UNARY;
    n->op = op;
    n->operand = operand;
    return n;
}

Node *new_ident(char *name) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_IDENT;
    n->name = name;
    return n;
}

Node *new_assign(Node *lhs, Node *rhs) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_ASSIGN;
    n->lhs = lhs;
    n->rhs = rhs;
    return n;
}

Node *new_var_decl(char *name, Type *type, Node *init) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_VAR_DECL;
    n->name = name;
    n->type = type;
    n->expr = init;
    return n;
}

Node *new_global_var_decl(char *name, Type *type) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_GLOBAL_VAR_DECL;
    n->name = name;
    n->type = type;
    return n;
}

Node *new_index(Node *base, Node *idx) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_INDEX;
    n->lhs = base;
    n->rhs = idx;
    return n;
}

Node *new_member_ref(Node *lhs, char *name) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_MEMBER;
    n->lhs = lhs;
    n->name = name;
    return n;
}

Node *new_return(Node *expr) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_RETURN;
    n->expr = expr;
    return n;
}

Node *new_expr_stmt(Node *expr) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_EXPR_STMT;
    n->expr = expr;
    return n;
}

Node *new_if(Node *cond, Node *then_body, Node *else_body) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_IF;
    n->cond = cond;
    n->then_body = then_body;
    n->else_body = else_body;
    return n;
}

Node *new_while(Node *cond, Node *body) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_WHILE;
    n->cond = cond;
    n->body = body;
    return n;
}

Node *new_call(char *name, NodeList *args) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_CALL;
    n->name = name;
    n->args = args;
    return n;
}

Node *new_block(NodeList *stmts) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_BLOCK;
    n->stmts = stmts;
    return n;
}

Node *new_func_def(char *name, NodeList *params, Node *body) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_FUNC_DEF;
    n->name = name;
    n->params = params;
    n->body = body;
    return n;
}

Node *new_program(NodeList *funcs) {
    Node *n = calloc(1, sizeof(Node));
    n->kind = NODE_PROGRAM;
    n->stmts = funcs;
    return n;
}

NodeList *new_node_list(Node *node, NodeList *next) {
    NodeList *l = calloc(1, sizeof(NodeList));
    l->node = node;
    l->next = next;
    return l;
}

static void indent(int level) {
    for (int i = 0; i < level; i++) printf("  ");
}

static const char *op_str(int op) {
    static char buf[4];
    switch (op) {
    case OP_LE: return "<=";
    case OP_GE: return ">=";
    case OP_EQ: return "==";
    case OP_NE: return "!=";
    default:
        buf[0] = (char)op;
        buf[1] = '\0';
        return buf;
    }
}

static void print_type(Type *t) {
    if (!t) { printf("?"); return; }
    if (t->st) printf("struct %s", t->st->name);
    else if (t->base_size == 1) printf("char");
    else printf("int");
    if (t->is_pointer) printf("*");
    if (t->is_array) printf("[%d]", t->array_size);
}

void print_ast(Node *node, int level) {
    if (!node) return;
    indent(level);
    switch (node->kind) {
    case NODE_INT_LIT:
        printf("INT_LIT %d\n", node->int_val);
        break;
    case NODE_CHAR_LIT:
        printf("CHAR_LIT %d\n", node->int_val);
        break;
    case NODE_STRING_LIT:
        printf("STRING_LIT \"%s\"\n", node->str_val);
        break;
    case NODE_BINARY:
        printf("BINARY %s\n", op_str(node->op));
        print_ast(node->lhs, level + 1);
        print_ast(node->rhs, level + 1);
        break;
    case NODE_UNARY:
        printf("UNARY %s\n", op_str(node->op));
        print_ast(node->operand, level + 1);
        break;
    case NODE_IDENT:
        printf("IDENT %s\n", node->name);
        break;
    case NODE_ASSIGN:
        printf("ASSIGN\n");
        print_ast(node->lhs, level + 1);
        print_ast(node->rhs, level + 1);
        break;
    case NODE_VAR_DECL:
        printf("VAR_DECL %s : ", node->name);
        print_type(node->type);
        printf("\n");
        if (node->expr) print_ast(node->expr, level + 1);
        break;
    case NODE_GLOBAL_VAR_DECL:
        printf("GLOBAL_VAR_DECL %s : ", node->name);
        print_type(node->type);
        printf("\n");
        break;
    case NODE_INDEX:
        printf("INDEX\n");
        print_ast(node->lhs, level + 1);
        print_ast(node->rhs, level + 1);
        break;
    case NODE_MEMBER:
        printf("MEMBER .%s\n", node->name);
        print_ast(node->lhs, level + 1);
        break;
    case NODE_RETURN:
        printf("RETURN\n");
        print_ast(node->expr, level + 1);
        break;
    case NODE_EXPR_STMT:
        printf("EXPR_STMT\n");
        print_ast(node->expr, level + 1);
        break;
    case NODE_IF:
        printf("IF\n");
        print_ast(node->cond, level + 1);
        print_ast(node->then_body, level + 1);
        if (node->else_body) print_ast(node->else_body, level + 1);
        break;
    case NODE_WHILE:
        printf("WHILE\n");
        print_ast(node->cond, level + 1);
        print_ast(node->body, level + 1);
        break;
    case NODE_CALL:
        printf("CALL %s\n", node->name);
        for (NodeList *l = node->args; l; l = l->next)
            print_ast(l->node, level + 1);
        break;
    case NODE_FUNC_DEF:
        printf("FUNC_DEF %s\n", node->name);
        for (NodeList *l = node->params; l; l = l->next) {
            indent(level + 1);
            printf("PARAM %s : ", l->node->name);
            print_type(l->node->type);
            printf("\n");
        }
        print_ast(node->body, level + 1);
        break;
    case NODE_BLOCK:
        printf("BLOCK\n");
        for (NodeList *l = node->stmts; l; l = l->next)
            print_ast(l->node, level + 1);
        break;
    case NODE_PROGRAM:
        printf("PROGRAM\n");
        for (NodeList *l = node->stmts; l; l = l->next)
            print_ast(l->node, level + 1);
        break;
    }
}
