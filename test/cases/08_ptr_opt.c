// expect: 42
// Pointer arithmetic together with chapter 7: p + (1 + 1) is folded to
// p + 2 before scaling, and p + 0 is simplified to p (with --no-opt it
// goes through gen_ptr_arith and adds 0). a[2] = 40, a[0] = 2.
int main() {
    int a[3];
    int *p = a;
    *(p + (1 + 1)) = 40;
    *(p + 0) = 2;
    return a[2] + a[0];
}
