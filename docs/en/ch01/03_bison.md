# 1.3 Intro to bison and parser.y

![](../../images/play-ch01-03-picnic.png)

The lexer converted the source code into a sequence of tokens. Next is the **parser**.

The parser's job is to decide whether the token sequence is "grammatically correct", and at the same time assemble it into **the shape of a tree** (the AST).

![Token sequence → AST (parsing)](../../images/diagrams/en/fig-1-5.svg)

That is where **bison** comes in. In the same spirit as flex, it generates C source code from a definition file containing grammar rules and actions.

![parser.y → bison → parser.tab.c / parser.tab.h](../../images/diagrams/en/fig-1-6.svg)


## 1.3.1 What is a grammar?

To understand parsing, we first need to get hold of the idea of a **grammar**.

A grammar is a collection of rules describing "**what counts as a correct structure**". For example, English, a natural language, has a grammar too.

```
sentence → subject verb object
subject  → "I" | "You" | "He" | ...
verb     → "see" | "love" | ...
object   → "you" | "him" | ...
```

"`I see you` is a correct sentence (subject, verb, object in that order)". "`see you I` is not correct". ── Making judgments like these is what a grammar does.

The grammar of a programming language works on the same idea.

```
return_stmt → "return" expr ";"
expr        → integer_literal
```

"`return 42;` is a correct return statement". "`return ;` is not correct in tiny-c (the expression is missing)". ── We write rules like these.

In bison, this is written as follows.

```
ret_stmt
    : RETURN expr ';'
    ;

expr
    : INT_LIT
    ;
```

`ret_stmt` and `expr` on the left-hand side are called **nonterminals**, and they represent "names that expand into other things".
`RETURN`, `';'` and `INT_LIT` on the right-hand side are **terminals** (= tokens), the things that actually flow in from the lexer.

"A nonterminal can be expanded further by other rules; a terminal cannot be broken down any further." ── This distinction is important.


## 1.3.2 The smallest example

Let's look at the smallest example in the bison style. Consider a parser for "a mini language whose only expression is an integer literal".

```
program
    : stmt
    ;

stmt
    : RETURN expr ';'
    ;

expr
    : INT_LIT
    ;
```

Three rules are lined up. Putting each into words gives this.

- **"A `program` consists of a `stmt`"** ── `program` is the start symbol, and the whole source code is matched against `program`. It says that a program, when it comes down to it, is a single statement (stmt).
- **"A `stmt` consists of a `RETURN` token, an `expr`, and a `;` token, in sequence"** ── It decides that the shape of a statement is the three things "`return`, some expression, a semicolon" lined up in this order.
- **"An `expr` consists of an `INT_LIT` token"** ── It says that an expression is a single integer literal and nothing more.

On the left of `:` is "the name being defined", and on the right is "the contents (sequence) of that name".

Rules can refer to each other. `expr` appears inside the definition of `stmt`, and the definition of `expr` is written as yet another rule. By chaining rules through names like this, nested grammatical structures can be expressed.

`program` is the **start symbol** ── the name that is the entrance to the grammar. bison regards the left-hand side of the rule at the top of the file as the start symbol. It is a declaration that "the whole program can be explained by expanding from `program`".

With this, we have a grammar for "a language that accepts only `return integer;`". When the token sequence `RETURN INT_LIT ';'` comes in, the rules apply in the order `expr → INT_LIT`, `stmt → RETURN expr ';'`, `program → stmt`, and we can finally get back up to `program`. bison decides mechanically whether we "can get back up".

bison decides whether the token sequence follows these rules while reading it from left to right. At the same time, it can run an action (C code) at the moment a rule matches. We use actions to assemble the AST.


## 1.3.3 Actions and `$1`, `$2`, `$$`

You write an action after the right-hand side of a rule, inside `{ ... }`.

```
ret_stmt
    : RETURN expr ';'   { /* this is the action */ }
    ;
```

This is the crux of using bison. **When a rule actually matches (= when the input token sequence fits that rule), the C code of the corresponding action runs**. For the rule above, for example, the moment the sequence "`RETURN`, `expr`, `;`" is recognized, the contents of `{ ... }` run.

A grammar rule is "the thing that defines a shape", and an action is "what to do when that shape is found" ── the two come as a set. bison does the shape checking automatically for us, and we only have to write **"what to do when a shape is formed"**. In the actions, we create AST nodes and connect them. The actual rules look like this.

```
expr
    : INT_LIT           { $$ = new_int_lit($1); }
    ;

ret_stmt
    : RETURN expr ';'   { $$ = new_return($2); }
    ;
```

There are two kinds of "values" that actions deal with.

- **`$1`, `$2`, `$3`, ...** ── The value of each element on the right-hand side of the rule. The number stands for the **position** (1st, 2nd, 3rd).
- **`$$`** ── The value of the left-hand-side nonterminal itself (`expr`, `ret_stmt`, and so on). The value set by `$$ = ...` in an action is pulled out when a higher rule refers to this nonterminal (as `$2` and so on).

