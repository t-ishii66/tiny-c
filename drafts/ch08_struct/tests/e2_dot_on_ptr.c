// error: is not a struct
struct P { int x; };
int main() { struct P a; struct P *p = &a; return p.x; }
