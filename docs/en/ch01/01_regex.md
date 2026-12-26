# 1.1 Regular Expression Basics

![](../../images/play-ch01-01-bubbles.png)

The lexer's job is to cut the source code, a sequence of characters, into **meaningful chunks** (tokens).

```
"int main() { return 42; }"
              ↓
[int] [main] [(] [)] [{] [return] [42] [;] [}]
```

To do this, we have to teach the machine **"which patterns of strings to recognize as which tokens"**. "When the string `return` comes, treat it as a keyword." "A run of digits is an integer literal." "A string that starts with a letter is an identifier." ── The tool for expressing rules like these is the **regular expression**.

flex writes the lexing rules as regular expressions. Let's go through the minimum we use in Chapter 1, in order.


## 1.1.1 The string itself

The simplest pattern is the string itself.

```
int
```

This matches "the sequence of the three characters `int`".

If you surround it with double quotes, even characters with special meanings are treated as "just the characters".

```
"return"
```

This also matches "the sequence of the six characters `return`". For letters and digits alone, quotes or no quotes are the same, but for symbols like `;` and `(` it is safer to surround them with quotes.

```
";"     ← one semicolon character
"("     ← one left-parenthesis character
```

In flex, we make it a habit to surround symbols with double quotes to avoid confusion.


## 1.1.2 Character classes `[...]`

What expresses "**any one of these characters**" is a **character class**.

```
[0-9]      ← any one character from 0 to 9
[a-z]      ← any one character from a to z
[a-zA-Z]   ← one letter (either upper or lower case)
[abc]      ← any one of a, b, c
```

`-` specifies a range. `[0-9]` is any one character among "0 or 1 or 2 or ... or 9".

Ranges can be combined.

```
[a-zA-Z_]  ← one letter or underscore
```


## 1.1.3 Repetition `+` and `*`

What expresses "a repetition of the same pattern" is a **quantifier**.

```
[0-9]+     ← a run of one or more digits
[0-9]*     ← a run of zero or more digits (that is, "zero characters is fine too")
```

`+` is "one or more times", `*` is "zero or more times".

| Pattern | Examples that match |
|---------|------------|
| `[0-9]+` | `0`, `1`, `42`, `12345` |
| `[a-z]+` | `a`, `hello`, `xyz` |
| `[0-9]*` | (empty string), `0`, `42` |

`[0-9]+` can be used as is as the pattern for an "integer literal".


## 1.1.4 Concatenating patterns

Placing patterns side by side means "they appear in order".

```
[a-zA-Z_][a-zA-Z0-9_]*
```

This is:

- The first character: a letter or underscore
- After that: zero or more letters, digits, or underscores

In other words, the pattern for an **identifier** (a variable name or function name in C). It matches `x`, `main`, `my_var`, `buf123`, and so on. Something that starts with a digit, like `1var`, does not match.


## 1.1.5 Any one character `.`

The period `.` stands for "**any one character except newline**".

```
.          ← any one character except newline
```

Combine it with `*` and it becomes "everything up to the newline".

```
"//".*     ← starts with // and everything up to the newline
```

This is the pattern for a C++-style line comment.


## 1.1.6 Whitespace and newlines

```
[ \t\n]+
```

It means "one or more consecutive characters, each a space, a tab, or a newline".

- ` ` is an ordinary blank (space)
- `\t` is a tab
- `\n` is a newline

Something escaped with `\` is treated as "one character with a special meaning". In flex we use this pattern to skip whitespace.


## 1.1.7 The regular expressions used in Chapter 1

| Notation | Meaning |
|------|------|
| `"int"` | The string `int` itself |
| `[0-9]` | One digit |
| `[a-zA-Z_]` | One letter or underscore |
| `+` | One or more repetitions of the preceding pattern |
| `*` | Zero or more repetitions of the preceding pattern |
| `.` | Any one character except newline |
| `\t` | The tab character |
| `\n` | The newline character |

Regular expressions also have `?`, `|`, `{n,m}`, grouping `(...)`, and more, but Chapter 1 doesn't use them. We'll introduce them in later chapters when they become necessary.

> **Alice**: Regular expressions look like what a cat leaves behind after walking across the keyboard...
>
> **Bob**: `[0-9]+` is "one or more digits". Read it one character at a time and it's a perfectly sensible sentence.
>
> **Alice**: Then next time, read the one my cat wrote.
>
> **Bob**: ...Pretty sure that one matches nothing.


## Next

In the next section, 1.2, we use these regular expressions to write a lexer.

---

**Next:** [1.2 Intro to flex and lexer.l](02_flex.md)
