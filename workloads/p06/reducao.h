#pragma once
#include <atomic>
#include <cstdint>

#ifdef USE_M5OPS
#include <gem5/m5ops.h>
#endif

#if defined(USE_M5OPS) && !defined(DISABLE_P06_REGIONS)
#include <gem5/p06_regions.h>

#define P06_REGION(id, p, n) m5_region((id), (uint64_t)(p), (n))
#else
#define P06_REGION(id, p, n) ((void)0)
#endif

enum class Metodo { Arvore, Atomico };
enum class Custo { Uniforme, Rampa };

struct Config
{
    uint64_t n;              // elementos
    uint64_t bloco;          // B
    unsigned threads;       // P
    Metodo metodo;
    bool pad;               // um parcial por linha de cache
    Custo custo;
    uint64_t semente;
};

/** Função aplicada a cada elemento antes da soma; na rampa, o número
 * de iterações cresce com o índice. Determinística. */
uint64_t f(uint64_t valor, uint64_t indice, const Config &c);

/** Executa a redução com c.threads threads e devolve a soma de f(v[i]).
 * Declara as regiões, delimita a região de interesse e cria/junta as
 * threads. */
uint64_t reduz(const uint64_t *v, const Config &c);

/** Referência sequencial, sem threads nem m5ops. */
uint64_t reduz_seq(const uint64_t *v, const Config &c);
