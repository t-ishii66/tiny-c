![](../../images/play-appendix-c-box-stack.png)

# Appendix C — `%union` and the value stack

The actions in `parser.y` are full of lines like `$$ = new_var_decl($2, $1, $4);`. `$1` and `$2` sometimes hold a `Type *`, sometimes a `char *`, and sometimes a `Node *`. What decides that is `%union`.

In this appendix, for each very short piece of code, we show in figures the values the lexer passes, and `$1`, `$2`, …, `$$` at the moment the parser runs an action. What we cover is the final form of Chapter 7 (`steps/ch07/src/`). The basic explanation is in 1.2.4 (`yylval`) and 1.3.3 to 1.3.4 (`$1`, `%union`).

## C.1 `%union` is a union

```c
/* parser.y */
%union {
    int int_val;
    char *name;
    struct { char *s; int n; } str;
    Node *node;
    NodeList *list;
    Type *type;
}
```

bison turns this into the C union `YYSTYPE` and writes it out to `parser.tab.h`. The variable `yylval`, through which the lexer and the parser pass values, is also of this type.

![Memory layout of YYSTYPE. int_val (4 bytes), name, node, list, type (8 bytes each), and str (s 8 bytes + n 4 bytes + 4 bytes of padding) all overlap starting from byte 0. The size matches the largest, str: 16 bytes](../../images/diagrams/en/fig-C-1.svg)

- Unlike a struct, all the members overlap in **the same place**. Only one value can be held at a time.
- Which member it's read through is decided by the `<…>` of `%token` and `%type`. If you write `%token <name> IDENT`, the value of `IDENT` is read through `name`.
- Tokens without `<…>` (`INT`, `'='`, `';'`, and so on) have no value.

### Colours in the figures

In this appendix, values of `YYSTYPE` appear in 2 places. Both are the same type, but they're placed in different places, so the figures use different colours.

- **The yellow box is the lexer's `yylval`**. Each time the lexer reads one token, it puts the value here. There is only one container, and it is overwritten when the next token is read (Figures C-1, C-2, C-6).
- **The olive boxes are the parser's value stack**. When the parser receives a token, it copies the value that is in `yylval` at that moment and pushes it onto the stack. Until the right-hand side of a rule is complete, many levels stay stacked up. `$1`, `$2`, … are these levels (Figures C-3 to C-5).

The colours of the `Node` boxes (blue, grey) and the `Type` box (green) are the same as in Appendix A and Appendix B.

## C.2 The lexer passes values

![When the lexer reads int x = 42;, the tokens INT, IDENT, '=', INT_LIT, ';' come out. For IDENT, yylval.name points to the "x" made by strdup, and for INT_LIT, yylval.int_val is 42. The other 3 have no value](../../images/diagrams/en/fig-C-2.svg)

Extracting the `parser.y` declarations and the `lexer.l` rules for the 5 tokens in the figure gives the following.

```c
/* parser.y */
%token <int_val> INT_LIT CHAR_LIT
%token <name> IDENT
%token INT CHAR VOID RETURN IF ELSE WHILE     /* no <…>: no value */

/* lexer.l */
"int"                   { return INT; }
"="                     { return '='; }
";"                     { return ';'; }
[0-9]+                  { yylval.int_val = atoi(yytext); return INT_LIT; }
[a-zA-Z_][a-zA-Z0-9_]*  { yylval.name = strdup(yytext); return IDENT; }
```

- For a token that has a value, the member is written with `<…>` in `%token`. Before it does `return`, the lexer puts the value into that member (`yylval.int_val` for `INT_LIT`, `yylval.name` for `IDENT`).
- `INT` is declared without `<…>`, so it has no value. The lexer only does `return` with the kind.
- One-character tokens like `'='` and `';'` aren't declared with `%token`. The character itself is `return`ed as the kind. These have no value either.

The reason for `strdup` on `IDENT` is that `yytext` is overwritten when the next token is read. The copied string later goes into the `name` of a `Node` as is.

## C.3 The value stack and `$1` to `$$`

The parser pushes the symbols it reads onto a stack one by one, and alongside them it also pushes the values of the symbols. This sequence of values is the **value stack**. When the right-hand side of a rule is complete, the values of the right-hand side symbols become `$1`, `$2`, … as they are. The values that were in the yellow box (`yylval`) in C.2 are copied into olive boxes (levels of the value stack) when the parser receives the tokens. `$2` is that copy. What gets copied is only the pointer `yylval.name`; the string `"x"` itself is not copied. `$2` also points to the same string that the lexer made with `strdup`.

![The moment the rule stmt : type IDENT '=' expr ';' is complete for int x = 42;. $1 (type) points to a Type, $2 (IDENT) to the string "x", $4 (expr) to NODE_INT_LIT 42. $3 and $5 have no value. The name, type, and expr of the NODE_VAR_DECL made by the action $$ = new_var_decl($2, $1, $4) point to the same "x", Type, and NODE_INT_LIT](../../images/diagrams/en/fig-C-3.svg)

- The `Type` of `$1` was made earlier and pushed by the action `$$ = type_int();` of the rule `type : INT`.
- The `expr` of `$4` is `42` having become a `primary` (`$$ = new_int_lit($1);`), with the same pointer then handed along through `unary`, `mul_expr`, …, `expr` by `$$ = $1;`.
- In the code bison generates, `$2` is replaced with "the `.name` at the corresponding position of the value stack." You don't have to write the member name because you wrote `%token <name> IDENT`.
- `$3` and `$5` have no value, so if you use them in an action (for example `$$ = some_func($3, $5);`), bison makes it an error.

