// output: box 12
struct Point { int x; int y; };
struct Rect { struct Point lt; struct Point rb; char *name; };

struct Rect r;

int area(struct Rect *p) {
    return (p->rb.x - p->lt.x) * (p->rb.y - p->lt.y);
}

int main() {
    r.lt.x = 1; r.lt.y = 2;
    r.rb.x = 4; r.rb.y = 6;
    r.name = "box";
    printf("%s %d\n", r.name, area(&r));
    return 0;
}
