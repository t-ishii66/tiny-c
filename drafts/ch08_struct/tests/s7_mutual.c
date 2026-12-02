// expect: 9
struct A { int v; struct B *b; };   // B is defined below
struct B { int w; struct A *a; };

int main() {
    struct B arr[2];
    struct A x;
    x.v = 4;
    x.b = &arr[0];
    arr[1].w = 5;
    arr[1].a = &x;
    return (x.b + 1)->w + (x.b + 1)->a->v;
}
