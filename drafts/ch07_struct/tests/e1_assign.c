// error: struct value is not supported
struct P { int x; };
int main() { struct P a; struct P b; a = b; return 0; }
