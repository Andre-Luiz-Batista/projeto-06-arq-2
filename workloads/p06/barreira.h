#pragma once

#include <atomic>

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
