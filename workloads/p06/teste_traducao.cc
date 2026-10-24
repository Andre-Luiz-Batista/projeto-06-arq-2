#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <gem5/m5ops.h>
#include <gem5/p06_regions.h>

int
main(int argc, char **argv)
{
    if (argc < 2 ||
        (std::strcmp(argv[1], "1") != 0 && std::strcmp(argv[1], "2") != 0)) {
        return 1;
    }

    const bool inicializar = std::strcmp(argv[1], "2") == 0;
    constexpr size_t tamanho = 64 * 1024;
    void *memoria = std::aligned_alloc(4096, tamanho);

    if (memoria == nullptr) {
        return 1;
    }

    volatile uint64_t *vetor = static_cast<volatile uint64_t *>(memoria);

    if (inicializar) {
        for (size_t i = 0; i < tamanho / sizeof(uint64_t); ++i) {
            vetor[i] = i;
        }
    }

    m5_region(P06_REG_VETOR, reinterpret_cast<uint64_t>(memoria), tamanho);
    m5_dump_stats(0, 0);

    std::printf("modo=traducao inicializado=%u tamanho=%zu\n",
                unsigned(inicializar), tamanho);

    std::free(memoria);
    return 0;
}
