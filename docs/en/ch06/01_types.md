# 6.1 Adding types and grammar

![](../../images/play-ch06-01-acorns.png)

Up to Chapter 5, tiny-c was **implicitly all int**. Chapter 6 is where we distinguish types for the first time: `int`, `char`, `int *`, `char *`, plus the arrays `int[N]` `char[N]`, and `void`, which is only for function return values.

## 6.1.1 The Type struct

We introduce a small struct that represents the type of each variable and parameter. tiny-c's types are quite limited (only one level of pointer, only one-dimensional arrays), so a flat structure is enough:

```c
typedef struct {
    int is_pointer;   /* 1 if T*  */
    int is_array;     /* 1 if T[N] */
    int base_size;    /* 1 (char) or 4 (int) */
    int array_size;   /* the N in T[N] */
} Type;
```

The list of combinations:

| C type | is_pointer | is_array | base_size | array_size |
|--------|-----------|----------|-----------|-----------|
| `int`     | 0 | 0 | 4 | 0 |
| `char`    | 0 | 0 | 1 | 0 |
| `int *`   | 1 | 0 | 4 | 0 |
| `char *`  | 1 | 0 | 1 | 0 |
| `int[10]` | 0 | 1 | 4 | 10 |
| `char[10]`| 0 | 1 | 1 | 10 |
| `void`    | 0 | 0 | 0 | 0 |

Helper function:

- `type_size(t)`: the number of bytes the variable occupies (ptr=8, array=base_size×array_size, scalar=base_size)

The element size of an array or pointer is just `base_size`, so we read `t->base_size` directly instead of going through a function.

The **value itself** of `int *p` is 8 bytes (an address), but what `*p` reads is 4 bytes (an int). We need to distinguish `base_size` from "the size of the value itself".

A figure of `Type`, and of the `LVar` that points to it, is in [Appendix B](../appendix/b_symtab.md).

## 6.1.2 New tokens

```flex
"char"      { return CHAR; }
"void"      { return VOID; }
"&"         { return '&'; }
"["         { return '['; }
"]"         { return ']'; }

'(\\.|[^\\'])'      { /* char literal */ ... return CHAR_LIT; }
\"([^"\\]|\\.)*\"   { /* string literal */ ... return STRING_LIT; }
```

Character literals: `'a'`, `'\n'`, `'\\'`, and so on. The escape sequence is converted to the actual character, and the character code (as an `int`) goes into `yylval.int_val`.

String literals: `"hello"`, `"%s\n"`, and so on. The surrounding `"` are stripped, escapes are resolved, and the result goes into `yylval.str.s` (the string) and `yylval.str.n` (length + `\0`).

Examples of escape handling:

```c
"hello\n"   →  bytes: 'h' 'e' 'l' 'l' 'o' 0x0A '\0'   length 7
'\n'        →  value: 10 (line feed LF in ASCII, 0x0A)
'\0'        →  value: 0  (NUL in ASCII)
```

## 6.1.3 The type rule

```yacc
type
    : INT                  { $$ = type_int(); }
    | CHAR                 { $$ = type_char(); }
    | VOID                 { /* base_size = 0 */ }
    | INT '*'              { $$ = type_ptr(4); }
    | CHAR '*'             { $$ = type_ptr(1); }
    ;
```

Note that `*` is used as a token, as in `INT '*'`. `*` is a **binary operator** (multiplication) and also a **unary operator** (dereference). bison tells them apart by context.

> **Alice**: Can't I write `int **pp`?
>
> **Bob**: Pointers in tiny-c are one level only. Make it two, and the confusion gets squared.
>
> **Alice**: If the confusion is 1, then squared it's still 1, right?
>
> **Bob**: Nit-pick-er.

## 6.1.4 Global variables: extending the top level

Up to Chapter 5 it was `program : func_defs`. In Chapter 6 we rewrite the top level so that function definitions and global declarations can be lined up together.

```yacc
program
    : top_levels                             { program = new_program($1); }
    ;

top_levels
    : /* empty */
    | top_level top_levels                   { $$ = new_node_list($1, $2); }
    ;

top_level
    : func_def                               { $$ = $1; }
    | type IDENT ';'                         { $$ = new_global_var_decl($2, $1); }
    | type IDENT '[' INT_LIT ']' ';'         { $$ = new_global_var_decl($2, type_array($1->base_size, $4)); }
    ;
```

In tiny-c, global variables have **no initializer** — only the forms `int g;` `int a[10];`. At code generation time they are placed in the `.bss` section, zero-initialized.

## 6.1.5 Extending local declarations: using type

