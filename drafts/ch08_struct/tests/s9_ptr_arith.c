// expect: 73
// p + i, i + p, p - i, and char * (element size 1, no scaling) in one case.
// *(s + 1) = 'b' = 98, *(q - 1) = a[1] = 5, a[2] = 30, so 98 + 5 - 30 = 73.
// (From PTR_ARITH_PLAN.md in commit ed821d1, where it was 06_ptr_arith.c.)
int main() {
    char *s = "abc";
    int a[3];
    int *q = a + 2;
    *(1 + a) = 5;
    *q = 30;
    return *(s + 1) + *(q - 1) - a[2];
}
