// error: pointer arithmetic is not supported
// until: 7
// (Chapter 8 implements pointer arithmetic, so this case is for chapters 6-7.)
int main() {
    int a[3];
    int *p = a;
    a[1] = 7;
    return *(p + 1);
}
