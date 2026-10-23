import itertools
import subprocess
from pathlib import Path


def main():
    binario = Path(__file__).resolve().parent / "bin" / "reduz-nativo"

    if not binario.is_file():
        raise SystemExit("Compile primeiro com: make -C workloads/p06 nativo")

    total = 0

    for n in (1, 17, 257):
        blocos = sorted({1, 7, 64, n, n + 1})

        for bloco, threads, metodo, pad, custo in itertools.product(
            blocos,
            (1, 2, 4, 8),
            ("tree", "atomic"),
            (0, 1),
            ("uniform", "ramp"),
        ):
            comando = [
                str(binario),
                str(n),
                str(bloco),
                str(threads),
                metodo,
                str(pad),
                custo,
                "1",
            ]

            try:
                resultado = subprocess.run(
                    comando,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
            except subprocess.TimeoutExpired:
                raise SystemExit("TRAVAMENTO: " + " ".join(comando))

            if (
                resultado.returncode != 0
                or not resultado.stdout.strip().endswith(" OK")
            ):
                print("FALHA:", " ".join(comando))
                print(resultado.stdout)
                print(resultado.stderr)
                raise SystemExit(1)

            total += 1

    print(f"OK: {total} execucoes passaram")


if __name__ == "__main__":
    main()