The `expr` rule: the right-hand side is just one `INT_LIT`. `$1` is the value of that `INT_LIT` (the integer `42`). We pass it to `new_int_lit` to make a leaf node, and put it into `$$`. This makes `expr` a rule that returns a `Node *`.

Here, "the value of `$1` is `42`" is a little confusing. On the flex side we wrote `[0-9]+ { yylval.int_val = atoi(yytext); return INT_LIT; }`. The `INT_LIT` in `return INT_LIT;` is internally expanded to a token number (an integer like 260, for example), and that tells bison "what the next token is". **What goes into `$1` is not this 260 but the value put into `yylval.int_val` just before (that is, `42`).** "The value of a token" and "the number representing the kind of token" are different things ── we'll see the detailed mechanism of how the type and contents of `$1` are decided in 1.3.4 (`%union` / `%token`).

The `ret_stmt` rule: the right-hand side has three elements, `RETURN`, `expr`, `;`, and `$1` `$2` `$3` correspond to each of them. `$2` is `expr` ── the node that the rule above, `expr: INT_LIT {$$=new_int_lit($1);};`, put into `$$`. We wrap it with `new_return` to make a return statement node.

Each time a rule matches, a small node is assembled, which becomes an argument to a rule further up, and in the end the whole tree is complete. Picture building it up from the leaves of the tree toward the root.

> **Alice**: `$$ = new_return($2);` ...Dollar signs everywhere. Am I getting paid?
>
> **Bob**: `$2` is the second part on the right-hand side, and `$$` is the value this rule returns. Not a single cent changes hands.
>
> **Alice**: Aw, what a letdown.


## 1.3.4 `%union`, `%token`, `%type` ── telling bison the types of values

bison rules deal with values (`$1`, `$$`), but we have to tell bison the types of those values. "This `$2` is a `Node *`, okay?"

There are three mechanisms for that.

### List all the types with `%union`

```
%union {
    int int_val;
    char *name;
    Node *node;
    NodeList *list;
}
```

This declares that "the type of a value used in this parser is either an integer, a string, a node, or a node list". In practice a union is defined, and `yylval` gets this type as well.

### Tell bison a token's type with `%token <field> NAME`

```
%token <int_val> INT_LIT
%token <name> IDENT
%token INT RETURN
```

- The value of an `INT_LIT` token is the `int_val` field (that is, `int`)
- The value of an `IDENT` token is the `name` field (that is, `char *`)
- `INT` and `RETURN` carry no value

`%token <int_val> INT_LIT` is a declaration that tells bison "take the value of an `INT_LIT` token from `yylval.int_val`". It fits with what we wrote on the flex side, `yylval.int_val = atoi(yytext);`.

### Tell bison a nonterminal's type with `%type <field> RULE`

```
%type <node> func_def stmt expr
%type <list> stmts
```

- The results of the `func_def`, `stmt` and `expr` rules are the `node` field (`Node *`)
- The result of the `stmts` rule is the `list` field (`NodeList *`)

With these declarations, bison treats `$1` and `$$` in actions as the correct types.

Where the values of `$1` and `$$` are placed and how they are handed over is summarized with figures in [Appendix C](../appendix/c_union.md) (the final form through Chapter 7).


## 1.3.5 The whole parser.y for Chapter 1

```c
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

%type <node> func_def stmt expr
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
    : INT_LIT           { $$ = new_int_lit($1); }
    ;

%%
```

The sections are divided by `%%`, the same as in flex.


## 1.3.6 Reading it one section at a time

### Section 1 (C code at the top)

```c
%{
#include <stdio.h>
#include <stdlib.h>
#include "ast.h"

extern int yylex(void);
void yyerror(const char *s) { fprintf(stderr, "parse error: %s\n", s); exit(1); }

Node *program;  /* parser result */
%}
```

- `#include "ast.h"` makes the AST node types and the `new_xxx` constructors available.
- `yylex` is the function flex generates (it returns the next token). The `extern` declaration says "it is in another file".
- `yyerror` is the function bison calls on a syntax error. We define it. For now it just prints an error message and exits.
- `Node *program` is a global variable that holds the result of parsing. It is accessed from the `main` function.

### Declaration section (`%union`, `%token`, `%type`)

As explained in 1.3.4. This is the section that tells bison the type information.

### Section 2 (grammar rules)

Let's look at them in order.

```
program
    : func_def          { program = $1; }
    ;
```

"**A program consists of one function definition**". The node (`Node *`) returned by the `func_def` rule is saved in the global variable `program`. This is the compiler's final result.

`$$` is not set, but nobody uses the result of the `program` rule, so that's fine.

```
func_def
    : INT IDENT '(' ')' '{' stmts '}'
                        { $$ = new_func_def($2, new_block($6)); }
    ;
```

"**A function definition has the form `int name ( ) { sequence of statements }`**".

- `$1` is `INT` (no value)
- `$2` is the value of `IDENT`, that is, the function name string (`char *`, for example `"main"`)
- `$6` is the result of `stmts`, that is, the list of statements (`NodeList *`)

`new_block($6)` wraps the list of statements in a block node, and `new_func_def($2, ...)` turns it into a function definition node.

