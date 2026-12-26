# 2.1 The Grammar Decides Precedence

![](../../images/play-ch02-01-kite.png)

Whether `2 + 3 * 4` becomes `14` or `20` is decided by how the grammar is written.

## 2.1.1 The problem with the naive way of writing it

First, let's see "what happens if we write it naively". Suppose we wrote this in bison.

```yacc
expr
    : INT_LIT
    | expr '+' expr
    | expr '-' expr
    | expr '*' expr
    | expr '/' expr
    ;
```

"An expression is an integer, or expressions connected by an operator" ── it's intuitive. But this is **ambiguous**.

For the input `2 + 3 * 4`, bison can come up with two interpretations.

![Two interpretations of 2 + 3 * 4](../../images/diagrams/en/fig-2-1.svg)

Interpretation A gives `2 + 12 = 14`, and interpretation B gives `5 * 4 = 20`. bison decides "both are grammatically correct" and reports a conflict (shift/reduce conflict). Our intention (interpretation A) doesn't get across.

Let's briefly get a handle on what "shift" and "reduce" refer to here. bison builds the syntax tree while reading the input little by little from the left. It has on hand "the sequence of symbols read so far", and each time a new symbol comes, it chooses one of the following:

- **shift**: read one more symbol and append it to the end of the sequence on hand (**continue building the right-hand side**).
- **reduce**: when the end of the sequence on hand matches the right-hand side of a grammar rule, gather that part up and replace it with the single left-hand-side symbol. For example, with the rule `expr : expr '+' expr`, it **folds** the **sequence of three on the right-hand side**, `expr '+' expr`, into **the one `expr` on the left-hand side**.

With an ambiguous grammar, situations arise where "should it read ahead (shift), or gather up the sequence it has now (reduce)?" is not uniquely decided. This is what a **shift/reduce conflict** really is. While reading `2 + 3 * 4`, the moment it sees `*`, bison has nothing to go on in deciding "should it gather the `2 + 3` on hand into `expr` right away (reduce), or take in `*` first (shift), make `3 * 4`, and then add?".

There are two ways to resolve it:

1. Specify precedence and associativity with bison's `%left` declarations (easy, but it doesn't show in the structure of the grammar).
2. **Express precedence with the hierarchy of the grammar itself**.

In this chapter we choose (2). Read the grammar and the precedence is visible as is. It's the traditional way of writing BNF.

## 2.1.2 A layered grammar

We turn the hierarchy of precedence directly into the hierarchy of the grammar.

```yacc
expr     : add_expr ;

add_expr : mul_expr
         | add_expr '+' mul_expr
         | add_expr '-' mul_expr
         ;

mul_expr : unary
         | mul_expr '*' unary
         | mul_expr '/' unary
         | mul_expr '%' unary
         ;

unary    : primary
         | '-' unary
         ;

primary  : INT_LIT
         | '(' expr ')'
         ;
```

This five-layer grammar represents the precedence table **as is**.

| Layer | Operators included | Precedence |
|------|--------------|---------|
| `primary` | (literals and parentheses) | (leaves) |
| `unary` | `-` (unary) | High |
| `mul_expr` | `* / %` | Middle |
| `add_expr` | `+ -` | Low |
| `expr` | (same as `add_expr`) | (entry point) |

**The closer a layer is to `primary`, the more tightly it binds** ── because it gets grouped first, on the inside.

Let's think about it with a concrete example. We break the input `-2 + 3 * 4` down by which layer of the grammar takes charge of which part.

```
input:  -2  +  3 * 4

  (-2) + 3 * 4         ← first the unary layer picks up "-2" as a chunk
  unary + (3 * 4)      ← next the mul_expr layer picks up "3 * 4" (in the form mul_expr(3) '*' unary(4))
  add_expr + mul_expr  ← finally the unary on the left is lifted up to add_expr, and it fits the add_expr '+' mul_expr rule
```

This shows where in the input the part each layer takes charge of corresponds. The `-2` part is unary minus, so it stops at `unary`; the `3 * 4` part is multiplication, so it stops at `mul_expr`; the whole is addition, so it goes up to `add_expr`.

In this way, precedence is expressed by a division of territory: **"strong operators (`*` and so on) form chunks in the inner layers, and weak operators (`+` and so on) form chunks in the outer layers"**.

> **Alice**: So where do you hand bison the precedence table?
>
> **Bob**: There is no table. The grammar is written so that `*` gets grouped first, so `*` ends up lower in the tree. Calculation starts from the bottom of the tree.
>
> **Alice**: So the ones at the bottom get put to work first. Like you, Bob. You're always the first one moving.
>
> **Bob**: ......

