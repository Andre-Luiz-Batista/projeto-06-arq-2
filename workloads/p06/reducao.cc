#include <cstdlib>
#include <limits>
#include <memory>
#include <stdexcept>
#include <thread>
#include <vector>

#include "reducao.h"

uint64_t
f(uint64_t valor, uint64_t indice, const Config &c)
{
    constexpr uint64_t K = 8;
    const uint64_t repeticoes =
        c.custo == Custo::Uniforme ? 1 : 1 + (K - 1) * indice / c.n;

    for (uint64_t r = 0; r < repeticoes; ++r) {
        valor ^= valor >> 23;
        valor *= 0x2127599bf4325c37ULL;
        valor ^= valor >> 47;
    }

    return valor;
}

uint64_t
reduz_seq(const uint64_t *v, const Config &c)
{
    uint64_t soma = 0;

    for (uint64_t i = 0; i < c.n; ++i) {
        soma += f(v[i], i, c);
    }

    return soma;
}

namespace
{

class alignas(4096) Barreira
{
  private:
    const unsigned participantes;
    std::atomic<unsigned> restantes;
    std::atomic<bool> sentido;

  public:
    explicit Barreira(unsigned threads)
        : participantes(threads), restantes(threads), sentido(false)
    {
    }

    void
    esperar(bool &sentido_local)
    {
        sentido_local = !sentido_local;

        if (restantes.fetch_sub(1, std::memory_order_acq_rel) == 1) {
            restantes.store(participantes, std::memory_order_relaxed);
            sentido.store(sentido_local, std::memory_order_release);
        } else {
            while (sentido.load(std::memory_order_acquire) != sentido_local) {
            }
        }
    }
};

}

namespace
{

void
corpo(unsigned t, const uint64_t *v, const Config &c,
      uint64_t M, uint64_t *parciais, uint64_t passo,
      std::atomic<uint64_t> &contador, Barreira &barreira)
{
    bool sentido_local = false;

    const uint64_t atraso =
        ((c.semente ^ (uint64_t(t) + 1)) * 1103515245ULL + 12345) % 64;

    for (volatile uint64_t espera = 0; espera < atraso; ++espera) {
    }

    barreira.esperar(sentido_local);

    for (uint64_t b = t; b < M; b += c.threads) {
        const uint64_t inicio = b * c.bloco;
        const uint64_t quantidade =
            c.n - inicio < c.bloco ? c.n - inicio : c.bloco;
        const uint64_t fim = inicio + quantidade;
        uint64_t soma = 0;

        for (uint64_t i = inicio; i < fim; ++i) {
            soma += f(v[i], i, c);
        }

        if (c.metodo == Metodo::Arvore) {
            parciais[b * passo] = soma;
        } else {
            contador.fetch_add(soma, std::memory_order_relaxed);
        }
    }

    if (c.metodo == Metodo::Arvore) {
        barreira.esperar(sentido_local);

        for (uint64_t d = 1; d < M;) {
            const uint64_t pares = (M - 1) / d / 2 + (M > d);

            for (uint64_t k = t; k < pares; k += c.threads) {
                const uint64_t i = 2 * d * k;

                if (i < M && d < M - i) {
                    parciais[i * passo] += parciais[(i + d) * passo];
                }
            }

            barreira.esperar(sentido_local);

            if (d > M / 2) {
                break;
            }
            d *= 2;
        }
    }
}

}

namespace
{

struct alignas(4096) Contador
{
    std::atomic<uint64_t> valor{0};
};

struct alignas(4096) Sincronizacao
{
    Barreira barreira;
    std::atomic<bool> iniciar{false};
    std::atomic<bool> cancelar{false};
    std::atomic<unsigned> prontas{0};

    explicit Sincronizacao(unsigned threads) : barreira(threads)
    {
    }
};

}

uint64_t
reduz(const uint64_t *v, const Config &c)
{
    if (v == nullptr || c.n == 0 || c.bloco == 0 || c.threads == 0) {
        throw std::invalid_argument("Configuracao de reducao invalida");
    }

    const uint64_t M = c.n / c.bloco + (c.n % c.bloco != 0);
    const uint64_t passo = c.pad ? 8 : 1;
    const size_t limite = std::numeric_limits<size_t>::max();

    if (M > (limite - 4095) / sizeof(uint64_t) / passo) {
        throw std::length_error("Vetor de parciais grande demais");
    }

    const size_t tamanho = size_t(M) * passo * sizeof(uint64_t);
    const size_t tamanho_alinhado = (tamanho + 4095) / 4096 * 4096;

    void *memoria = std::aligned_alloc(4096, tamanho_alinhado);
    if (memoria == nullptr) {
        throw std::bad_alloc();
    }

    std::unique_ptr<uint64_t, decltype(&std::free)> parciais(
        static_cast<uint64_t *>(memoria), &std::free);

    for (size_t i = 0; i < tamanho_alinhado / sizeof(uint64_t); ++i) {
        parciais.get()[i] = 0;
    }

    auto contador = std::make_unique<Contador>();
    auto sinc = std::make_unique<Sincronizacao>(c.threads);
    auto *barreira = &sinc->barreira;
    auto &iniciar = sinc->iniciar;
    auto &cancelar = sinc->cancelar;

#ifdef USE_M5OPS
    P06_REGION(P06_REG_VETOR, v, c.n * sizeof(uint64_t));
    P06_REGION(P06_REG_PARCIAIS, parciais.get(), tamanho);
    P06_REGION(P06_REG_CONTADOR, contador.get(), sizeof(Contador));
    P06_REGION(P06_REG_SINC, sinc.get(), sizeof(Sincronizacao));
#endif
    std::vector<std::thread> threads;
    threads.reserve(c.threads - 1);

    try {
        for (unsigned t = 1; t < c.threads; ++t) {
            threads.emplace_back([&, t] {
                sinc->prontas.fetch_add(1, std::memory_order_release);

                while (!iniciar.load(std::memory_order_acquire)) {
                }

                if (!cancelar.load(std::memory_order_relaxed)) {
                    corpo(t, v, c, M, parciais.get(), passo,
                          contador->valor, *barreira);
                }
            });
        }
    } catch (...) {
        cancelar.store(true, std::memory_order_relaxed);
        iniciar.store(true, std::memory_order_release);

        for (auto &thread : threads) {
            thread.join();
        }

        throw;
    }

    while (sinc->prontas.load(std::memory_order_acquire) != c.threads - 1) {
    }

#ifdef USE_M5OPS
    m5_reset_stats(0, 0);
#endif

    iniciar.store(true, std::memory_order_release);
    corpo(0, v, c, M, parciais.get(), passo, contador->valor, *barreira);

    for (auto &thread : threads) {
        thread.join();
    }

#ifdef USE_M5OPS
    m5_dump_stats(0, 0);
#endif

    if (c.metodo == Metodo::Arvore) {
        return parciais.get()[0];
    }

    return contador->valor.load(std::memory_order_relaxed);
}
