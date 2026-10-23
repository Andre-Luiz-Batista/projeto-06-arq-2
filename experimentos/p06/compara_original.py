import csv
import hashlib
import json
import re
import subprocess
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def le_stats(pasta):
    texto = (pasta / "stats.txt").read_text()
    inicio = texto.index("Begin Simulation Statistics")
    fim = texto.index("End Simulation Statistics", inicio)
    valores = {}

    for linha in texto[inicio:fim].splitlines():
        campos = linha.split()
        if len(campos) < 2:
            continue

        nome = campos[0]
        if nome in ("simTicks", "simInsts", "simOps") or re.match(
            r"^system\.(cpu\d*|l2cache|tol2bus)\.", nome
        ):
            valores[nome] = Decimal(campos[1])

    if not valores or "simTicks" not in valores:
        raise ValueError(f"Estatisticas obrigatorias ausentes: {pasta}")

    return valores


def main():
    binario = RAIZ / "workloads/p06/bin/reduz-referencia"
    simuladores = {
        "original": RAIZ.parent / "gem5-base/build/X86/gem5.opt",
        "modificado": RAIZ / "build/X86/gem5.opt",
    }
    saida = RAIZ / "experimentos/p06/resultados/comparacao-original"

    if saida.exists():
        raise SystemExit(f"Pasta existente preservada: {saida}")

    for caminho in (binario, *simuladores.values()):
        if not caminho.is_file():
            raise SystemExit(f"Arquivo ausente: {caminho}")

    saida.mkdir(parents=True)
    resumo = []
    hash_binario = hashlib.sha256(binario.read_bytes()).hexdigest()

    for metodo in ("tree", "atomic"):
        medidas = {}

        for nome, simulador in simuladores.items():
            pasta = saida / f"{metodo}-{nome}"
            pasta.mkdir()

            comando = [
                str(simulador),
                "-d",
                str(pasta),
                str(RAIZ / "configs/projetos/p06/sistema_p06.py"),
                "--size",
                "257",
                "--block",
                "7",
                "--threads",
                "2",
                "--method",
                metodo,
                "--pad",
                "1",
                "--cost",
                "uniform",
                "--seed",
                "1",
                "--no-profiler",
                str(binario),
            ]

            (pasta / "execucao.json").write_text(
                json.dumps(
                    {
                        "comando": comando,
                        "binario_sha256": hash_binario,
                    },
                    indent=2,
                )
                + "\n"
            )

            print(f"Executando {metodo}: {nome}", flush=True)
            with (pasta / "console.txt").open("w") as console:
                resultado = subprocess.run(
                    comando,
                    cwd=RAIZ,
                    stdout=console,
                    stderr=subprocess.STDOUT,
                    timeout=120,
                )

            texto = (pasta / "console.txt").read_text()
            padrao = (
                rf"^N=257 B=7 P=2 M=37 metodo={metodo} "
                r"soma=(\d+) referencia=(\d+) OK$"
            )
            encontrados = re.findall(padrao, texto, re.MULTILINE)

            if (
                resultado.returncode != 0
                or len(encontrados) != 1
                or encontrados[0][0] != encontrados[0][1]
            ):
                raise SystemExit(f"Falha funcional; consulte {pasta}")

            medidas[nome] = le_stats(pasta)

        original = medidas["original"]
        modificado = medidas["modificado"]

        if original.keys() != modificado.keys():
            raise SystemExit(f"Conjunto de estatisticas diferente: {metodo}")

        diferentes = []
        for nome, valor in original.items():
            outro = modificado[nome]
            if valor.is_nan() and outro.is_nan():
                continue
            if valor != outro:
                diferentes.append(f"{nome}: {valor} != {outro}")

        if diferentes:
            raise SystemExit(
                f"Diferencas em {metodo}:\n" + "\n".join(diferentes[:30])
            )

        resumo.append(
            {
                "metodo": metodo,
                "n": 257,
                "b": 7,
                "p": 2,
                "estatisticas_comparadas": len(original),
                "sim_ticks": str(original["simTicks"]),
                "binario_sha256": hash_binario,
                "status": "OK",
            }
        )
        print(f"OK: {metodo}, {len(original)} estatisticas iguais.")

    destino = RAIZ / "experimentos/p06/tabelas/comparacao_original.csv"
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", newline="") as arquivo:
        escritor = csv.DictWriter(
            arquivo, fieldnames=list(resumo[0]), lineterminator="\n"
        )
        escritor.writeheader()
        escritor.writerows(resumo)

    print(f"Comparacao concluida: {destino}")


if __name__ == "__main__":
    main()
