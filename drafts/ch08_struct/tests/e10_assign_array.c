// error: array cannot be assigned
struct Buf { int len; char name[8]; };

int main() {
    struct Buf b;
    b.name = "hello";
    return 0;
}
