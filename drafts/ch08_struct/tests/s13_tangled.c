// expect: 42
// A tangled member access: . and [] add to the address, each -> and the
// final value add one load. Same shape as the example in section 8.2.6.
struct Q { int q; };
struct A { int pad; struct Q *a; };
struct P { int tag; struct A s[4]; };

int get(struct P *p) {
    return p->s[3].a->q;
}

int main() {
    struct Q target;
    struct P obj;
    target.q = 42;
    obj.s[3].a = &target;
    return get(&obj);
}
