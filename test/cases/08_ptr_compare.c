// expect: 31
// Pointer comparisons in 64 bits: p < end, p == q, p != 0, if (p), !p.
// Sum of a[0..4] = 1+2+3+4+5 = 15, plus 8 (p == q), 4 (p != 0), 2 (if (p)),
// 2 (!z where z == 0) = 31.
int sum(int *p, int *end) {
    int s = 0;
    while (p < end) {
        s = s + *p;
        p = p + 1;
    }
    return s;
}

int main() {
    int a[5];
    int i = 0;
    while (i < 5) {
        a[i] = i + 1;
        i = i + 1;
    }
    int r = sum(a, a + 5);
    int *p = a + 2;
    int *q = &a[2];
    int *z = 0;
    if (p == q) r = r + 8;
    if (p != 0) r = r + 4;
    if (p) r = r + 2;
    if (!z) r = r + 2;
    return r;
}
