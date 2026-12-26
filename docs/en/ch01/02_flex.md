# 1.2 Intro to flex and lexer.l

![](../../images/play-ch01-02-blocks.png)

A lexical analyzer (**lexer**) is a program that converts a source code string into a sequence of **tokens**.

![Source string → token sequence (lexical analysis)](../../images/diagrams/en/fig-1-3.svg)

Writing this by hand is tedious and error-prone. That is where **flex** comes in ── **a program that automatically generates lexers**. From a definition file containing regular expressions and actions (what to do on a match), it generates C source code for us.

![lexer.l → flex → lex.yy.c](../../images/diagrams/en/fig-1-4.svg)

Write `lexer.l`, run it through flex to generate `lex.yy.c`, compile that with gcc, and the lexer is done.


## 1.2.1 Structure of a flex file

A `.l` file (a flex definition file) is divided into three sections. They are separated by lines reading `%%`.

```flex
%{
   /* C code (top) */                         ← section 1
%}

   /* options */

%%

   /* pattern and action definitions */       ← section 2

%%

   /* C code (bottom) */                      ← section 3
```

| Section | Contents |
|------|------|
| Section 1 | C header #includes and option declarations. The part surrounded by `%{ ... %}` is pasted as is at the top of the generated code |
| Section 2 | Pattern → action. **This is the main body** |
| Section 3 | C helper functions (not used this time) |

Just think of `%%` as "the boundary line between sections".


## 1.2.2 Patterns and actions

Section 2 is written like this.

```flex
pattern     { action }
pattern     { action }
...
```

As flex reads the input string, it decides "which pattern matches". When one matches, it runs the corresponding action (C code).

Example:

```flex
"hello"      { printf("hello!\n"); }
"world"      { printf("world!\n"); }
[0-9]+       { printf("number: %s\n", yytext); }
.            { /* do nothing */ }
```

Here `yytext` is a variable that flex provides for us, and it holds **the matched string itself**. If `[0-9]+` matches `42`, `yytext` becomes the string `"42"`.


## 1.2.3 Two important rules

When flex picks a pattern, there are two implicit rules.

### Rule A: longest match

When several patterns match from the same position, the one that **matches the longest** is chosen.

For example, suppose we have the following patterns.

```flex
"if"          { return IF; }
[a-zA-Z_]+    { return IDENT; }
```

If the input is just `if`, both patterns match "the two characters `if`", a tie.

But if the input is `iframe`, `"if"` matches only two characters, while `[a-zA-Z_]+` matches all six. flex takes the longest match and treats `iframe` as IDENT. This is "the longest-match principle".

> **Alice**: If I write `return42`, does it split into `return` and `42`?
>
> **Bob**: Nope. flex is painfully literal, so it decides there's a single name called `return42`.

### Rule B: first one wins

When several longest matches have the same length, **the pattern written first** wins.

```flex
"int"                    { return INT; }
[a-zA-Z_][a-zA-Z0-9_]*   { return IDENT; }
```

When the input is `int`, both match "the three characters `int`", a tie. `"int"`, which comes first in order, is adopted. So `int` becomes an INT token, not IDENT.

**If the order is reversed, `int` gets recognized as IDENT, and keywords and identifiers can no longer be told apart.** That is why keywords are written before identifiers.


## 1.2.4 yylval — carrying a value back

When you write `return INT;`, flex returns only the token name (INT) to the caller. But for integer literals and identifiers, we also want to pass **the value itself**. When we read `42`, we want to say "an INT_LIT token, with value 42".

The mechanism for that is `yylval`. `yylval` is a variable shared by flex and bison, a place to put the value that comes with a token.

```flex
[0-9]+    { yylval.int_val = atoi(yytext); return INT_LIT; }
```

This means "when a digit string matches, convert `yytext` (the matched string, for example `"42"`) to an integer with `atoi`, put it into `yylval.int_val`, and return an INT_LIT token".

`yylval` is a struct (a union), and it can hold many kinds of values. For an integer, `int_val`; for a string, `name` — the fields are used according to the kind. We write the definition of this union in the next section (bison).


## 1.2.5 The whole lexer.l for Chapter 1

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

With just this, you have a lexer.


## 1.2.6 Reading it line by line

### Section 1 (top)

```flex
%{
#include "ast.h"
#include "parser.tab.h"
%}
```

The part surrounded by `%{ ... %}` is copied as is to the top of the generated C code.

- `ast.h` is for using the AST node types (situations where `Node *` is used inside `yylval` will come up in the future).
- `parser.tab.h` is a header file that bison generates, and it contains the definitions of the token names (INT, RETURN, INT_LIT, ...) and the type definition of `yylval`. Without it, the token names would be undefined.

### Options

```flex
%option noyywrap
```

By default, flex tries to call a function named `yywrap` that "checks whether there is a next file when it finishes reading a file". It is for processing multiple files in a row, but we only handle one file this time, so we don't need it. We disable it with `noyywrap`. If you don't write this, the link step demands an implementation of `yywrap`.

### Section 2 (patterns and actions)

```flex
"int"       { return INT; }
"return"    { return RETURN; }
```