When the action finishes, the 5 values of the right-hand side are taken off the stack, and in their place `$$` (the new `NODE_VAR_DECL`) is pushed as one value for `stmt`.

Look at the 3 arrows coming out of the `NODE_VAR_DECL` (`$$`) at the bottom of the figure. The arrows for `name`, `type`, and `expr` reach the same boxes (the string `"x"`, `Type`, `NODE_INT_LIT`) as the arrows coming out of `$2`, `$1`, and `$4` above. `new_var_decl` just puts the right-hand side values (pointers) into the fields as they are; it doesn't duplicate the string, the `Type`, or the node.

> **Alice**: `$1`, `$$`... are we talking about money?
>
> **Bob**: It's which slot on the value stack. `$$` is the value of the whole rule.
>
> **Alice**: Two dollar signs, so it must be the boss.

## C.4 Function definitions

![The moment the rule func_def is complete for int f(int a) { return a; }. $1 is a Type (thrown away unused), $2 is "f", $4 is NODE_IDENT a (type int) via a NodeList, $7 is NODE_RETURN (expr is NODE_IDENT a) via a NodeList. $3, $5, $6, $8 have no value. The action is $$ = new_func_def($2, $4, new_block($7))](../../images/diagrams/en/fig-C-4.svg)

- There are 8 items on the right-hand side, but only 4 of them, `$1`, `$2`, `$4`, `$7`, have a value. This is why the numbers in the action skip around.
- `$1` (the return type) isn't used in the action. tiny-c's `FUNC_DEF` doesn't hold the return type (A.4.1 in Appendix A).
- `$4` and `$7` are the `list` member, that is, `NodeList *`. `$7` is wrapped in a `NODE_BLOCK` with `new_block` before being passed.

After the action finishes, it looks like this.

![After the action. The 8 levels of the right-hand side are taken off, and just 1 level, the $$ of func_def, is pushed. $$ points to NODE_FUNC_DEF; name is "f", params is NODE_IDENT a (type int) via a NodeList, and body points to the NODE_BLOCK made by new_block. The stmts of NODE_BLOCK is NODE_RETURN (expr is NODE_IDENT a) via a NodeList. The Type of $1 is not pointed to from anywhere](../../images/diagrams/en/fig-C-5.svg)

- The 8 levels of the right-hand side are taken off the value stack, and just 1 level, `$$`, is pushed.
- What `$2`, `$4`, `$7` pointed to is connected as is to the ends of the `name`, `params`, and `body` of `NODE_FUNC_DEF`. Between `body` and it, one `NODE_BLOCK` made by `new_block` is inserted.
- The `Type` of `$1` is no longer pointed to from anywhere. To keep the implementation simple, tiny-c doesn't use the return type of a function. `return` just puts the value of the expression in `%eax` and returns, and the caller always receives it as an `int`.

## C.5 String literals

![The string literal "hi". The s of yylval.str set by the lexer and the str_val of the NODE_STRING_LIT made by the action point to the same buffer h, i, \0 that the lexer allocated with malloc. n and str_len are 3](../../images/diagrams/en/fig-C-6.svg)

String literals alone have 2 values (the contents and the length). So the `str` member is made a small struct, and in the action you write all the way down to the inner fields, `$1.s` and `$1.n`. The yellow box in the figure is `yylval.str` at the point the lexer has filled it. When the parser receives it, the same value is copied onto the value stack, and that becomes the `$1` of the action.

- The lexer removes the `"` before and after the `"hi"` written in the source, leaving only the contents `hi`, turns escapes such as `\n` into one character, and writes it into a buffer allocated with `malloc` (6.1.2).
- `n` is the length including the final `\0`. For `"hi"` it is 3.
- The action doesn't copy the buffer; it puts the pointer into `str_val`. The `str` of `StrLit`, codegen's table of string literals, also points to the same buffer (B.6 in Appendix B).

## C.6 List

| Member | C type | Symbols that use it | Where the value is put in | Ch. |
| --- | --- | --- | --- | --- |
| `int_val` | `int` | `INT_LIT`, `CHAR_LIT` | Lexer | 1 (6 for `CHAR_LIT`) |
| `name` | `char *` | `IDENT` | Lexer (`strdup`) | 1 |
| `str` | `struct { char *s; int n; }` | `STRING_LIT` | Lexer | 6 |
| `node` | `Node *` | `top_level`, `func_def`, `stmt`, `expr`, `assign`, `equality`, `relational`, `add_expr`, `mul_expr`, `unary`, `primary`, `param` | Parser actions | 1 |
| `list` | `NodeList *` | `top_levels`, `stmts`, `params`, `param_list`, `args`, `arg_list` | Parser actions | 1 |
| `type` | `Type *` | `type` | Parser actions | 6 |

The symbols that have no value are the keywords (`INT`, `CHAR`, `VOID`, `RETURN`, `IF`, `ELSE`, `WHILE`), the two-character operators (`EQ_OP`, `NE_OP`, `LE_OP`, `GE_OP`), and the one-character tokens (`'+'`, `'('`, `';'`, and so on).

---

**Next:** [Back to the top page](../../../README.md)
