import math

from preve_timing import (
    RESULTADOS,
    grava,
    le_roi,
)


def main():
    p = 4
    n = 262144

    def medida(nome, esperado):
        return le_roi(RESULTADOS / f"calibra-o3-{nome}", esperado)

    w = (
        medida(
            "local-n262144",
            "modo=local N=262144 P=1 custo=ramp repeticoes=10 ",
        )
        / 10
    )

    cb = medida("barreira-p4", "modo=barreira P=4 repeticoes=10000") / 10000

    tx = (
        medida(
            "atomicos-p2",
            "modo=atomicos P=2 repeticoes=10000 operacoes=20000 contador=20000",
        )
        / 20000
    )

    tempos = {}
    for modo in ("parciais", "atomico-local"):
        for m in (256, 1024):
            tempos[modo, m] = medida(
                f"{modo}-p4-m{m}", f"modo={modo} P=4 M={m} "
            )

    cp = (
        p
        * (tempos["parciais", 1024] - tempos["parciais", 256] - 2 * cb)
        / (1024 - 256)
    )

    ca = (
        p
        * (tempos["atomico-local", 1024] - tempos["atomico-local", 256])
        / (1024 - 256)
    )

    if not all(math.isfinite(v) and v > 0 for v in (w, cp, ca, cb, tx)):
        raise ValueError("Parametros invalidos; previsao nao gerada.")

    parametros = [
        {
            "cpu": "O3",
            "p": p,
            "n": n,
            "w_s": w,
            "cp_ns": cp * 1e9,
            "ca_ns": ca * 1e9,
            "cb_ns": cb * 1e9,
            "tx_ns": tx * 1e9,
            "hipotese_ca": "atomico_privado_sem_disputa",
        }
    ]

    previsoes = []
    for metodo in ("tree", "atomic"):

        def tempo(b):
            m = (n + b - 1) // b
            local = (w / p) * (1 + (p - 1) / m)
            if metodo == "tree":
                return local + (m / p) * cp + (m - 1).bit_length() * cb
            return max(local + (m / p) * ca, m * tx)

        b = min((4**k for k in range(8)), key=tempo)
        previsoes.append(
            {
                "cpu": "O3",
                "p": p,
                "n": n,
                "metodo": metodo,
                "b_previsto": b,
                "m_previsto": (n + b - 1) // b,
                "tempo_previsto_s": tempo(b),
                "status": "estimativa_modelo_kernels_isolados",
            }
        )

    grava("parametros_o3.csv", parametros)
    grava("previsoes_o3.csv", previsoes)

    print(parametros[0])
    for linha in previsoes:
        print(linha)


if __name__ == "__main__":
    main()
