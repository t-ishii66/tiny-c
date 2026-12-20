// output: sum 15, a[0] 5, length 5
// walk.c in section 8.3.2: every part of the chapter in one program.
int sum(int *p, int *end) {
    int s = 0;
    while (p < end) {
        s = s + *p;
        p = p + 1;
    }
    return s;
}

int length(char *s) {
    char *p = s;
    while (*p) {
        p = p + 1;
    }
    return p - s;
}

void reverse(int *lo, int *hi) {
    while (lo < hi) {
        int t = *lo;
        *lo = *hi;
        *hi = t;
        lo = lo + 1;
        hi = hi - 1;
    }
}

int main() {
    int a[5];
    int *p = a;
    int i = 0;
    while (i < 5) {
        *(p + i) = i + 1;
        i = i + 1;
    }
    reverse(a, a + 4);
    printf("sum %d, a[0] %d, length %d\n", sum(a, a + 5), a[0], length("hello"));
    return 0;
}
