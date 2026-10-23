#include <charconv>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>
#include <system_error>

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

Config
le_argumentos(int argc, char **argv)
{
    if (argc != 8) {
        throw std::invalid_argument(
            "Uso: reduz N B P tree|atomic 0|1 uniform|ramp semente");
    }

    Config c{};
    c.n = le_numero(argv[1]);
    c.bloco = le_numero(argv[2]);

    const uint64_t threads = le_numero(argv[3]);
    if (c.n == 0 || c.bloco == 0 || threads == 0 ||
        threads > std::numeric_limits<unsigned>::max()) {
        throw std::invalid_argument("N, B ou P fora do intervalo permitido");
    }
    c.threads = static_cast<unsigned>(threads);

    const std::string metodo(argv[4]);
    if (metodo == "tree") {
        c.metodo = Metodo::Arvore;
    } else if (metodo == "atomic") {
        c.metodo = Metodo::Atomico;
    } else {
        throw std::invalid_argument("Metodo deve ser tree ou atomic");
    }

    const uint64_t pad = le_numero(argv[5]);
    if (pad > 1) {
        throw std::invalid_argument("Padding deve ser 0 ou 1");
    }
    c.pad = pad != 0;

    const std::string custo(argv[6]);
    if (custo == "uniform") {
        c.custo = Custo::Uniforme;
    } else if (custo == "ramp") {
        c.custo = Custo::Rampa;
    } else {
        throw std::invalid_argument("Custo deve ser uniform ou ramp");
    }

    c.semente = le_numero(argv[7]);
    return c;
}

}

int
main(int argc, char **argv)
{
    try {
        const Config c = le_argumentos(argc, argv);
        const uint64_t M = c.n / c.bloco + (c.n % c.bloco != 0);
        const size_t limite = std::numeric_limits<size_t>::max();

        if (c.n > (limite - 4095) / sizeof(uint64_t) ||
            c.n > std::numeric_limits<uint64_t>::max() / 7) {
            throw std::length_error("Vetor grande demais");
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

        const uint64_t soma = reduz(vetor.get(), c);
        const uint64_t referencia = reduz_seq(vetor.get(), c);
        const bool correto = soma == referencia;

        std::cout << "N=" << c.n
                  << " B=" << c.bloco
                  << " P=" << c.threads
                  << " M=" << M
                  << " metodo=" << argv[4]
                  << " soma=" << soma
                  << " referencia=" << referencia
                  << (correto ? " OK\n" : " ERRO\n");

        return correto ? 0 : 1;
    } catch (const std::exception &erro) {
        std::cerr << erro.what() << '\n';
        return 1;
    }
}
