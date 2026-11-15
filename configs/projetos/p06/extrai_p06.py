import argparse
import csv
import json
import math
import re
from decimal import Decimal
from pathlib import Path

from valida_regioes import validar


def grava_csv(destino, linhas):
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", newline="") as arquivo:
        escritor = csv.DictWriter(
            arquivo, fieldnames=list(linhas[0]), lineterminator="\n"
        )
        escritor.writeheader()
        escritor.writerows(linhas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raiz", type=Path, required=True)
    ap.add_argument("--csv", type=Path, required=True)
    ap.add_argument("--preliminar", action="store_true")
    args = ap.parse_args()

    arquivos = sorted(args.raiz.glob("*/execucao.json"))
    if len(arquivos) != 576:
        raise SystemExit(
            f"Esperadas 576 execucoes do nucleo fatorial; "
            f"encontradas {len(arquivos)}."
        )

    linhas = []
    contadores = []
    chaves = set()
    identidades = set()

    for arquivo in arquivos:
        pasta = arquivo.parent
        meta = json.loads(arquivo.read_text())
        if not meta.get("concluida") or meta.get("codigo_saida") != 0:
            raise SystemExit(f"Execucao incompleta ou falha: {pasta}")

        c = meta["fatores"]
        chave = (
            c["n"],
            c["b"],
            c["p"],
            c["metodo"],
            c["pad"],
            c["custo"],
            c["semente"],
            c["cpu"],
        )
        if chave in chaves:
            raise SystemExit(f"Configuracao repetida: {pasta}")
        chaves.add(chave)
        identidades.add((meta["commit"], meta["binario_sha256"]))

        if (
            c["n"] not in (2**15, 2**18, 2**20)
            or c["b"] not in tuple(4**k for k in range(8))
            or c["p"] not in (1, 2, 4, 8)
            or c["metodo"] not in ("tree", "atomic")
            or c["pad"] != 1
            or c["custo"] != "ramp"
            or c["semente"] not in (1, 2, 3)
            or c["cpu"] != "timing"
        ):
            raise SystemExit(f"Fatores inesperados: {pasta}")

        console = (pasta / "console.txt").read_text()
        padrao = (
            rf"^N={c['n']} B={c['b']} P={c['p']} "
            rf"M={math.ceil(c['n'] / c['b'])} metodo={c['metodo']} "
            r"soma=(\d+) referencia=(\d+) OK$"
        )
        resultados = re.findall(padrao, console, re.MULTILINE)
        if len(resultados) != 1 or resultados[0][0] != resultados[0][1]:
            raise SystemExit(f"Verificacao funcional falhou: {pasta}")

        texto = (pasta / "stats.txt").read_text()
        inicio = texto.index("Begin Simulation Statistics")
        fim = texto.index("End Simulation Statistics", inicio)
        valores = {}
        for linha in texto[inicio:fim].splitlines():
            campos = linha.split()
            if len(campos) >= 2 and not campos[0].startswith("#"):
                try:
                    valor = Decimal(campos[1])
                except ArithmeticError:
                    continue
                valores[campos[0]] = valor
                contadores.append(
                    {
                        "execucao": pasta.name,
                        "estatistica": campos[0],
                        "valor": campos[1],
                    }
                )

        ticks = valores["simTicks"]
        frequencia = valores["simFreq"]
        if not all(math.isfinite(v) and v > 0 for v in (ticks, frequencia)):
            raise SystemExit(f"Tempo invalido: {pasta}")

        metricas = {}
        if not args.preliminar:
            if meta["sem_profiler"]:
                raise SystemExit(f"Execucao sem perfilador: {pasta}")
            try:
                metricas = validar(valores, c)
            except ValueError as erro:
                raise SystemExit(f"{pasta}: {erro}") from erro

        linhas.append(
            {
                "n": c["n"],
                "b": c["b"],
                "p": c["p"],
                "semente": c["semente"],
                "pad": c["pad"],
                "custo": c["custo"],
                "cpu": c["cpu"],
                "metodo": c["metodo"],
                "tempo_s": ticks / frequencia,
                "speedup": "",
                "commit": meta["commit"],
                "funcional": "OK",
                "validacao_regioes": "PENDENTE" if args.preliminar else "OK",
                "sem_profiler": meta["sem_profiler"],
                "evidencia": str(pasta.resolve()),
                **metricas,
            }
        )

    if len(chaves) != 576:
        raise SystemExit("A matriz fatorial nao esta completa.")

    if len(identidades) != 1:
        raise SystemExit("Execucoes usam commits ou binarios diferentes.")

    referencias = {
        (
            r["n"],
            r["b"],
            r["metodo"],
            r["semente"],
            r["pad"],
            r["custo"],
            r["cpu"],
        ): r["tempo_s"]
        for r in linhas
        if r["p"] == 1
    }

    for linha in linhas:
        chave = (
            linha["n"],
            linha["b"],
            linha["metodo"],
            linha["semente"],
            linha["pad"],
            linha["custo"],
            linha["cpu"],
        )

        linha["speedup"] = referencias[chave] / linha["tempo_s"]

    for linha in linhas:
        linha["speedup"] = (
            referencias[(linha["b"], linha["metodo"])] / linha["tempo_s"]
        )

    grava_csv(args.csv, linhas)
    destino_contadores = args.raiz / "contadores_roi.csv"
    grava_csv(destino_contadores, contadores)
    print(f"Gerados: {args.csv} e {destino_contadores}")
    if args.preliminar:
        print("Extracao PRELIMINAR: conservacao nao validada.")
    else:
        print("Verificacoes funcionais e conservativas passaram.")


if __name__ == "__main__":
    main()
