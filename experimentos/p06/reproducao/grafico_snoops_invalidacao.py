"""Gera o gráfico 4 do Marco 3: snoops de invalidação por região."""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import pandas as pd


REGIOES = {
    "vetor": ("Vetor", "tab:green"),
    "parciais": ("Parciais", "tab:purple"),
    "contador": ("Contador", "tab:red"),
    "sinc": ("Sincronização", "tab:blue"),
    "outros": ("Outros", "tab:gray"),
}
METODOS = {
    "tree": ("Árvore", "-", "o"),
    "atomic": ("Atômico", "--", "x"),
}


def main():
    pasta = Path(__file__).resolve().parent
    dados = pd.read_csv(pasta / "principal.csv")
    dados = dados.loc[
        (dados["cpu"] == "timing")
        & (dados["pad"] == 1)
        & (dados["custo"] == "ramp")
        & (dados["funcional"] == "OK")
        & (dados["validacao_regioes"] == "OK")
    ]
    metricas = [f"invSnoops_por_mil_{regiao}" for regiao in REGIOES]
    if dados.empty or dados[metricas].isna().any().any():
        raise SystemExit("Faltam medições validadas de snoops de invalidação.")

    medias = (
        dados.groupby(["n", "p", "metodo", "b"], as_index=False)[metricas]
        .mean()
        .sort_values("b")
    )
    tamanhos = sorted(medias["n"].unique())
    threads = sorted(medias["p"].unique())
    blocos = sorted(medias["b"].unique())

    fig, eixos = plt.subplots(
        len(tamanhos), len(threads), figsize=(14, 8), sharex=True,
        squeeze=False, constrained_layout=True,
    )
    for linha, n in enumerate(tamanhos):
        for coluna, p in enumerate(threads):
            ax = eixos[linha, coluna]
            painel = medias.loc[(medias["n"] == n) & (medias["p"] == p)]
            for metodo, (_, estilo, marcador) in METODOS.items():
                serie = painel.loc[painel["metodo"] == metodo]
                for regiao, (_, cor) in REGIOES.items():
                    ax.plot(
                        serie["b"], serie[f"invSnoops_por_mil_{regiao}"],
                        color=cor, linestyle=estilo, marker=marcador,
                        markersize=3, linewidth=1,
                    )

            ax.set_xscale("log", base=4)
            ax.set_xticks(blocos, labels=[f"$4^{i}$" for i in range(len(blocos))])
            ax.set_title(f"N = {n:,}".replace(",", ".") + f", P = {p}")
            ax.grid(axis="y", alpha=0.2)

    legenda = [Line2D([], [], color=cor, label=nome) for nome, cor in REGIOES.values()]
    legenda += [
        Line2D([], [], color="black", linestyle=estilo, marker=marcador, label=nome)
        for nome, estilo, marcador in METODOS.values()
    ]
    fig.legend(handles=legenda, ncol=len(legenda), loc="outside upper center")
    fig.supxlabel("Tamanho do bloco (elementos)")
    fig.supylabel("Snoops de invalidação por mil elementos (média)")
    destino = pasta / "snoops_invalidacao_por_bloco.pdf"
    fig.savefig(destino, bbox_inches="tight")
    plt.close(fig)
    print(f"Gerado: {destino.name}")


if __name__ == "__main__":
    main()
