import csv
import math
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
RESULTADOS = RAIZ / "resultados"


def le_roi(pasta, esperado):
    console = (pasta / "console.txt").read_text()
    if not any(
        linha.startswith(esperado) and linha.endswith(" OK")
        for linha in console.splitlines()
    ):
        raise ValueError(f"Resultado funcional ausente: {pasta}")

    texto = (pasta / "stats.txt").read_text()
    inicio = texto.index("Begin Simulation Statistics")
    fim = texto.index("End Simulation Statistics", inicio)
    bloco = texto[inicio:fim]

    valores = {}
    for nome in ("simTicks", "simFreq"):
        encontrados = re.findall(rf"^{nome}\s+(\d+)\s", bloco, re.MULTILINE)
        if len(encontrados) != 1 or int(encontrados[0]) <= 0:
            raise ValueError(f"Estatistica invalida: {nome}, {pasta}")
        valores[nome] = int(encontrados[0])

    return valores["simTicks"] / valores["simFreq"]


def grava(nome, linhas):
    destino = RAIZ / "tabelas" / nome
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", newline="") as arquivo:
        escritor = csv.DictWriter(
            arquivo, fieldnames=list(linhas[0]), lineterminator="\n"
        )
        escritor.writeheader()
        escritor.writerows(linhas)
    print(f"Gerado: {destino}")


def main():
    with (RAIZ / "tabelas/calibracao_barreiras.csv").open() as arquivo:
        barreiras = {
            int(r["p"]): float(r["cb_ns"]) / 1e9
            for r in csv.DictReader(arquivo)
        }

    tx = (
        le_roi(
            RESULTADOS / "calibra-atomicos-p2-r10000",
            "modo=atomicos P=2 repeticoes=10000 operacoes=20000 contador=20000",
        )
        / 20000
    )

    trabalhos = {}
    for n in (32768, 262144, 1048576):
        pasta = RESULTADOS / f"calibra-local-ramp-n{n}-retomada"
        trabalhos[n] = (
            le_roi(pasta, f"modo=local N={n} P=1 custo=ramp repeticoes=10 ")
            / 10
        )

    parametros = []
    previsoes = []

    for p in (1, 2, 4, 8):
        m1, m2 = 64 * p, 256 * p
        tempos = {}

        for modo in ("parciais", "atomico-local"):
            for m in (m1, m2):
                pasta = RESULTADOS / f"custo-isolado-{modo}-p{p}-m{m}"
                tempos[modo, m] = le_roi(pasta, f"modo={modo} P={p} M={m} ")

        cb = barreiras[p]
        etapas_adicionais = (m2 - 1).bit_length() - (m1 - 1).bit_length()

        cp = (
            p
            * (
                tempos["parciais", m2]
                - tempos["parciais", m1]
                - etapas_adicionais * cb
            )
            / (m2 - m1)
        )

        ca = (
            p
            * (tempos["atomico-local", m2] - tempos["atomico-local", m1])
            / (m2 - m1)
        )

        if not all(math.isfinite(v) and v > 0 for v in (cp, ca, cb, tx)):
            raise ValueError(f"Parametro nao positivo ou invalido: P={p}")

        parametros.append(
            {
                "cpu": "TimingSimpleCPU",
                "p": p,
                "m1": m1,
                "m2": m2,
                "cp_ns": cp * 1e9,
                "ca_ns": ca * 1e9,
                "cb_ns": cb * 1e9,
                "tx_ns": tx * 1e9,
                "hipotese_ca": "atomico_privado_sem_disputa",
            }
        )

        for n, w in trabalhos.items():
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
                        "cpu": "TimingSimpleCPU",
                        "p": p,
                        "n": n,
                        "metodo": metodo,
                        "w_s": w,
                        "b_previsto": b,
                        "m_previsto": (n + b - 1) // b,
                        "tempo_previsto_s": tempo(b),
                        "status": "estimativa_modelo_kernels_isolados",
                    }
                )

    grava("parametros_timing.csv", parametros)
    grava("previsoes_timing.csv", previsoes)

    for r in previsoes:
        print(
            f"P={r['p']} N={r['n']} {r['metodo']}: "
            f"B previsto={r['b_previsto']}"
        )


if __name__ == "__main__":
    main()
