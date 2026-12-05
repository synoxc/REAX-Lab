#include <stdint.h>

#ifdef _WIN32
#define ABI
#else
#define ABI __attribute__((ms_abi))
#endif

ABI uint32_t blend(uint32_t first, uint32_t second) {
    return (first + 4u * second) ^ 42u;
}

ABI uint32_t step(uint32_t value) {
    return (value + 11u) >> 3u;
}

ABI uint32_t highest(uint32_t first, uint32_t second) {
    return first > second ? first : second;
}
