# 1.6 main.c, Makefile, and Putting the Whole Thing Together

![](../../images/play-ch01-06-paper-planes.png)

We now have `lexer.l`, `parser.y`, `ast.h/ast.c`, and `codegen.c/codegen.h`. What remains is the **entry point** (`main.c`) that connects them, and the build steps (`Makefile`).


## 1.6.1 Division of roles

![lexer → parser → AST → codegen and how main.c relates to them](../../images/diagrams/en/fig-1-15.svg)

`main.c` looks at the arguments, opens the file, calls `yyparse()`, and passes the resulting AST to `codegen()` ── it is in charge only of **the outer bridging**.


## 1.6.2 Reading main.c

```c
#include <stdio.h>
#include <string.h>
#include "ast.h"
#include "codegen.h"

extern int yyparse(void);
extern FILE *yyin;
extern Node *program;

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: tinyc [--dump-ast] <file>\n");
        return 1;
    }

    int dump_ast = 0;
    char *filename = argv[1];

    if (strcmp(argv[1], "--dump-ast") == 0) {
        dump_ast = 1;
        if (argc < 3) { fprintf(stderr, "usage: tinyc --dump-ast <file>\n"); return 1; }
        filename = argv[2];
    }

    yyin = fopen(filename, "r");
    if (!yyin) { perror(filename); return 1; }

    yyparse();
    fclose(yyin);

    if (dump_ast) {
        print_ast(program, 0);
    } else {
        codegen(program, stdout);
    }
    return 0;
}
```

Let's go through it step by step.

### `extern` declarations

```c
extern int yyparse(void);
extern FILE *yyin;
extern Node *program;
```

This is a declaration that "these are defined in another file".

- `yyparse()` is a function defined in `parser.tab.c`, which bison generated. Calling it starts parsing.
- `yyin` is a global variable defined in `lex.yy.c`, which flex generated. It is of type `FILE *`, and input is read from it.
- `program` is a global variable that **we** defined in `parser.y`. When parsing finishes, it holds the root node of the AST.

`extern` is a declaration saying "this will be pulled in from another object file at link time". There is no actual definition here.

### Argument handling

```c
if (argc < 2) {
    fprintf(stderr, "usage: tinyc [--dump-ast] <file>\n");
    return 1;
}

int dump_ast = 0;
char *filename = argv[1];

if (strcmp(argv[1], "--dump-ast") == 0) {
    dump_ast = 1;
    if (argc < 3) { fprintf(stderr, "usage: tinyc --dump-ast <file>\n"); return 1; }
    filename = argv[2];
}
```

It accepts two forms: `./tinyc file.c` or `./tinyc --dump-ast file.c`. At least one argument (the file name) is required. If `--dump-ast` is given, it sets a flag and takes the file name from the second argument.

### Opening the input file

```c
yyin = fopen(filename, "r");
if (!yyin) { perror(filename); return 1; }
```

Put the opened `FILE *` into `yyin`. With just this, flex reads its input from that file.

### Running the parse

```c
yyparse();
fclose(yyin);
```

When `yyparse()` is called, the following happens internally:

1. bison's loop starts
2. It calls flex's `yylex()` to take out one token
3. It tries the grammar rules, and when one matches, runs the action (making a node with `new_xxx`)
4. It repeats this until EOF
5. In the end, the AST is assembled in the global variable `program`

The return value of `yyparse()` is 0 on success and nonzero on failure. For now, if a syntax error occurs, `yyerror` does `exit(1)`, so we don't check the return value.

### Using the result

```c
if (dump_ast) {
    print_ast(program, 0);
} else {
    codegen(program, stdout);
}
return 0;
```

If `--dump-ast` was given, display the AST. Otherwise, output assembly to `stdout`. Because the assembly is written to `stdout`, the user redirects it, as in `./tinyc file.c > file.s`.


## 1.6.3 main.c hardly changes from here on

`main.c` **does not change in any essential way until Chapter 6**. That is because all it does is the outer arrangement: "argument handling → calling `yyparse` → outputting the AST".

The fleshing out happens in four files: `lexer.l` (new tokens), `parser.y` (new grammar rules), `ast.h/ast.c` (new node kinds), and `codegen.c` (new code-generation patterns). **We extend the compiler with these four files**.


## 1.6.4 Reading the Makefile

