// error: pointer types differ in p - q
// p - q needs both sides to have the same element size.
int main() {
    int a[3];
    char *s = "abc";
    int *p = a;
    return p - s;
}
