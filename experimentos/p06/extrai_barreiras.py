import csv
import json
import re
from pathlib import Path


def main():
    raiz = Path(__file__).resolve().parent
    linhas = []

    for p in (1, 2, 4, 8):
        pasta = raiz / "resultados" / f"calibra-barreira-p{p}-r10000"
        console = (pasta / "console.txt").read_text()
        esperado = f"modo=barreira P={p} repeticoes=10000 OK"

        if esperado not in console.splitlines():
            raise SystemExit(f"Resultado funcional ausente: {pasta}")

        config = json.loads((pasta / "config.json").read_text())
        cpus = config["system"]["cpu"]
        if not isinstance(cpus, list):
            cpus = [cpus]

        if len(cpus) != p or any(
            cpu["type"] != "BaseTimingSimpleCPU" for cpu in cpus
        ):
            raise SystemExit(f"Configuracao de CPU inesperada: {pasta}")

        stats = (pasta / "stats.txt").read_text()
        inicio = stats.index("Begin Simulation Statistics")
        fim = stats.index("End Simulation Statistics", inicio)
        bloco = stats[inicio:fim]

        valores = {}
        for nome in ("simTicks", "simFreq"):
            ocorrencias = re.findall(
                rf"^{nome}\s+(\d+)\s", bloco, re.MULTILINE
            )
            if len(ocorrencias) != 1:
                raise SystemExit(f"Estatistica invalida: {nome}, {pasta}")
            valores[nome] = int(ocorrencias[0])

        if valores["simTicks"] <= 0 or valores["simFreq"] <= 0:
            raise SystemExit(f"Tempo ou frequencia invalida: {pasta}")

        cb_ns = valores["simTicks"] / valores["simFreq"] / 10000 * 1e9

        linhas.append(
            {
                "cpu": "TimingSimpleCPU",
                "p": p,
                "repeticoes": 10000,
                "sim_ticks": valores["simTicks"],
                "sim_freq": valores["simFreq"],
                "cb_ns": f"{cb_ns:.8f}",
                "evidencia": str(pasta.relative_to(raiz)),
            }
        )

    destino = raiz / "tabelas" / "calibracao_barreiras.csv"
    destino.parent.mkdir(parents=True, exist_ok=True)

    with destino.open("w", newline="") as arquivo:
        escritor = csv.DictWriter(
            arquivo, fieldnames=list(linhas[0]), lineterminator="\n"
        )
        escritor.writeheader()
        escritor.writerows(linhas)

    print(destino.read_text(), end="")


if __name__ == "__main__":
    main()
