// expect: 54
// p - q for int * (element size 4, goes through idivq), for char * (element
// size 1, no division), and with a negative result.
// p - q = 5, e - s = 4, q - p = -5, so 5 * 10 + 4 - 5 + 5 = 54.
// (p - q) * 10 only works if p - q has type int, not pointer.
// (From PTR_ARITH_PLAN.md in commit ed821d1, where it was 06_ptr_diff.c.)
int main() {
    int a[10];
    char *s = "hello";
    int *p = a + 7;
    int *q = a + 2;
    char *e = s + 4;
    return (p - q) * 10 + (e - s) + (q - p) + 5;
}
