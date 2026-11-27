"""Gera o gráfico 2 do Marco 3: speedup no B* medido."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def main():
    pasta = Path(__file__).resolve().parent
    resumo = pd.read_csv(pasta / "principal_resumo.csv")
    otimos = pd.read_csv(pasta / "principal_b_otimo.csv").rename(
        columns={"b_otimo_medido": "b"}
    )

    # O speedup do CSV usa a referência de uma thread com o mesmo B.
    chaves = ["n", "p", "metodo", "pad", "custo", "cpu", "b"]
    dados = otimos[chaves].merge(
        resumo, on=chaves, how="left", validate="one_to_one"
    )
    colunas_speedup = ["speedup_media", "speedup_ic95_inf", "speedup_ic95_sup"]
    if dados.empty or dados[colunas_speedup].isna().any().any():
        raise SystemExit("Faltam valores de speedup ou IC de 95% para os blocos ótimos.")

    tamanhos = sorted(dados["n"].unique())
    threads = sorted(dados["p"].unique())
    fig, eixos = plt.subplots(
        1, len(tamanhos), figsize=(10, 3.4), sharey=True, squeeze=False,
        constrained_layout=True,
    )

    for n, ax in zip(tamanhos, eixos[0]):
        painel = dados.loc[dados["n"] == n].sort_values("p")
        for metodo, nome, cor, marcador in [
            ("tree", "Árvore", "tab:blue", "o"),
            ("atomic", "Atômico", "tab:orange", "s"),
        ]:
            serie = painel.loc[painel["metodo"] == metodo]
            media = serie["speedup_media"]
            ax.errorbar(
                serie["p"],
                media,
                yerr=[media - serie["speedup_ic95_inf"],
                      serie["speedup_ic95_sup"] - media],
                color=cor, marker=marcador, capsize=3, label=nome,
            )

        ax.plot(threads, threads, "--", color="gray", label="Speedup ideal")
        ax.set_xscale("log", base=2)
        ax.set_xticks(threads, labels=[str(p) for p in threads])
        ax.set_title(f"N = {n:,}".replace(",", "."))
        ax.grid(axis="y", alpha=0.25)

    eixos[0, 0].set_ylabel("Speedup")
    eixos[0, -1].legend(fontsize=8)
    fig.supxlabel("Número de threads")
    destino = pasta / "speedup_por_threads.pdf"
    fig.savefig(destino, bbox_inches="tight")
    plt.close(fig)
    print(f"Gerado: {destino.name}")


if __name__ == "__main__":
    main()
