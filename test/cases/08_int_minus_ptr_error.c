// error: unsupported pointer arithmetic
// i - p: an integer minus a pointer has no meaning.
int main() {
    int a[3];
    int *p = a + 2;
    return *(2 - p);
}