In Chapter 3 it was `INT IDENT '=' expr ';'`, but in Chapter 6 it is `type IDENT '=' expr ';'`. The type information rides on the AST.

```yacc
stmt
    : ...
    | type IDENT '=' expr ';'                { $$ = new_var_decl($2, $1, $4); }
    | type IDENT '[' INT_LIT ']' ';'         { $$ = new_var_decl($2, type_array($1->base_size, $4), NULL); }
    | ...
    ;
```

`new_var_decl` turns `int x = 5;` into a `NODE_VAR_DECL` node. `name` is `"x"`, `type` is the `int` type, and `expr` is the initializer `5`. `int a[5];` is the same `NODE_VAR_DECL`, with `type` being the `int[5]` type and `expr` being `NULL` (arrays have no initializer).

## 6.1.6 Parameters use type too

```yacc
param
    : type IDENT                             {
        Node *p = new_ident($2);
        p->type = $1;
        $$ = p;
    }
    ;
```

Now both `int x` and `char *s` can be received in the same framework.

## 6.1.7 Subscript `a[i]`

A new node, `NODE_INDEX`. In the AST it has a left side (the array/pointer) and a right side (the index).

```yacc
primary
    : ...
    | IDENT '[' expr ']'                     { $$ = new_index(new_ident($1), $3); }
    | ...
    ;
```

`NODE_INDEX` reuses the existing `lhs` / `rhs` fields — `lhs` is the base (array/pointer) and `rhs` is the index.

Both `a[0]` and `a[i+1]` are handled by the same rule (the index is any expression). In practice tiny-c supports only the `IDENT '[' expr ']'` form (complex left sides such as `(p+1)[i]` are not allowed).

## 6.1.8 Unary `&` `*`

```yacc
unary
    : primary
    | '-' unary                              { $$ = new_unary('-', $2); }
    | '!' unary                              { $$ = new_unary('!', $2); }
    | '&' unary                              { $$ = new_unary('&', $2); }    /* added */
    | '*' unary                              { $$ = new_unary('*', $2); }    /* added */
    ;
```

`*` appears both as **binary** in `mul_expr '*' unary` and as **unary** in `'*' unary`. `a * b` matches in `mul_expr`, and `*p` matches in `unary`.

## 6.1.9 Character / string literals

```yacc
primary
    : INT_LIT                                { $$ = new_int_lit($1); }
    | CHAR_LIT                               { $$ = new_char_lit($1); }       /* added */
    | STRING_LIT                             { $$ = new_string_lit($1.s, $1.n); } /* added */
    | ...
    ;
```

- `CHAR_LIT` is just an integer value (in C, the value of `'a'` is an `int`).
- `STRING_LIT` holds the contents and length of the string. At codegen time it is placed in `.rodata`, and its **address** becomes the value of the expression (equivalent to `char *`).

## 6.1.10 Adding fields to the AST

```c
struct Node {
    /* ... existing ... */
    Type *type;        /* NODE_VAR_DECL, NODE_GLOBAL_VAR_DECL, IDENT (param) */
    char *str_val;     /* NODE_STRING_LIT */
    int str_len;       /* NODE_STRING_LIT */
};
```

`type` is attached to variable declarations and parameters. It is not attached to expression nodes (`IDENT`, `INDEX`, and so on); at code generation time it is looked up in the symbol table (or inferred from the structure of the expression).

With this, all the fields of `struct Node` are in place (they do not change in Chapter 7 or Chapter 8). Which kind of node uses which field is summarized with figures and a list in [Appendix A](../appendix/a_node.md).

## 6.1.11 An AST example

```c
int main() {
    char *s = "hello";
    return s[0];
}
```

AST:

```
PROGRAM
  FUNC_DEF main
    BLOCK
      VAR_DECL s : char*
        STRING_LIT "hello"
      RETURN
        INDEX
          IDENT s
          INT_LIT 0
```

The type of `s` is `char*`, `STRING_LIT` holds `"hello"`, and `s[0]` is an `INDEX` node. In codegen we look at this type information and generate code that reads one byte at a time in char units (next section).

## Next

Types are now in the grammar and the AST. In the next section, 6.2, we look at the heart of the code generation side — **the `gen_addr` function** and **the symmetry of lvalue / rvalue**. How `*` and `&` correspond to each other in code generation, and why an array name automatically becomes an address ("decay") — all of it can be explained by how we use `gen_addr` and `gen_expr`.

---

**Next:** [6.2 lvalue and rvalue — the world of `gen_addr`](02_lvalue.md)
