#include <cstdint>
#include <cstdio>

#include <gem5/m5ops.h>
#include <gem5/p06_regions.h>

int
main()
{
    uint64_t vetor[1024];

    for (uint64_t i = 0; i < 1024; i++) {
        vetor[i] = i;
    }

    std::printf("Endereco do vetor: %p\n", (void *)vetor);
    std::printf("Tamanho: %zu bytes\n", sizeof(vetor));

    m5_region(P06_REG_VETOR, reinterpret_cast<uint64_t>(vetor), sizeof(vetor));

    std::printf("Teste concluido!\n");
    return 0;
}
