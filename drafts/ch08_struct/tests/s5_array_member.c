// output: hi 60 16 24
struct Buf { char tag; int vals[3]; char name[5]; };

int sum(struct Buf *p) {
    int s = 0;
    int i = 0;
    while (i < 3) {
        s = s + p->vals[i];
        i = i + 1;
    }
    return s;
}

int main() {
    struct Buf a[2];
    a[1].vals[0] = 10;
    a[1].vals[1] = 20;
    *(a[1].vals + 2) = 30;
    a[1].name[0] = 'h';
    a[1].name[1] = 'i';
    a[1].name[2] = 0;
    printf("%s %d %d %d\n", a[1].name, sum(&a[1]), a[1].name - &a[1].tag, &a[1].tag - &a[0].tag);
    return 0;
}
