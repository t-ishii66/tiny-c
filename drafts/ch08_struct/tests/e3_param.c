// error: struct parameter is not supported
struct P { int x; };
int f(struct P a) { return 0; }
int main() { return 0; }
