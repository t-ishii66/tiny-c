// expect: 17
// Forms that need no extra code once [], . and -> follow a primary: a[i].x, (*p).x,
// p->x->y, (p + i)->x, and &s.x.
struct Point { int x; int y; };
struct Node { int val; struct Node *next_node; };

int main() {
    struct Node n[3];
    n[0].val = 1; n[0].next_node = &n[1];
    n[1].val = 2; n[1].next_node = &n[2];
    n[2].val = 3; n[2].next_node = 0;
    struct Node *p = &n[0];
    struct Point s;
    s.x = 10;
    int *q = &s.x;
    return p->val + p->next_node->val + (*p).val + (n + 2)->val + *q;
}