```
stmts
    : /* empty */       { $$ = NULL; }
    | stmt stmts        { $$ = new_node_list($1, $2); }
    ;
```

"**A sequence of statements is either empty, or one statement followed by a sequence of statements**" ── this is the definition of "a sequence of statements" by **recursion**.

`|` means "or", and it lines up two alternatives.

- When empty: `$$` is NULL.
- When a statement is followed by another "sequence of statements": `new_node_list($1, $2)` makes a list with "this statement at the head, the rest of the sequence behind it".

For example, when there is exactly one statement (`stmt`), first `stmts` matches the empty rule and becomes `NULL`, and then `new_node_list($1, NULL)` ── "a list (`stmts`) of just this statement" ── is made.

> **Aside: right recursion and left recursion**
>
> The rule above is called **right recursion** (`stmts : stmt stmts`) ── the form where the recursion is on the right side of the rule's right-hand side. There is also a way of writing it called **left recursion**, putting the recursion on the left side as in `stmts : stmts stmt`, and in bison left recursion is preferred for memory efficiency (the internal stack stays shallow during parsing). But with left recursion the list gets built in **reverse order**, so a reversal step is needed afterward. tiny-c only handles small programs, so the difference in memory efficiency is practically zero. We choose code simplicity and adopt **right recursion**.

```
stmt
    : RETURN expr ';'   { $$ = new_return($2); }
    ;
```

"**A statement has the form `return expr;`**". `$2` is the expression node. `new_return` makes a return statement node. The current grammar has no other kinds of statements, but in later chapters `if`, `while`, variable declarations, blocks, assignment expressions and more will be added.

```
expr
    : INT_LIT           { $$ = new_int_lit($1); }
    ;
```

"**An expression is only an integer literal**". `$1` is the value of the INT_LIT token (`int`). `new_int_lit` makes an integer literal node.

## 1.3.7 Following a parse

Let's follow how the token sequence of the input `int main() { return 42; }` passes through this parser.

Token sequence:

```
INT  IDENT(main)  '('  ')'  '{'  RETURN  INT_LIT(42)  ';'  '}'
```

bison reads tokens from left to right, and when a rule matches, it builds the tree **in reverse** (from the leaves to the root). This is called "**bottom-up parsing**".

Let's go step by step.

1. **Read `INT_LIT(42)`** → matches the rule `expr : INT_LIT`. `new_int_lit(42)` makes a node, which becomes the result of `expr` (`$$`).
   ![The INT_LIT token becomes a node](../../images/diagrams/en/fig-1-7.svg)

2. **The three elements `RETURN expr ';'` are all there** → matches the rule `stmt : RETURN expr ';'`. `new_return(...)` makes a return statement node.
   ![The RETURN node is made](../../images/diagrams/en/fig-1-8.svg)

3. **`stmt stmts` is all there** (one `stmt`, and the `stmts` after it is empty) → matches the rule `stmts : stmt stmts`. `new_node_list(stmt, NULL)` makes a list of one statement.

4. **The seven elements `INT IDENT '(' ')' '{' stmts '}'` are all there** → matches the rule `func_def : ...`. `new_block(stmts)` makes a block node, and `new_func_def("main", block)` makes a function definition node.
   ![The completed tree](../../images/diagrams/en/fig-1-9.svg)

5. **`func_def` is complete** → matches the rule `program : func_def`. Assigned to the global variable `program`.

With this the AST is complete, and the whole tree can be accessed from `program`.

Displaying it with `--dump-ast` gives the shape we saw earlier:

```
FUNC_DEF main
  BLOCK
    RETURN
      INT_LIT 42
```

The advantage of bottom-up parsing is that each rule's action runs "with the child nodes already in place". When `stmt : RETURN expr ';'` runs, `expr` has already been evaluated and its node exists. That is why `new_return($2)` can be written so naturally.


## 1.3.8 The code bison generates

Running `parser.y` through bison generates two files.

```bash
$ bison -d -o parser.tab.c parser.y
```

- **`parser.tab.c`**: the C source of the parser itself. It contains a function called `yyparse()`.
- **`parser.tab.h`**: a header containing `#define`s for the token names (INT, RETURN, INT_LIT, ...) and the type definition of `yylval` (generated from `%union`). By including this in flex's `lexer.l`, the token names and the type of `yylval` can be shared.

The `-d` option is the key to generating the header. If you forget it, `parser.tab.h` is not generated, and you get a build error on the flex side.

When you call `yyparse()`, it consumes tokens while calling flex's `yylex()` internally, and runs an action each time a rule matches. At the end, the AST is ready in the global variable `program`.


## 1.3.9 How flex and bison work together

![Input file → yyin → yylex → yyparse → program](../../images/diagrams/en/fig-1-10.svg)

There are only three things to do in `main.c`:

1. Set the input file in `yyin`
2. Call `yyparse()`
3. Take the AST out of `program` and use it


## Next

In the next section, 1.4, we look at the implementation of the tree itself that we built here (`ast.h` and `ast.c`), starting from the design intent.

---

**Next:** [1.4 The AST and ast.h / ast.c](04_ast.md)