Keywords. When the string `int` comes, an INT token; for `return`, a RETURN token. They carry no value, so `yylval` is not touched. It is important to **write them before the identifier pattern**.

```flex
[0-9]+      { yylval.int_val = atoi(yytext); return INT_LIT; }
```

Integer literals. When a run of digits matches, convert `yytext` (the matched string) to an int with `atoi`, put it into `yylval.int_val`, and return an INT_LIT token.

```flex
[a-zA-Z_][a-zA-Z0-9_]*  { yylval.name = strdup(yytext); return IDENT; }
```

Identifiers. "Starts with a letter/underscore, and the rest is letters/digits/underscores". `yytext` is a pointer into flex's internal buffer, and it gets overwritten by the next match. So we copy it to the heap with `strdup` before putting it into `yylval.name`.

```flex
"("         { return '('; }
")"         { return ')'; }
"{"         { return '{'; }
"}"         { return '}'; }
";"         { return ';'; }
```

Symbols. They carry no value. As in `return '('`, the token name is **the character itself**. This is bison's convention: for a one-character symbol, its character code is used as the token number. It saves the trouble of defining the token under a separate name.

> **Aside: don't token numbers collide?**
>
> Every value that `yylex()` returns is a single `int`. `return '('` returns 40 (the ASCII code of '('), and `return IDENT` returns some other integer. It would be a problem if the two collided.
>
> bison assigns **integers from 256 up**, in order, to the named tokens (`INT`, `RETURN`, `INT_LIT`, `IDENT` ...). So they can never collide with one-character tokens, which live in the ASCII range (0–255). If you peek at the `parser.tab.h` produced in the next section, 1.3, you'll see definitions like these lined up:
>
> ```c
> #define INT       258
> #define RETURN    259
> #define INT_LIT   260
> #define IDENT     261
> ```
>
> To sort it out:
>
> | Range of return value | Meaning |
> |-----------|-----|
> | 0 | EOF |
> | 1–255 | One-character token (the ASCII code of that character) |
> | 256– | Named token (assigned by bison) |
>
> The parser side tells them apart by which range the received `int` falls in. We don't need to be aware of these numbers; we can just write names like `'('` and `IDENT`.

```flex
[ \t\n]+    { /* skip whitespace */ }
"//".*      { /* skip line comments */ }
```

Whitespace and comments. If the action does nothing on a match (doesn't `return`), flex doesn't pass that token to the caller and tries the next match. In other words, it is **skipped**.

```flex
.           { fprintf(stderr, "unknown char: %c\n", *yytext); exit(1); }
```

The final fallback. A single character that matched no pattern becomes an error here. `.` is "any one character except newline", but newlines are matched first by `[ \t\n]+` above, so that's no problem.


## 1.2.7 Following an actual tokenization

Let's follow how this lexer processes the input `int main() { return 42; }`. flex matches from left to right, using longest match + first one wins.

| Position | Remaining input | Match | Action |
|-----|-----------|-------|------|
| 0 | `int main() { return 42; }` | `"int"` | return INT |
| 3 | ` main() { return 42; }` | `[ \t\n]+` (` `) | skip |
| 4 | `main() { return 42; }` | `[a-zA-Z_]...` (`main`) | yylval.name = "main"; return IDENT |
| 8 | `() { return 42; }` | `"("` | return '(' |
| 9 | `) { return 42; }` | `")"` | return ')' |
| 10 | ` { return 42; }` | `[ \t\n]+` | skip |
| 11 | `{ return 42; }` | `"{"` | return '{' |
| 12 | ` return 42; }` | `[ \t\n]+` | skip |
| 13 | `return 42; }` | `"return"` | return RETURN |
| 19 | ` 42; }` | `[ \t\n]+` | skip |
| 20 | `42; }` | `[0-9]+` | yylval.int_val = 42; return INT_LIT |
| 22 | `; }` | `";"` | return ';' |
| 23 | ` }` | `[ \t\n]+` | skip |
| 24 | `}` | `"}"` | return '}' |
| 25 | (end) | | return 0 (EOF) |

The token sequence that reaches the caller (the bison parser in Section 1.3) looks like this.

```
INT, IDENT(main), '(', ')', '{', RETURN, INT_LIT(42), ';', '}'
```

The sequence of characters has been converted into nine meaningful chunks. This is lexical analysis.


## 1.2.8 The code flex generates

Running `lexer.l` through flex generates a C source called `lex.yy.c`.

```bash
$ flex -o lex.yy.c lexer.l
```

Its contents are hundreds to thousands of lines of C code (mostly tables and loops implementing an automaton). We don't need to read it directly. There are only two points to remember.

- A function **`int yylex(void)`** is defined. Each call returns the next token. When it reaches EOF, it returns 0.
- The input file is set in a global variable (`FILE *`) called **`yyin`**. The default is standard input.

The parser that bison generates calls `yylex()` internally to pull out tokens. All we have to do is set the input file in `yyin` and call bison's parser.


## Next

In the next section, 1.3, we write the parser that assembles this token sequence into a **tree**. bison ── a code-generation tool that goes hand in hand with flex.

---

**Next:** [1.3 Intro to bison and parser.y](03_bison.md)
