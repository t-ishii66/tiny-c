// error: no member y in struct P
struct P { int x; };
int main() { struct P a; return a.y; }
