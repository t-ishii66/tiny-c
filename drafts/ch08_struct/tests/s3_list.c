// expect: 6
struct Node { int val; struct Node *next_node; };

int sum(struct Node *p) {
    int s = 0;
    while (p != 0) {
        s = s + p->val;
        p = p->next_node;
    }
    return s;
}

int main() {
    struct Node n[3];
    n[0].val = 1; n[0].next_node = &n[1];
    n[1].val = 2; n[1].next_node = &n[2];
    n[2].val = 3; n[2].next_node = 0;
    return sum(&n[0]);
}
