import argparse
import hashlib
import itertools
import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]

TAMANHOS = [2**15, 2**18, 2**20]
BLOCOS = [4**k for k in range(8)]
THREADS = [1, 2, 4, 8]
METODOS = ["tree", "atomic"]
SEMENTES = [1, 2, 3]

FASES = {
    "principal": (TAMANHOS, THREADS, METODOS, 1, "ramp", "timing"),
    "padding": ([2**18], [8], ["tree"], 0, "ramp", "timing"),
    "uniforme": ([2**18], [8], METODOS, 1, "uniform", "timing"),
    "o3": ([2**18], [4], METODOS, 1, "ramp", "o3"),
}


def combinacoes(fase="principal"):
    if fase == "dirigidos":
        fases = ("padding", "uniforme", "o3")
    elif fase == "completa":
        fases = tuple(FASES)
    else:
        fases = (fase,)

    for nome in fases:
        tamanhos, threads, metodos, pad, custo, cpu = FASES[nome]
        for n, b, p, metodo, semente in itertools.product(
            tamanhos, BLOCOS, threads, metodos, SEMENTES
        ):
            yield {
                "fase": nome,
                "n": n,
                "b": b,
                "p": p,
                "metodo": metodo,
                "pad": pad,
                "custo": custo,
                "semente": semente,
                "cpu": cpu,
            }


def comando(comb, pasta, sem_profiler):
    cmd = [
        str(RAIZ / "build/X86/gem5.opt"),
        "-d",
        str(pasta),
        str(RAIZ / "configs/projetos/p06/sistema_p06.py"),
    ]

    for opcao, valor in (
        ("size", comb["n"]),
        ("block", comb["b"]),
        ("threads", comb["p"]),
        ("method", comb["metodo"]),
        ("pad", comb["pad"]),
        ("cost", comb["custo"]),
        ("seed", comb["semente"]),
        ("cpu", comb["cpu"]),
        ("l2-size", "1MiB"),
    ):
        cmd.extend([f"--{opcao}", str(valor)])

    if sem_profiler:
        cmd.append("--no-profiler")

    cmd.append(str(RAIZ / "workloads/p06/bin/reduz"))
    return cmd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--sem-profiler", action="store_true")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument(
        "--fase",
        choices=[*FASES, "dirigidos", "completa"],
        default="principal",
        help="Seleciona o conjunto de experimentos",
    )
    ap.add_argument(
        "--saida",
        type=Path,
        help="Diretorio de resultados (padrao conforme a fase)",
    )
    ap.add_argument(
        "--retomar",
        action="store_true",
        help="Continua uma campanha existente sem repetir execucoes concluidas",
    )
    args = ap.parse_args()

    if args.timeout <= 0:
        ap.error("--timeout deve ser positivo")

    if args.listar:
        for comb in combinacoes(args.fase):
            print(json.dumps(comb, ensure_ascii=False))
        return

    raiz_resultados = RAIZ / "experimentos/p06/resultados"
    if args.fase in ("principal", "completa"):
        pasta_padrao = args.fase
    else:
        pasta_padrao = "dirigidos"

    saida = (args.saida or raiz_resultados / pasta_padrao).resolve()
    principal = (raiz_resultados / "principal").resolve()
    if args.fase != "principal" and (
        saida == principal or principal in saida.parents
    ):
        ap.error("Os resultados dirigidos nao devem ser gravados em principal")

    alteracoes = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=RAIZ,
        text=True,
    )
    if alteracoes.strip():
        raise SystemExit("Registre os fontes no Git antes da campanha.")

    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=RAIZ, text=True
    ).strip()

    binario = RAIZ / "workloads/p06/bin/reduz"
    if not binario.is_file():
        raise SystemExit("Compile com: make -C workloads/p06 instrumentado")

    resumo_binario = hashlib.sha256(binario.read_bytes()).hexdigest()

    if saida.exists():
        if not args.retomar:
            raise SystemExit(f"Pasta existente preservada: {saida}")
    elif args.retomar:
        raise SystemExit(f"Campanha inexistente: {saida}")
    else:
        saida.mkdir(parents=True)

    for comb in combinacoes(args.fase):
        nome = (
            f"{comb['fase']}"
            f"-n{comb['n']}"
            f"-b{comb['b']}"
            f"-p{comb['p']}"
            f"-{comb['metodo']}"
            f"-s{comb['semente']}"
        )
        pasta = saida / nome
        arquivo_meta = pasta / "execucao.json"
        cmd = comando(comb, pasta, args.sem_profiler)

        if pasta.exists():
            if not args.retomar:
                raise SystemExit(f"Execucao ja existente: {pasta}")

            if not arquivo_meta.is_file():
                raise SystemExit(f"Metadados ausentes: {pasta}")

            anterior = json.loads(arquivo_meta.read_text())

            if (
                anterior.get("fatores") != comb
                or anterior.get("commit") != commit
                or anterior.get("binario_sha256") != resumo_binario
                or anterior.get("sem_profiler") != args.sem_profiler
                or anterior.get("comando") != cmd
            ):
                raise SystemExit(f"Metadados incompatíveis: {pasta}")

            if anterior.get("concluida") and anterior.get("codigo_saida") == 0:
                if not (pasta / "stats.txt").is_file():
                    raise SystemExit(f"Estatisticas ausentes: {pasta}")
                if not (pasta / "console.txt").is_file():
                    raise SystemExit(f"Console ausente: {pasta}")

                print(f"Ignorando execucao concluida: {nome}", flush=True)
                continue

            print(f"Execucao incompleta encontrada: {nome}", flush=True)
            raise SystemExit(
                f"Verifique {pasta} antes de repetir. "
                "Nao sera sobrescrita automaticamente."
            )

        pasta.mkdir()
        meta = {
            "fatores": comb,
            "commit": commit,
            "binario_sha256": resumo_binario,
            "sem_profiler": args.sem_profiler,
            "comando": cmd,
            "concluida": False,
        }
        arquivo_meta = pasta / "execucao.json"
        arquivo_meta.write_text(json.dumps(meta, indent=2) + "\n")
        print(f"Executando {nome}", flush=True)

        with (pasta / "console.txt").open("w") as console:
            try:
                resultado = subprocess.run(
                    cmd,
                    cwd=RAIZ,
                    stdout=console,
                    stderr=subprocess.STDOUT,
                    timeout=args.timeout,
                )
            except subprocess.TimeoutExpired:
                raise SystemExit(f"Tempo excedido: {pasta}")

        meta["codigo_saida"] = resultado.returncode
        meta["concluida"] = resultado.returncode == 0
        arquivo_meta.write_text(json.dumps(meta, indent=2) + "\n")

        if resultado.returncode != 0:
            raise SystemExit(f"Falha na simulacao: {pasta}")

    print(f"Campanha executada. Falta extrair e validar: {saida}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as erro:
        sys.exit(str(erro))
