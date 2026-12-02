// expect: 42
// Struct locals in sibling blocks share stack slots (ch07 block scope), and
// pointer arithmetic survives the ch07 AST optimizer: p + (1 + 1) folds to
// p + 2, and p + 0 simplifies to p.
struct P { int x; int y; };

int main() {
    int r = 0;
    { struct P a; a.x = 10; a.y = 20; r = r + a.x + a.y; }
    { struct P b; b.x = 3; b.y = 4; r = r + b.x * b.y; }
    struct P arr[3];
    struct P *p = &arr[0];
    arr[2].x = 5;
    (p + (1 + 1))->x = (p + (1 + 1))->x + 1;
    (p + 0)->y = 7;
    return r + arr[2].x - 6 + arr[0].y - 7;
}
