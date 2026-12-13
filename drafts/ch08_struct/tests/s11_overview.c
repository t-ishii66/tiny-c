// output: largest: r[2], area 9
// expect: 0
// The chapter 8 cover program: every piece introduced in the chapter used
// in one meaningful program (struct definition, array of structs as a member,
// self pointer, global array of structs, ., ->, pointer + int,
// pointer - pointer, pointer comparison).
struct Point { int x; int y; };
struct Rect { char c; struct Point pt[2]; struct Rect *next_node; };   // pt[0]: top-left, pt[1]: bottom-right; c is unused here

struct Rect r[3];

int area(struct Rect *p) {
    return (p->pt[1].x - p->pt[0].x) * (p->pt[1].y - p->pt[0].y);
}

int main() {
    r[0].pt[1].x = 2; r[0].pt[1].y = 3;   // 2 x 3
    r[1].pt[1].x = 4; r[1].pt[1].y = 1;   // 4 x 1
    r[2].pt[1].x = 3; r[2].pt[1].y = 3;   // 3 x 3
    r[0].next_node = r + 1;
    r[1].next_node = r + 2;
    struct Rect *p = r;
    struct Rect *big = r;
    while (p != 0) {
        if (area(p) > area(big)) big = p;
        p = p->next_node;
    }
    printf("largest: r[%d], area %d\n", big - r, area(big));
    return 0;
}
