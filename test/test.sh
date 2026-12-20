#!/usr/bin/env bash
# Test runner for tiny-c.
#
# For each test/cases/*.c file:
#   1. Compile with ./tinyc to .s
#   2. If host can run x86-64 Linux binaries, assemble with gcc and execute
#   3. Compare exit code against `// expect: N` and stdout against `// output: TEXT`
#
# A case with `// error: MESSAGE` must instead fail to compile, printing MESSAGE.
#
# Cases are run up to chapter $CHAPTER (default 7, the top-level tinyc):
# NN_*.c with NN > CHAPTER is skipped, and so is a case marked `// until: N`
# when CHAPTER > N. Chapter 8 runs with TINYC=steps/ch08/tinyc CHAPTER=8
# (see `make test-ch08`).
#
# On non-x86-Linux hosts the run step is skipped (asm-only check still happens).

set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TINYC="${TINYC:-$ROOT/tinyc}"
CHAPTER="${CHAPTER:-7}"
CASES="$ROOT/test/cases"
TMP="$ROOT/build/test"
mkdir -p "$TMP"

if [ ! -x "$TINYC" ]; then
    echo "tinyc not found. Run 'make' first." >&2
    exit 1
fi

# Detect whether we can assemble + run the generated x86-64 Linux asm.
CAN_RUN=0
if [ "$(uname -s)" = "Linux" ] && [ "$(uname -m)" = "x86_64" ]; then
    CAN_RUN=1
fi

pass=0
fail=0
skip=0
fails=()

for src in "$CASES"/*.c; do
    name="$(basename "$src" .c)"
    [ "$((10#${name%%_*}))" -gt "$CHAPTER" ] && continue
    asm="$TMP/$name.s"
    bin="$TMP/$name"

    expect_code=""
    expect_out=""
    expect_err=""
    until_ch=""
    while IFS= read -r line; do
        case "$line" in
            "// expect: "*) expect_code="${line#// expect: }" ;;
            "// output: "*) expect_out="${line#// output: }" ;;
            "// error: "*)  expect_err="${line#// error: }" ;;
            "// until: "*)  until_ch="${line#// until: }" ;;
        esac
    done < "$src"
    [ -n "$until_ch" ] && [ "$CHAPTER" -gt "$until_ch" ] && continue

    # Error case: tinyc must fail and print the expected message.
    if [ -n "$expect_err" ]; then
        if "$TINYC" "$src" > /dev/null 2> "$TMP/$name.err"; then
            printf "FAIL %-24s (tinyc should have failed)\n" "$name"
            fail=$((fail+1))
            fails+=("$name")
        elif grep -qF -- "$expect_err" "$TMP/$name.err"; then
            printf "PASS %-24s (error as expected)\n" "$name"
            pass=$((pass+1))
        else
            printf "FAIL %-24s (wrong error: %s)\n" "$name" "$(cat "$TMP/$name.err")"
            fail=$((fail+1))
            fails+=("$name")
        fi
        continue
    fi

    # Step 1: compile to asm. tinyc must succeed.
    if ! "$TINYC" "$src" > "$asm" 2> "$TMP/$name.err"; then
        printf "FAIL %-24s (tinyc failed)\n" "$name"
        cat "$TMP/$name.err" | sed 's/^/    /'
        fail=$((fail+1))
        fails+=("$name")
        continue
    fi

    if [ "$CAN_RUN" -eq 0 ]; then
        printf "SKIP %-24s (asm OK; cannot run on $(uname -s)/$(uname -m))\n" "$name"
        skip=$((skip+1))
        continue
    fi

    # Step 2: assemble + link.
    if ! gcc -no-pie -o "$bin" "$asm" 2> "$TMP/$name.lnk"; then
        printf "FAIL %-24s (gcc link failed)\n" "$name"
        cat "$TMP/$name.lnk" | sed 's/^/    /'
        fail=$((fail+1))
        fails+=("$name")
        continue
    fi

    # Step 3: run.
    actual_out="$("$bin")"
    actual_code=$?

    ok=1
    if [ -n "$expect_code" ] && [ "$actual_code" != "$expect_code" ]; then
        ok=0
        msg="exit $actual_code (want $expect_code)"
    fi
    if [ -n "$expect_out" ] && [ "$actual_out" != "$expect_out" ]; then
        ok=0
        msg="${msg:+$msg, }stdout '$actual_out' (want '$expect_out')"
    fi

    if [ "$ok" -eq 1 ]; then
        printf "PASS %-24s\n" "$name"
        pass=$((pass+1))
    else
        printf "FAIL %-24s %s\n" "$name" "$msg"
        fail=$((fail+1))
        fails+=("$name")
    fi
done

echo
echo "----------------------------------------"
echo "PASS: $pass  FAIL: $fail  SKIP: $skip"
if [ "$fail" -gt 0 ]; then
    echo "Failures: ${fails[*]}"
    exit 1
fi
