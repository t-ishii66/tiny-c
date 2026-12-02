// error: struct Q is not defined yet
int main() {
    struct Q q;
    q.x = 1;
    return q.x;
}

struct Q { int x; };