## 2.1.3 Associativity is decided by the grammar too

Is `10 - 3 - 2` `(10 - 3) - 2 = 5`, or `10 - (3 - 2) = 9`? In the C standard, it's the former (left-associative). This can also be expressed with the grammar.

Let's look at the `add_expr` rule again.

```yacc
add_expr : mul_expr
         | add_expr '+' mul_expr
         | add_expr '-' mul_expr
         ;
```

The second and third rules. **The left side is `add_expr` and the right side is `mul_expr`**. This is how left associativity is expressed.

Let's apply it to `10 - 3 - 2`.

![The left-associative tree for 10 - 3 - 2](../../images/diagrams/en/fig-2-2.svg)

"There is another level of `add_expr` on the left side of `add_expr`" ── this makes it left-associative. The recursion extends to the left.

If you wanted to make it right-associative instead, you'd just flip the rule and write `add_expr : mul_expr | mul_expr '+' add_expr`. Then `add_expr` extends to the right side, and it becomes `10 - (3 - 2)`. One choice in how the grammar is written decides even the associativity.

In C, addition/subtraction and multiplication/division are left-associative, so our grammar is too.

## 2.1.4 Unary minus

Let's look at the `unary` layer again.

```yacc
unary    : primary
         | '-' unary
         ;
```

"A `unary` is either a `primary` alone, or `-` followed by another level of `unary`". This also handles sequences like `--5` (nobody actually writes it, but it is grammatically possible).

When a parenthesized expression comes after it, as in `-(2 + 3)`, it is interpreted along the path `unary → primary → '(' expr ')'`. Since `primary` accepts `'(' expr ')'`, the contents of the parentheses can go back to a full expression again. This also naturally expresses overriding precedence with parentheses.

## 2.1.5 The actual shape of the AST

The hierarchy of the grammar is reflected in the shape of the AST.

| Input | AST |
|------|-----|
| `2 + 3 * 4` | <pre>BINARY +<br>├─ INT_LIT 2<br>└─ BINARY *<br>   ├─ INT_LIT 3<br>   └─ INT_LIT 4</pre> |
| `(2 + 3) * 4` | <pre>BINARY *<br>├─ BINARY +<br>│  ├─ INT_LIT 2<br>│  └─ INT_LIT 3<br>└─ INT_LIT 4</pre> |
| `-(2 + 3)` | <pre>UNARY -<br>└─ BINARY +<br>   ├─ INT_LIT 2<br>   └─ INT_LIT 3</pre> |

Two points:

- **Parentheses don't remain in the AST**. Parentheses are symbols for making the grammar unambiguous, and their job ends once the tree is assembled. In the tree, "what is calculated first" sits close to the leaves.
- `UNARY` has one child, and `BINARY` has two children, left and right. As AST node types they are different things (`ast.h` defines `NODE_UNARY` and `NODE_BINARY`).

## 2.1.6 The action part of parser.y

When you write an action in `{ ... }` on the right side of a grammar rule, bison runs it when it reduces by that rule. We assemble the AST inside the actions.

```yacc
add_expr
    : mul_expr                  { $$ = $1; }
    | add_expr '+' mul_expr     { $$ = new_binary('+', $1, $3); }
    | add_expr '-' mul_expr     { $$ = new_binary('-', $1, $3); }
    ;
```

- `$1`, `$2`, `$3` are the values held by each symbol on the right-hand side of the rule (those whose types were declared with `%type`).
- `$$` is the value given to the left-hand side of the rule (the chunk made by this rule).
- The rule with `mul_expr` alone just "passes the right-hand side's value as is to the left-hand side" (`$$ = $1`).
- The rules with operators make an AST node with `new_binary`.

`new_binary('+', $1, $3)` is the constructor defined in ast.c. The first argument is the operator character, the second is the left child, and the third is the right child (`$2` is `'+'` itself, so it isn't needed).

The `'-' unary` rule of `unary` is the same, calling `new_unary('-', $2)`.

The `'(' expr ')'` rule of `primary` only needs `$$ = $2`. "Pass the contents of the parentheses (`expr`, that is, `$2`) as is to the outside". With this, the parentheses vanish and don't remain in the AST.

## Next

In the next section, 2.2, we look at the side that generates assembly from the AST. Calculating complex expressions using only the register `%eax` ── this is where the stack comes in.

---

**Next:** [2.2 Managing Intermediate Values with the Stack](02_codegen.md)
