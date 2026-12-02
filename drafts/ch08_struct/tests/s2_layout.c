// expect: 107
struct S { char c; int n; char *s; };

int main() {
    struct S a[2];
    a[1].c = 'A';
    a[1].n = 7;
    a[1].s = "hi";
    struct S *p = &a[1];
    return (p - a) * 100 + p->n + p->s[1] - 'i' + (a + 1)->c - 'A';
}