> For the Makefile explanation that follows, **getting the general feel is enough**. If you're not interested, you can move on to 1.6.6 Build & run. In practice, opportunities to write a Makefile from scratch aren't all that common these days. This book adopts `Makefile` because it is excellent teaching material for expressing dependencies concisely. So as not to stray too far from the main path (the insides of the compiler), it's fine to just look it over as "this is the mechanism that keeps the build running" and move on.

A `Makefile` is a build procedure that the `make` command reads. It describes what is needed to make what ── the dependencies.

```makefile
CC      = gcc
CFLAGS  = -Wall -g -Isrc -Ibuild
BUILD   = build

SRCS    = src/ast.c src/codegen.c src/main.c
OBJS    = $(BUILD)/ast.o $(BUILD)/codegen.o $(BUILD)/main.o \
          $(BUILD)/parser.tab.o $(BUILD)/lex.yy.o

tinyc: $(OBJS)
	$(CC) -o $@ $^

$(BUILD)/parser.tab.c $(BUILD)/parser.tab.h: src/parser.y | $(BUILD)
	bison -d -o $(BUILD)/parser.tab.c $<

$(BUILD)/lex.yy.c: src/lexer.l $(BUILD)/parser.tab.h | $(BUILD)
	flex -o $@ $<

$(BUILD)/lex.yy.o: $(BUILD)/lex.yy.c
	$(CC) $(CFLAGS) -Wno-unused-function -c -o $@ $<

$(BUILD)/parser.tab.o: $(BUILD)/parser.tab.c
	$(CC) $(CFLAGS) -c -o $@ $<

$(BUILD)/%.o: src/%.c | $(BUILD)
	$(CC) $(CFLAGS) -c -o $@ $<

$(BUILD):
	mkdir -p $(BUILD)

clean:
	rm -rf $(BUILD) tinyc

.PHONY: clean
```

The syntax of `make` is peculiar, but the idea is simple. Each rule is:

```
target: prerequisites
	command
```

It means "to make the target, these prerequisite files are needed. Once they are all there, run this command". The head of a command line must be a **tab character** (not spaces ── an easy trap to fall into).

### Variable definitions

```makefile
CC      = gcc
CFLAGS  = -Wall -g -Isrc -Ibuild
BUILD   = build

SRCS    = src/ast.c src/codegen.c src/main.c
OBJS    = $(BUILD)/ast.o $(BUILD)/codegen.o $(BUILD)/main.o \
          $(BUILD)/parser.tab.o $(BUILD)/lex.yy.o
```

- `CC` is the compiler.
- `CFLAGS` is the options used when compiling. `-Wall` turns on all warnings, `-g` includes debug information, and `-Isrc -Ibuild` adds `src/` and `build/` to the header search path.
- `BUILD` is where the build products go. The `build/` directory.
- `SRCS` is the list of hand-written C sources, and `OBJS` is the list of object files used in the final link.
- `\` continues the line.

### Linking tinyc itself

```makefile
tinyc: $(OBJS)
	$(CC) -o $@ $^
```

"To make `tinyc`, all of `$(OBJS)` are needed". The command is "`gcc -o tinyc <all .o files>`".

`$@` is the target name (here `tinyc`), and `$^` is all the prerequisites (here everything in `$(OBJS)`) ── these are `make`'s automatic variables.

### Generating the parser with bison

```makefile
$(BUILD)/parser.tab.c $(BUILD)/parser.tab.h: src/parser.y | $(BUILD)
	bison -d -o $(BUILD)/parser.tab.c $<
```

To make `build/parser.tab.c` and `build/parser.tab.h`, `src/parser.y` is needed. The command calls bison with `-d` (also generate the header) and `-o` (specify the output).

The `$(BUILD)` after `|` is an **order-only prerequisite**. It specifies "if the `build/` directory doesn't exist, make it, but don't use its timestamp when deciding whether to rebuild the target". Without this, bison would rerun every time the mtime of the `build/` directory changed, which is annoying.

`$<` is an automatic variable for "the first prerequisite" (here `src/parser.y`).

### Generating the lexer with flex

```makefile
$(BUILD)/lex.yy.c: src/lexer.l $(BUILD)/parser.tab.h | $(BUILD)
	flex -o $@ $<
```

To make `build/lex.yy.c`, `src/lexer.l` and `build/parser.tab.h` are needed. **parser.tab.h is required** because lexer.l does `#include "parser.tab.h"`. Unless bison runs first and the header exists, flex's output can't be compiled.

