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


def combinacoes():
    for b, p, metodo in itertools.product(
        (BLOCOS[3], BLOCOS[5]), (THREADS[0], THREADS[2]), METODOS
    ):
        yield {
            "n": TAMANHOS[0],
            "b": b,
            "p": p,
            "metodo": metodo,
            "pad": 1,
            "custo": "ramp",
            "semente": SEMENTES[0],
            "cpu": "timing",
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
        "--saida",
        type=Path,
        default=RAIZ / "experimentos/p06/resultados/piloto",
    )
    args = ap.parse_args()

    if args.timeout <= 0:
        ap.error("--timeout deve ser positivo")

    if args.listar:
        for comb in combinacoes():
            print(json.dumps(comb, ensure_ascii=False))
        return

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
    saida = args.saida.resolve()

    if saida.exists():
        raise SystemExit(f"Pasta existente preservada: {saida}")

    saida.mkdir(parents=True)

    for comb in combinacoes():
        nome = f"{comb['metodo']}-p{comb['p']}-b{comb['b']}"
        pasta = saida / nome
        pasta.mkdir()
        cmd = comando(comb, pasta, args.sem_profiler)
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
