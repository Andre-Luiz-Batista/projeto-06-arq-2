"""Reproduz o gráfico de tempo da campanha fatorial a partir dos CSVs."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


METODOS = {"tree": ("Árvore", "tab:blue"), "atomic": ("Atômico", "tab:orange")}


def main():
    pasta = Path(__file__).resolve().parent
    dados = pd.read_csv(pasta / "principal_resumo.csv")
    previsoes = pd.read_csv(pasta / "previsoes_timing.csv")
    vetores = sorted(dados["n"].unique())
    threads = sorted(dados["p"].unique())
    fig, eixos = plt.subplots(
        len(vetores), len(threads), figsize=(16, 9),
        sharex=True, squeeze=False, layout="constrained",
    )

    for linha, n in enumerate(vetores):
        for coluna, p in enumerate(threads):
            ax = eixos[linha, coluna]
            painel = dados.loc[(dados["n"] == n) & (dados["p"] == p)].sort_values("b")
            for metodo, (nome, cor) in METODOS.items():
                serie = painel.loc[painel["metodo"] == metodo]
                media = serie["tempo_s_media"]
                inferior = media - serie["tempo_s_ic95_inf"]
                superior = serie["tempo_s_ic95_sup"] - media
                ax.errorbar(
                    serie["b"], media, yerr=[inferior, superior],
                    fmt="o-", color=cor, markersize=3, capsize=2, label=nome,
                )

            previstos = previsoes.loc[(previsoes["n"] == n) & (previsoes["p"] == p)]
            for bloco, grupo in previstos.groupby("b_previsto"):
                metodos = " e ".join(METODOS[m][0] for m in grupo["metodo"])
                cor = METODOS[grupo["metodo"].iloc[0]][1] if len(grupo) == 1 else "gray"
                ax.axvline(bloco, color=cor, linestyle="--", label=f"B* prev. ({metodos})")

            ax.set_xscale("log", base=4)
            ax.set_title(f"N = {n:,}".replace(",", ".") + f", P = {p}")
            ax.legend(fontsize=7)

    blocos = sorted(dados["b"].unique())
    eixos[-1, 0].set_xticks(blocos, labels=[f"$4^{i}$" for i in range(len(blocos))])
    fig.supxlabel("Tamanho do bloco (elementos)")
    fig.supylabel("Tempo simulado médio (s)")
    destino = pasta / "tempo_por_bloco.pdf"
    fig.savefig(destino, bbox_inches="tight")
    plt.close(fig)
    print(f"Gerado: {destino.name}")


if __name__ == "__main__":
    main()