If you write the dependencies correctly, `make` keeps to this order automatically.

### Individual .o compile rules

```makefile
$(BUILD)/lex.yy.o: $(BUILD)/lex.yy.c
	$(CC) $(CFLAGS) -Wno-unused-function -c -o $@ $<

$(BUILD)/parser.tab.o: $(BUILD)/parser.tab.c
	$(CC) $(CFLAGS) -c -o $@ $<

$(BUILD)/%.o: src/%.c | $(BUILD)
	$(CC) $(CFLAGS) -c -o $@ $<
```

Three compile rules.

- `-Wno-unused-function` is added for `lex.yy.o`. The code flex generates has unused functions, which produce warnings, so we suppress them.
- `parser.tab.o` is compiled normally.
- `%` is a wildcard. It is a pattern rule: `build/foo.o` is made from `src/foo.c`. `ast.o`, `codegen.o` and `main.o` are handled by this.

### Directory creation and clean

```makefile
$(BUILD):
	mkdir -p $(BUILD)

clean:
	rm -rf $(BUILD) tinyc

.PHONY: clean
```

- A rule to make the `build/` directory.
- The `clean` target deletes all the build products.
- `.PHONY: clean` is a declaration that "even if a file called `clean` exists, ignore it and always run the command".


## 1.6.5 The build dependency graph

![The build dependency graph](../../images/diagrams/en/fig-1-16.svg)

`make` reads these dependencies and runs commands in order, starting from what is needed. If nothing has changed, steps are skipped.


## 1.6.6 Build & run

If you want to read along while actually running the commands on your machine, clone the repository first. The complete source for each chapter is under `steps/chNN/`, and the top-level `Makefile` builds the final form (Chapter 7).

```bash
$ git clone https://github.com/t-ishii66/tiny-c.git
$ cd tiny-c
$ cd steps/ch01     # the source for this chapter
```

What you need: `gcc`, `flex`, `bison`, `make`. In later chapters you use this clone as is, and just `cd` while changing the `NN` in `steps/chNN`.

Once all the files are in place, you can build.

```bash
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

`tinyc` is ready. Let's run it.

```bash
$ echo 'int main() { return 42; }' > test.c

$ ./tinyc --dump-ast test.c
FUNC_DEF main
  BLOCK
    RETURN
      INT_LIT 42

$ ./tinyc test.c
  .text
  .globl main
main:
  pushq %rbp
  movq %rsp, %rbp
  movl $42, %eax
  leave
  ret

$ ./tinyc test.c > test.s
$ gcc -o test test.s
$ ./test
$ echo $?
42
```

**It works**. The compiler produced an executable.

> **Alice**: I did `echo $?` and got 42 back! And it can't even add!
>
> **Bob**: It can't do anything except return 42. But it reads source code, turns it into a tree, and outputs assembly. It's got the whole essence of a compiler.
>
> **Alice**: Amazing! Okay, so I've got compilers figured out now. Let's go play!
>
> **Bob**: Nope. We've only just started.
>
> **Alice**: Ugh.

(Note: run it in an x86-64 Linux environment. On Mac or Windows the compiler itself runs, but assembling & running the output assembly needs a separate environment.)


## 1.6.7 Looking back

What the compiler we built in Chapter 1 **can do**:

- Parse the function definition `int main() { ... }`
- Handle the `return` statement
- Set an integer literal into `%eax` and return from the function
- Display the AST with `--dump-ast`

**What it can't do**: arithmetic, variables, `if`/`while`, arguments and multiple functions, strings, arrays, pointers, calling external functions ── added one by one from Chapter 2 on.

File list:

| File | Role |
|---------|------|
| `ast.h` | Node type definitions |
| `ast.c` | Node creation and debug output |
| `lexer.l` | Breaks the string into tokens |
| `parser.y` | Assembles the AST from tokens |
| `codegen.h` | The interface for code generation |
| `codegen.c` | Outputs assembly from the AST |
| `main.c` | Connects everything |
| `Makefile` | Build steps |

From Chapter 2 on, all we do is add the flesh of lexer / parser / AST / codegen onto this skeleton.


## Next

In the next chapter, we make it handle arithmetic expressions like `return 2 + 3 * 4;`. The main topics are how to express precedence in the grammar, and how to manage multiple intermediate values.

---

**Next:** [Chapter 2 — Building a Calculator](../ch02/00_overview.md)
