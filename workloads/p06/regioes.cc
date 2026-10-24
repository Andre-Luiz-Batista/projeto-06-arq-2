#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <thread>

#include <gem5/m5ops.h>
#include <gem5/p06_regions.h>

namespace
{

alignas(4096) volatile uint64_t vetor[1024];
alignas(4096) volatile uint64_t nao_declarado[1024];

struct alignas(4096) Contador
{
    std::atomic<uint64_t> valor{0};
};

struct alignas(4096) Sincronizacao
{
    std::atomic<unsigned> vez{0};
    std::atomic<bool> pronta{false};
    std::atomic<bool> iniciar{false};
    std::atomic<bool> terminou{false};
};

Contador contador;
Sincronizacao sinc;

} // namespace

int
main(int argc, char **argv)
{
    constexpr uint64_t repeticoes = 1000;

    for (uint64_t i = 0; i < 1024; ++i) {
        vetor[i] = i;
    }

    auto alternar = [&](unsigned t) {
        for (uint64_t i = 0; i < repeticoes; ++i) {
            while (sinc.vez.load(std::memory_order_acquire) != t) {}
            contador.valor.fetch_add(1, std::memory_order_relaxed);
            sinc.vez.store(1 - t, std::memory_order_release);
        }
    };

    const int modo = argc > 1 ? std::atoi(argv[1]) : 4;

    if (modo >= 1 && modo <= 3) {
        for (uint64_t i = 0; i < 1024; ++i) {
            nao_declarado[i] = 0;
        }

        m5_region(P06_REG_VETOR, reinterpret_cast<uint64_t>(vetor),
                  sizeof(vetor));
        m5_region(P06_REG_CONTADOR, reinterpret_cast<uint64_t>(&contador),
                  sizeof(contador));

        uint64_t soma = 0;
        m5_reset_stats(0, 0);

        if (modo == 1) {
            for (uint64_t i = 0; i < 1024; ++i) {
                soma += vetor[i];
            }
        } else if (modo == 2) {
            for (uint64_t i = 0; i < repeticoes; ++i) {
                contador.valor.fetch_add(1, std::memory_order_relaxed);
            }
        } else {
            for (uint64_t i = 0; i < 1024; ++i) {
                nao_declarado[i] = i;
                soma += nao_declarado[i];
            }
        }

        m5_dump_stats(0, 0);

        const uint64_t obtido = contador.valor.load();
        const bool correto = modo == 2 ? obtido == repeticoes : soma == 523776;
        const char *nome = modo == 1   ? "leitura"
                           : modo == 2 ? "atomicos"
                                       : "outros";

        std::printf("modo=%s contador=%llu soma=%llu %s\n", nome,
                    static_cast<unsigned long long>(obtido),
                    static_cast<unsigned long long>(soma),
                    correto ? "OK" : "ERRO");
        return correto ? 0 : 1;
    }

    std::thread auxiliar([&] {
        sinc.pronta.store(true, std::memory_order_release);

        while (!sinc.iniciar.load(std::memory_order_acquire)) {}

        alternar(1);
        sinc.terminou.store(true, std::memory_order_release);
    });

    while (!sinc.pronta.load(std::memory_order_acquire)) {}

    m5_region(P06_REG_VETOR, reinterpret_cast<uint64_t>(vetor), sizeof(vetor));
    m5_region(P06_REG_CONTADOR, reinterpret_cast<uint64_t>(&contador),
              sizeof(contador));
    m5_region(P06_REG_SINC, reinterpret_cast<uint64_t>(&sinc), sizeof(sinc));

    m5_reset_stats(0, 0);

    uint64_t soma = 0;
    for (uint64_t i = 0; i < 1024; ++i) {
        soma += vetor[i];
    }

    sinc.iniciar.store(true, std::memory_order_release);
    alternar(0);

    while (!sinc.terminou.load(std::memory_order_acquire)) {}

    m5_dump_stats(0, 0);
    auxiliar.join();

    const uint64_t obtido = contador.valor.load();
    const bool correto = obtido == 2 * repeticoes && soma == 523776;

    std::printf("modo=alternancia contador=%llu soma=%llu %s\n",
                static_cast<unsigned long long>(obtido),
                static_cast<unsigned long long>(soma),
                correto ? "OK" : "ERRO");

    return correto ? 0 : 1;
}
