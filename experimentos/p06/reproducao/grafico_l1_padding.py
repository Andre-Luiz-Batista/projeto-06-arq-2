"""Gera o gráfico 3 do Marco 3: faltas de L1 por região, com e sem padding.

Lê principal.csv e dirigidos.csv. Também aceita sem_padding.csv como
entrada complementar, no mesmo esquema de principal.csv.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


REGIOES = {
    "vetor": "Vetor",
    "parciais": "Parciais",
    "contador": "Contador",
    "sinc": "Sincronização",
    "outros": "Outros",
}


def main():
    pasta = Path(__file__).resolve().parent
    principal = pd.read_csv(pasta / "principal.csv")
    complementares = pasta / "dirigidos.csv"
    if not complementares.is_file():
        complementares = pasta / "sem_padding.csv"
    metricas = [f"l1Misses_{regiao}" for regiao in REGIOES]
    chaves = ["b", "pad", "semente"]
    filtros = ["n", "p", "cpu", "metodo", "custo", "funcional", "validacao_regioes"]
    colunas = chaves + filtros + metricas
    dados = principal[colunas]
    if complementares.is_file():
        dirigidos = pd.read_csv(complementares, usecols=colunas)
        dados = pd.concat([dados, dirigidos], ignore_index=True)

    # Mantém a configuração do experimento dirigido e só usa simulações validadas.
    recorte = dados.loc[
        (dados["n"] == 2**18)
        & (dados["p"] == 8)
        & (dados["cpu"] == "timing")
        & (dados["metodo"] == "tree")
        & (dados["custo"] == "ramp")
        & (dados["funcional"] == "OK")
        & (dados["validacao_regioes"] == "OK")
        & dados["pad"].isin([0, 1]),
        chaves + metricas,
    ].drop_duplicates()

    if recorte.empty:
        raise SystemExit("Nenhuma execução validada para N = 262.144, P = 8 e método Árvore.")
    if recorte.duplicated(chaves).any():
        raise SystemExit("Há medições diferentes para o mesmo bloco, padding e semente.")
    if recorte[metricas].isna().any().any():
        raise SystemExit("Há contadores de faltas de L1 ausentes no recorte.")

    blocos = [4**expoente for expoente in range(8)]
    sementes_por_padding = {
        pad: set(grupo[["b", "semente"]].itertuples(index=False, name=None))
        for pad, grupo in recorte.groupby("pad")
    }
    com_padding = sementes_por_padding.get(1, set())
    if {b for b, _ in com_padding} != set(blocos):
        raise SystemExit("A varredura com padding precisa conter os oito tamanhos de bloco.")
    comparacao_completa = sementes_por_padding.get(0, set()) == com_padding

    medias = recorte.groupby(["pad", "b"])[metricas].mean()
    condicoes = [(1, "Com padding"), (0, "Sem padding")]
    if not comparacao_completa:
        condicoes = condicoes[:1]
        print("Comparação pendente: faltam medições sem padding para os mesmos blocos e sementes.")

    fig, eixos = plt.subplots(
        1, len(condicoes), figsize=(5.4 * len(condicoes), 3.8),
        sharey=True, squeeze=False, constrained_layout=True,
    )
    for (pad, titulo), ax in zip(condicoes, eixos[0]):
        painel = medias.loc[pad].reindex(blocos)
        posicoes = range(len(blocos))
        acumulado = pd.Series(0.0, index=painel.index)
        for regiao, metrica in zip(REGIOES, metricas):
            valores = painel[metrica]
            ax.bar(posicoes, valores, bottom=acumulado, label=REGIOES[regiao])
            acumulado += valores

        ax.set_title(titulo)
        ax.set_xticks(posicoes, labels=[f"$4^{i}$" for i in posicoes])
        ax.set_xlabel("Tamanho do bloco (elementos)")

    eixos[0, 0].set_ylabel("Faltas de L1 (média por execução)")
    eixos[0, -1].legend(fontsize=8)
    titulo = "Método Árvore, N = 262.144, P = 8"
    if not comparacao_completa:
        titulo += " (comparação pendente)"
    fig.suptitle(titulo)

    sufixo = "" if comparacao_completa else "_parcial"
    destino = pasta / f"faltas_l1_padding{sufixo}.pdf"
    fig.savefig(destino, bbox_inches="tight")
    plt.close(fig)
    print(f"Gerado: {destino.name}")


if __name__ == "__main__":
    main()
