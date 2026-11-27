"""Gera o gráfico 5 do Marco 3: B* medido contra previsto na TimingSimpleCPU."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def main():
    pasta = Path(__file__).resolve().parent
    medidos = pd.read_csv(pasta / "principal_b_otimo.csv")
    previstos = pd.read_csv(pasta / "previsoes_timing.csv")

    medidos = medidos.loc[
        (medidos["cpu"] == "timing") & (medidos["pad"] == 1) & (medidos["custo"] == "ramp")
    ]
    previstos = previstos.loc[previstos["cpu"] == "TimingSimpleCPU"]
    chaves = ["n", "p", "metodo"]
    pontos = medidos[chaves + ["b_otimo_medido"]].merge(
        previstos[chaves + ["b_previsto"]], on=chaves, how="left",
        validate="one_to_one",
    )
    blocos = [4**expoente for expoente in range(8)]
    if pontos.empty or not pontos[["b_previsto", "b_otimo_medido"]].isin(blocos).all().all():
        raise SystemExit("Há configurações sem par válido de B* medido e previsto.")

    fig, ax = plt.subplots(figsize=(6, 5), constrained_layout=True)
    ax.plot([1, 4**7], [1, 4**7], "--", color="gray", label="Medido = previsto")

    # Cada configuração mantém suas coordenadas. O rótulo ×k indica sobreposição.
    for metodo, nome, cor, marcador in [
        ("tree", "Árvore", "tab:blue", "o"),
        ("atomic", "Atômico", "tab:orange", "x"),
    ]:
        serie = pontos.loc[pontos["metodo"] == metodo]
        ax.scatter(
            serie["b_previsto"], serie["b_otimo_medido"], s=65,
            facecolors="none" if marcador == "o" else cor,
            edgecolors=cor if marcador == "o" else None,
            marker=marcador, label=nome, zorder=3,
        )

    contagens = pontos.groupby(["b_previsto", "b_otimo_medido"]).size()
    for (previsto, medido), total in contagens.items():
        if total > 1:
            ax.annotate(
                f"×{total}", (previsto, medido), xytext=(6, 5),
                textcoords="offset points", fontsize=8,
            )

    rotulos = [f"$4^{i}$" for i in range(len(blocos))]
    ax.set_xscale("log", base=4)
    ax.set_yscale("log", base=4)
    ax.set_xticks(blocos, labels=rotulos)
    ax.set_yticks(blocos, labels=rotulos)
    ax.set_xlim(0.5, 4**7 * 2)
    ax.set_ylim(0.5, 4**7 * 2)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("B* previsto (elementos)")
    ax.set_ylabel("B* medido (elementos)")
    ax.set_title(f"TimingSimpleCPU · {len(pontos)} configurações")
    ax.grid(alpha=0.2)
    ax.legend()

    destino = pasta / "b_otimo_medido_previsto.pdf"
    fig.savefig(destino, bbox_inches="tight")
    plt.close(fig)
    print(f"Gerado: {destino.name}")


if __name__ == "__main__":
    main()
