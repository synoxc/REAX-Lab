/* Integer period normalization reference. */
#include <stdio.h>

static int normalize_phase(int phase) {
    int value = phase % 360;
    return value < 0 ? value + 360 : value;
}

int main(void) {
    printf("%d\n", normalize_phase(-90));
    return 0;
}
