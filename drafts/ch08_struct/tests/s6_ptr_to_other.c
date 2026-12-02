// expect: 9
struct B { int w; int z; };
struct A { int v; struct B *b; };

int main() {
    struct B arr[2];
    struct A x;
    x.b = &arr[0];
    arr[1].w = 9;
    return (x.b + 1)->w;
}
