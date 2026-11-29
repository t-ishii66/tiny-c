// error: struct A is not defined yet
struct B { struct A a; int x; };
struct A { struct B b; };

int main() {
    struct B s;
    s.x = 1;
    return s.x;
}
