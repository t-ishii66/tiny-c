// error: unsupported pointer arithmetic
// p + q: adding two addresses points nowhere.
int main() {
    int a[3];
    int *p = a;
    int *q = a + 1;
    return *(p + q);
}
