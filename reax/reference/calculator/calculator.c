/* Reference used to verify reconstruction from compiled instructions. */
#include <stdint.h>

uint32_t calibrate(uint32_t raw) {
    return (raw * 3u + 7u) ^ 42u;
}

uint32_t mix(uint32_t first, uint32_t second) {
    return (first + 4u * second) & 255u;
}

uint32_t coarse(uint32_t raw) {
    return (raw - 9u) >> 3u;
}
