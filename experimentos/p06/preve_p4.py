import csv
from pathlib import Path


def main():
    p = 4
    cb = 65.0265e-9
    tx = 17.0082e-9

    cp = (
        p
        * ((675975500 - 663212000) - (701306500 - 690062000) - 2 * 65026.5)
        / (128 - 32)
        / 1e12
    )

    custos_atomicos = (
        p * (690206000 - 690062000) / 32 / 1e12,
        p * (663973500 - 663212000) / 128 / 1e12,
    )

    medidas = (
        (32768, 31477760500),
        (262144, 271775961500),
        (1048576, 1087150361000),
    )

    blocos = [4**k for k in range(8)]
    linhas = []

    for n, ticks in medidas:
        w = ticks / 1e12 / 10

        for metodo, ca in (
            ("tree", None),
            ("atomic", custos_atomicos[0]),
            ("atomic", custos_atomicos[1]),
        ):

            def tempo(b):
                m = (n + b - 1) // b
                local = (w / p) * (1 + (p - 1) / m)

                if metodo == "tree":
                    return local + (m / p) * cp + (m - 1).bit_length() * cb

                return max(local + (m / p) * ca, m * tx)

            b = min(blocos, key=tempo)
            linhas.append(
                {
                    "cpu": "TimingSimpleCPU",
                    "p": p,
                    "n": n,
                    "metodo": metodo,
                    "w_ms": f"{w * 1e3:.8f}",
                    "cp_ns": f"{cp * 1e9:.8f}",
                    "ca_ns": "" if ca is None else f"{ca * 1e9:.8f}",
                    "cb_ns": f"{cb * 1e9:.8f}",
                    "tx_ns": f"{tx * 1e9:.8f}",
                    "b_previsto": b,
                    "tempo_previsto_us": f"{tempo(b) * 1e6:.6f}",
                    "status": "preliminar_p4",
                }
            )

    destino = Path(__file__).resolve().parent / "tabelas" / "previsoes_p4.csv"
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
