// expect: 6
struct Node { int val; struct Node *next; };

int sum(struct Node *p) {
    int s = 0;
    while (p != 0) {
        s = s + p->val;
        p = p->next;
    }
    return s;
}

int main() {
    struct Node n[3];
    n[0].val = 1; n[0].next = &n[1];
    n[1].val = 2; n[1].next = &n[2];
    n[2].val = 3; n[2].next = 0;
    return sum(&n[0]);
}
