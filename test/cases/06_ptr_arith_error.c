// error: pointer arithmetic is not supported
int main() {
    int a[3];
    int *p = a;
    a[1] = 7;
    return *(p + 1);
}
