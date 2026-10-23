#include <charconv>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>
#include <system_error>

#include <thread>
#include <vector>

#include "barreira.h"
#include "reducao.h"

namespace
{

uint64_t
le_numero(const char *texto)
{
    const std::string argumento(texto);
    uint64_t numero = 0;
    const auto resultado = std::from_chars(
        argumento.data(), argumento.data() + argumento.size(), numero);

    if (resultado.ec != std::errc() ||
        resultado.ptr != argumento.data() + argumento.size()) {
        throw std::invalid_argument("Argumento numerico invalido");
    }

    return numero;
}

}


namespace
{

int
calibra_barreira(unsigned participantes, uint64_t repeticoes)
{
    Barreira barreira(participantes);
    std::atomic<bool> iniciar{false};
    std::atomic<bool> cancelar{false};
    std::atomic<unsigned> prontas{0};
    std::vector<uint64_t> realizadas(participantes, 0);
    std::vector<std::thread> threads;
    threads.reserve(participantes - 1);

    auto corpo = [&](unsigned t) {
        bool sentido_local = false;

        for (uint64_t r = 0; r < repeticoes; ++r) {
            barreira.esperar(sentido_local);
        }

        realizadas[t] = repeticoes;
    };

    try {
        for (unsigned t = 1; t < participantes; ++t) {
            threads.emplace_back([&, t] {
                prontas.fetch_add(1, std::memory_order_release);

                while (!iniciar.load(std::memory_order_acquire)) {
                }

                if (!cancelar.load(std::memory_order_relaxed)) {
                    corpo(t);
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

    while (prontas.load(std::memory_order_acquire) != participantes - 1) {
    }

#ifdef USE_M5OPS
    m5_reset_stats(0, 0);
#endif

    iniciar.store(true, std::memory_order_release);
    corpo(0);

#ifdef USE_M5OPS
    m5_dump_stats(0, 0);
#endif

    for (auto &thread : threads) {
        thread.join();
    }

    bool correto = true;
    for (uint64_t quantidade : realizadas) {
        correto = correto && quantidade == repeticoes;
    }

    std::cout << "modo=barreira"
              << " P=" << participantes
              << " repeticoes=" << repeticoes
              << (correto ? " OK\n" : " ERRO\n");

    return correto ? 0 : 1;
}

}


namespace
{

int
calibra_atomicos(uint64_t repeticoes)
{
    struct alignas(4096) Contador
    {
        std::atomic<uint64_t> valor{0};
    };

    Contador contador;
    std::atomic<bool> pronta{false};
    std::atomic<bool> iniciar{false};

    auto corpo = [&](unsigned t) {
        for (uint64_t r = 0; r < repeticoes; ++r) {
            while ((contador.valor.load(std::memory_order_acquire) & 1) != t) {
            }

            contador.valor.fetch_add(1, std::memory_order_acq_rel);
        }
    };

    std::thread auxiliar([&] {
        pronta.store(true, std::memory_order_release);

        while (!iniciar.load(std::memory_order_acquire)) {
        }

        corpo(1);
    });

    while (!pronta.load(std::memory_order_acquire)) {
    }

#ifdef USE_M5OPS
    m5_reset_stats(0, 0);
#endif

    iniciar.store(true, std::memory_order_release);
    corpo(0);

    while (contador.valor.load(std::memory_order_acquire) != 2 * repeticoes) {
    }

#ifdef USE_M5OPS
    m5_dump_stats(0, 0);
#endif

    auxiliar.join();

    const uint64_t obtido = contador.valor.load(std::memory_order_relaxed);
    const uint64_t esperado = 2 * repeticoes;
    const bool correto = obtido == esperado;

    std::cout << "modo=atomicos"
              << " P=2"
              << " repeticoes=" << repeticoes
              << " operacoes=" << esperado
              << " contador=" << obtido
              << (correto ? " OK\n" : " ERRO\n");

    return correto ? 0 : 1;
}

}


namespace
{

int
calibra_custo(bool arvore, unsigned participantes, uint64_t blocos)
{
    struct alignas(64) Parcial
    {
        uint64_t valor = 0;
    };

    struct alignas(64) Celula
    {
        std::atomic<uint64_t> valor{0};
    };

    if (blocos > std::numeric_limits<size_t>::max() / sizeof(Parcial)) {
        throw std::length_error("Quantidade de blocos grande demais");
    }

    auto parciais = std::make_unique<Parcial[]>(arvore ? blocos : 1);
    auto contadores = std::make_unique<Celula[]>(participantes);
    Barreira barreira(participantes);

    std::atomic<bool> iniciar{false};
    std::atomic<bool> cancelar{false};
    std::atomic<unsigned> prontas{0};
    std::atomic<unsigned> terminadas{0};
    std::vector<std::thread> threads;
    threads.reserve(participantes - 1);

    uint64_t esperado = blocos;
    if (arvore) {
        esperado = 0;
        for (uint64_t b = 0; b < blocos; ++b) {
            esperado += b + 1;
        }
    }

    auto corpo = [&](unsigned t) {
        bool sentido_local = false;

        if (arvore) {
            for (uint64_t b = t; b < blocos; b += participantes) {
                parciais[b].valor = b + 1;
            }

            barreira.esperar(sentido_local);

            for (uint64_t d = 1; d < blocos;) {
                const uint64_t pares = (blocos - 1) / d / 2 + (blocos > d);

                for (uint64_t k = t; k < pares; k += participantes) {
                    const uint64_t i = 2 * d * k;
                    if (i < blocos && d < blocos - i) {
                        parciais[i].valor += parciais[i + d].valor;
                    }
                }

                barreira.esperar(sentido_local);

                if (d > blocos / 2) {
                    break;
                }
                d *= 2;
            }
        } else {
            for (uint64_t b = t; b < blocos; b += participantes) {
                contadores[t].valor.fetch_add(1, std::memory_order_relaxed);
            }
        }

        terminadas.fetch_add(1, std::memory_order_release);
    };

    try {
        for (unsigned t = 1; t < participantes; ++t) {
            threads.emplace_back([&, t] {
                prontas.fetch_add(1, std::memory_order_release);

                while (!iniciar.load(std::memory_order_acquire)) {
                }

                if (!cancelar.load(std::memory_order_relaxed)) {
                    corpo(t);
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

    while (prontas.load(std::memory_order_acquire) != participantes - 1) {
    }

#ifdef USE_M5OPS
    m5_reset_stats(0, 0);
#endif

    iniciar.store(true, std::memory_order_release);
    corpo(0);

    while (terminadas.load(std::memory_order_acquire) != participantes) {
    }

#ifdef USE_M5OPS
    m5_dump_stats(0, 0);
#endif

    for (auto &thread : threads) {
        thread.join();
    }

    uint64_t obtido = 0;
    if (arvore) {
        obtido = parciais[0].valor;
    } else {
        for (unsigned t = 0; t < participantes; ++t) {
            obtido += contadores[t].valor.load(std::memory_order_relaxed);
        }
    }

    const bool correto = obtido == esperado;

    std::cout << "modo=" << (arvore ? "parciais" : "atomico-local")
              << " P=" << participantes
              << " M=" << blocos
              << " obtido=" << obtido
              << " esperado=" << esperado
              << (correto ? " OK\n" : " ERRO\n");

    return correto ? 0 : 1;
}

}

int
main(int argc, char **argv)
{
    try {
        if (argc == 4 &&
            (std::string(argv[1]) == "parciais" ||
             std::string(argv[1]) == "atomico-local")) {
            const uint64_t participantes = le_numero(argv[2]);
            const uint64_t blocos = le_numero(argv[3]);

            if (participantes == 0 || blocos == 0 ||
                participantes > std::numeric_limits<unsigned>::max()) {
                throw std::invalid_argument("P ou M fora do intervalo");
            }

            return calibra_custo(
                std::string(argv[1]) == "parciais",
                static_cast<unsigned>(participantes), blocos);
        }

        if (argc == 3 && std::string(argv[1]) == "atomicos") {
            const uint64_t repeticoes = le_numero(argv[2]);

            if (repeticoes == 0 ||
                repeticoes > std::numeric_limits<uint64_t>::max() / 2) {
                throw std::invalid_argument(
                    "Repeticoes fora do intervalo");
            }

            return calibra_atomicos(repeticoes);
        }

        if (argc == 4 && std::string(argv[1]) == "barreira") {
            const uint64_t participantes = le_numero(argv[2]);
            const uint64_t repeticoes = le_numero(argv[3]);

            if (participantes == 0 || repeticoes == 0 ||
                participantes > std::numeric_limits<unsigned>::max()) {
                throw std::invalid_argument(
                    "P ou repeticoes fora do intervalo");
            }

            return calibra_barreira(
                static_cast<unsigned>(participantes), repeticoes);
        }

        if (argc != 5) {
            throw std::invalid_argument(
                "Uso: calibra N uniform|ramp semente repeticoes");
        }

        Config c{};
        c.n = le_numero(argv[1]);
        c.bloco = c.n;
        c.threads = 1;
        c.metodo = Metodo::Arvore;
        c.pad = false;
        c.semente = le_numero(argv[3]);

        const std::string custo(argv[2]);
        if (custo == "uniform") {
            c.custo = Custo::Uniforme;
        } else if (custo == "ramp") {
            c.custo = Custo::Rampa;
        } else {
            throw std::invalid_argument("Custo deve ser uniform ou ramp");
        }

        const uint64_t repeticoes = le_numero(argv[4]);
        const size_t limite = std::numeric_limits<size_t>::max();

        if (c.n == 0 || repeticoes == 0 ||
            c.n > (limite - 4095) / sizeof(uint64_t) ||
            c.n > std::numeric_limits<uint64_t>::max() / 7) {
            throw std::invalid_argument("N ou repeticoes fora do intervalo");
        }

        const size_t tamanho = size_t(c.n) * sizeof(uint64_t);
        const size_t tamanho_alinhado = (tamanho + 4095) / 4096 * 4096;
        void *memoria = std::aligned_alloc(4096, tamanho_alinhado);

        if (memoria == nullptr) {
            throw std::bad_alloc();
        }

        std::unique_ptr<uint64_t, decltype(&std::free)> vetor(
            static_cast<uint64_t *>(memoria), &std::free);

        uint64_t estado = c.semente;
        for (size_t i = 0; i < tamanho_alinhado / sizeof(uint64_t); ++i) {
            estado = estado * 6364136223846793005ULL + 1;
            vetor.get()[i] = estado;
        }

        uint64_t acumulado = 0;

#ifdef USE_M5OPS
        m5_reset_stats(0, 0);
#endif

        for (uint64_t r = 0; r < repeticoes; ++r) {
            uint64_t soma = 0;

            for (uint64_t i = 0; i < c.n; ++i) {
                soma += f(vetor.get()[i], i, c);
            }

            acumulado += soma;
        }

#ifdef USE_M5OPS
        m5_dump_stats(0, 0);
#endif

        const uint64_t referencia = reduz_seq(vetor.get(), c) * repeticoes;
        const bool correto = acumulado == referencia;

        std::cout << "modo=local"
                  << " N=" << c.n
                  << " P=1"
                  << " custo=" << argv[2]
                  << " repeticoes=" << repeticoes
                  << " soma=" << acumulado
                  << " referencia=" << referencia
                  << (correto ? " OK\n" : " ERRO\n");

        return correto ? 0 : 1;
    } catch (const std::exception &erro) {
        std::cerr << erro.what() << '\n';
        return 1;
    }
}
