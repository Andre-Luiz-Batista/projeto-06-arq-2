#!/usr/bin/env python3
"""Extrai e valida o nucleo fatorial e os dirigidos do P06 (TA2, secoes 3.8.3 e 15.10)."""
import argparse
import csv
import itertools
import json
import re
import shutil
import statistics
import tempfile
from collections import defaultdict
from decimal import (
    Decimal,
    InvalidOperation,
)
from pathlib import Path

REGIOES = ("vetor", "parciais", "contador", "sinc", "outros")
EVENTOS = (
    "l1Accesses",
    "l1Misses",
    "l2Accesses",
    "l2Misses",
    "l2Evictions",
    "atomics",
    "snoopsSent",
    "invSnoops",
    "c2cTransfers",
)
FATORES = ("n", "b", "p", "metodo", "pad", "custo", "semente", "cpu")
ESPERADAS = set(
    itertools.product(
        (2**15, 2**18, 2**20),
        tuple(4**k for k in range(8)),
        (1, 2, 4, 8),
        ("tree", "atomic"),
        (1,),
        ("ramp",),
        (1, 2, 3),
        ("timing",),
    )
)
FASES_DIRIGIDAS = {
    "padding": (8, ("tree",), 0, "ramp", "timing"),
    "uniforme": (8, ("tree", "atomic"), 1, "uniform", "timing"),
    "o3": (4, ("tree", "atomic"), 1, "ramp", "o3"),
}
ESPERADAS_DIRIGIDOS = {
    (2**18, b, p, metodo, pad, custo, semente, cpu): fase
    for fase, (p, metodos, pad, custo, cpu) in FASES_DIRIGIDAS.items()
    for b, metodo, semente in itertools.product(
        (4**k for k in range(8)), metodos, (1, 2, 3)
    )
}
INICIO = "---------- Begin Simulation Statistics ----------"
FIM = "---------- End Simulation Statistics   ----------"
PROF = "system.profiler."
# IC bilateral de 95%, tres sementes, dois graus de liberdade (Student).
T95 = 4.3026527299


def exige(condicao, mensagem):
    if not condicao:
        raise ValueError(mensagem)


def le_blocos(arquivo):
    """Le apenas blocos completos; o primeiro corresponde a ROI do reduz."""
    blocos = []
    atual = None
    with arquivo.open() as entrada:
        for linha in entrada:
            linha = linha.strip()
            if linha == INICIO:
                exige(atual is None, "Novo bloco antes do fim do anterior")
                atual = {}
            elif linha == FIM:
                exige(atual is not None, "Fim de bloco sem inicio")
                blocos.append(atual)
                atual = None
            elif atual is not None and linha and not linha.startswith("#"):
                campos = linha.split("#", 1)[0].split()
                if len(campos) >= 2:
                    nome, valor = campos[:2]
                    try:
                        Decimal(valor)
                    except InvalidOperation:
                        continue
                    exige(nome not in atual, f"Estatistica repetida: {nome}")
                    atual[nome] = valor
    exige(atual is None, "Ultimo bloco de estatisticas incompleto")
    exige(bool(blocos), "Nenhum bloco de estatisticas completo")
    return blocos


def numero(stats, nome):
    if nome not in stats:
        raise ValueError(f"Estatistica ausente: {nome}")
    valor = Decimal(stats[nome])
    exige(valor.is_finite(), f"Estatistica nao finita: {nome}")
    return valor


def conta(stats, nome):
    valor = numero(stats, nome)
    exige(
        valor >= 0 and valor == valor.to_integral_value(),
        f"Contador invalido: {nome} = {valor}",
    )
    return int(valor)


def igual(nome, observado, esperado):
    exige(
        observado == esperado,
        f"{nome}: observado={observado}, esperado={esperado}",
    )


def taxa(faltas, acessos):
    exige(faltas <= acessos, "Mais faltas que acessos")
    # Sem acessos, a taxa nao e definida. CSV recebe campo vazio, nao zero.
    return Decimal(faltas) / acessos if acessos else None


def extrai_metricas(stats, c):
    n, b, p = c["n"], c["b"], c["p"]
    m = (n + b - 1) // b
    ticks = conta(stats, "simTicks")
    freq = conta(stats, "simFreq")
    exige(ticks > 0 and freq > 0, "Tempo simulado invalido")
    cpus = ["system.cpu"] if p == 1 else [f"system.cpu{i}" for i in range(p)]
    dados = {
        "m": m,
        "simTicks": ticks,
        "simFreq": freq,
        "tempo_s": Decimal(ticks) / freq,
        "simInsts": conta(stats, "simInsts"),
    }
    vetores = {
        e: {r: conta(stats, f"{PROF}{e}::{r}") for r in REGIOES}
        for e in EVENTOS
    }
    matriz = {
        r: [
            conta(stats, f"{PROF}l1MissesByCore_{r}::core{i}")
            for i in range(p)
        ]
        for r in REGIOES
    }

    # Conservacao: comparar demanda com demanda, sem contar trafego extra.
    for evento, global_ in (
        (
            "l1Accesses",
            sum(
                conta(stats, f"{cpu}.dcache.demandAccesses::total")
                for cpu in cpus
            ),
        ),
        (
            "l1Misses",
            sum(
                conta(stats, f"{cpu}.dcache.demandMisses::total")
                for cpu in cpus
            ),
        ),
        ("l2Accesses", conta(stats, "system.l2cache.demandAccesses::total")),
        ("l2Misses", conta(stats, "system.l2cache.demandMisses::total")),
    ):
        igual(evento, sum(vetores[evento].values()), global_)
        dados[f"{evento}_total"] = global_
    for i, cpu in enumerate(cpus):
        igual(
            f"l1Misses core{i}",
            sum(matriz[r][i] for r in REGIOES),
            conta(stats, f"{cpu}.dcache.demandMisses::total"),
        )
    for r in REGIOES:
        igual(f"l1MissesByCore {r}", sum(matriz[r]), vetores["l1Misses"][r])

    # O contador tol2bus.snoops nao e o numero de entregas as L1.
    # A soma ponderada do histograma de fanout mede essas entregas.
    prefixo = "system.tol2bus.snoopFanout::"
    buckets = {
        int(k[len(prefixo) :]): conta(stats, k)
        for k in stats
        if k.startswith(prefixo) and k[len(prefixo) :].isdigit()
    }
    exige(bool(buckets), "Histograma de fanout ausente")
    igual("fanout underflows", conta(stats, prefixo + "underflows"), 0)
    igual("fanout overflows", conta(stats, prefixo + "overflows"), 0)
    igual(
        "fanout amostras",
        sum(buckets.values()),
        conta(stats, prefixo + "samples"),
    )
    igual(
        "snoopsSent",
        sum(vetores["snoopsSent"].values()),
        sum(k * v for k, v in buckets.items()),
    )

    igual(
        "atomics[contador]",
        vetores["atomics"]["contador"],
        m if c["metodo"] == "atomic" else 0,
    )
    for r in REGIOES:
        exige(
            vetores["invSnoops"][r] <= vetores["snoopsSent"][r],
            f"Mais invalidacoes que snoops: {r}",
        )
        if p == 1:
            for e in ("invSnoops", "c2cTransfers"):
                igual(f"{e}[{r}], P=1", vetores[e][r], 0)
        for e in EVENTOS:
            dados[f"{e}_{r}"] = vetores[e][r]
        for nivel in ("l1", "l2"):
            dados[f"{nivel}MissRate_{r}"] = taxa(
                vetores[f"{nivel}Misses"][r], vetores[f"{nivel}Accesses"][r]
            )
        for e in ("snoopsSent", "invSnoops", "c2cTransfers"):
            dados[f"{e}_por_mil_{r}"] = Decimal(1000 * vetores[e][r]) / n
    for e in EVENTOS:
        dados[f"{e}_total"] = sum(vetores[e].values())
    for e in ("regionsDefined", "pagesMapped", "pagesUnmapped", "overlaps"):
        dados[e] = conta(stats, PROF + e)
    igual("pagesUnmapped na ROI", dados["pagesUnmapped"], 0)
    igual("overlaps na ROI", dados["overlaps"], 0)
    # Esses contadores podem ter sido zerados por m5_reset_stats depois
    # das declaracoes; zeros nao provam que o mapeamento inicial foi correto.
    dados["validacao_mapeamento_inicial"] = "NAO_VERIFICAVEL_PELA_ROI"
    return dados, matriz


def verifica_console(arquivo, c):
    m = (c["n"] + c["b"] - 1) // c["b"]
    padrao = (
        rf"^N={c['n']} B={c['b']} P={c['p']} M={m} "
        rf"metodo={c['metodo']} soma=(\d+) referencia=(\d+) OK$"
    )
    resultados = re.findall(padrao, arquivo.read_text(), re.MULTILINE)
    exige(
        len(resultados) == 1 and resultados[0][0] == resultados[0][1],
        "Verificacao funcional falhou (linha OK ausente ou soma divergente)",
    )
    return resultados[0]


def chave_base(r):
    return tuple(r[k] for k in FATORES if k != "p")


def calcula_speedup(linhas):
    bases = {chave_base(r): r["tempo_s"] for r in linhas if r["p"] == 1}
    for r in linhas:
        base = bases.get(chave_base(r))
        # Nao usar uma referencia com outro padding, custo ou CPU.
        r["speedup"] = base / r["tempo_s"] if base is not None else None


def resumo_ic(valores):
    exige(len(valores) == 3, "Esperadas tres sementes por configuracao")
    valores = [float(v) for v in valores]
    media = statistics.mean(valores)
    dp = statistics.stdev(valores)
    margem = T95 * dp / (3**0.5)
    return media, dp, media - margem, media + margem


def agrega(linhas):
    grupos = defaultdict(list)
    fatores = tuple(k for k in FATORES if k != "semente")
    for r in linhas:
        grupos[tuple(r[k] for k in fatores)].append(r)
    resumo = []
    for chave, grupo in sorted(grupos.items()):
        igual("sementes", sorted(r["semente"] for r in grupo), [1, 2, 3])
        linha = dict(zip(fatores, chave))
        linha["repeticoes"] = len(grupo)
        for metrica in ("tempo_s", "speedup"):
            valores = [r[metrica] for r in grupo]
            if all(v is None for v in valores):
                medidas = (None,) * 4
            else:
                exige(
                    all(v is not None for v in valores),
                    f"Referencias parciais para {metrica}",
                )
                medidas = resumo_ic(valores)
            for sufixo, v in zip(
                ("media", "dp", "ic95_inf", "ic95_sup"), medidas
            ):
                linha[f"{metrica}_{sufixo}"] = v
        resumo.append(linha)
    grupos_b = defaultdict(list)
    fatores_b = tuple(k for k in fatores if k != "b")
    for r in resumo:
        grupos_b[tuple(r[k] for k in fatores_b)].append(r)
    otimos = []
    for chave, grupo in sorted(grupos_b.items()):
        melhor = min(grupo, key=lambda r: (r["tempo_s_media"], r["b"]))
        fundo = sorted(
            r["b"]
            for r in grupo
            if r["tempo_s_ic95_inf"] <= melhor["tempo_s_ic95_sup"]
            and r["tempo_s_ic95_sup"] >= melhor["tempo_s_ic95_inf"]
        )
        empatados = sorted(
            r["b"]
            for r in grupo
            if r["tempo_s_media"] == melhor["tempo_s_media"]
        )
        otimos.append(
            {
                **dict(zip(fatores_b, chave)),
                "b_otimo_medido": melhor["b"],
                "tempo_s_media": melhor["tempo_s_media"],
                "tempo_s_ic95_inf": melhor["tempo_s_ic95_inf"],
                "tempo_s_ic95_sup": melhor["tempo_s_ic95_sup"],
                "b_fundo_u": ";".join(map(str, fundo)),
                "b_minimos_empatados": ";".join(map(str, empatados)),
            }
        )
    return resumo, otimos


def grava_csv(destino, linhas):
    with destino.open("w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(
            arquivo, fieldnames=list(linhas[0]), lineterminator="\n"
        )
        escritor.writeheader()
        escritor.writerows(linhas)


def identidade_principal(arquivo):
    """Confere a tabela principal previamente validada, sem reextraí-la."""
    with arquivo.open(newline="", encoding="utf-8") as entrada:
        linhas = list(csv.DictReader(entrada))
    igual("registros principais", len(linhas), len(ESPERADAS))
    chaves, identidades = set(), set()
    for r in linhas:
        exige(
            r["fase"] == "principal"
            and r["funcional"] == "OK"
            and r["validacao_regioes"] == "OK"
            and r["sem_profiler"] == "False",
            "Tabela principal sem validacao ou sem perfilador",
        )
        chave = tuple(
            int(r[k]) if k in ("n", "b", "p", "pad", "semente") else r[k]
            for k in FATORES
        )
        exige(
            chave in ESPERADAS and chave not in chaves,
            "Configuracao principal inesperada ou repetida",
        )
        chaves.add(chave)
        identidades.add((r["commit"], r["binario_sha256"]))
    igual("matriz principal", chaves, ESPERADAS)
    igual("identidades principais", len(identidades), 1)
    return next(iter(identidades))


def verifica_l2(meta):
    cmd = meta["comando"]
    exige(cmd.count("--l2-size") == 1, "Opcao --l2-size ausente ou repetida")
    i = cmd.index("--l2-size")
    exige(i + 1 < len(cmd) and cmd[i + 1] == "1MiB", "L2 diferente de 1MiB")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raiz", type=Path, required=True)
    ap.add_argument("--csv", type=Path, required=True)
    ap.add_argument(
        "--fase", choices=("principal", "dirigidos"), default="principal"
    )
    ap.add_argument(
        "--principal-csv",
        type=Path,
        help="Tabela principal validada (obrigatoria para dirigidos)",
    )
    args = ap.parse_args()
    dirigidos = args.fase == "dirigidos"
    if dirigidos and args.principal_csv is None:
        ap.error("--fase dirigidos exige --principal-csv")
    if not dirigidos and args.principal_csv is not None:
        ap.error("--principal-csv somente se aplica aos dirigidos")
    esperadas = (
        ESPERADAS_DIRIGIDOS
        if dirigidos
        else dict.fromkeys(ESPERADAS, "principal")
    )
    arquivos = sorted(args.raiz.glob("*/execucao.json"))
    igual("numero de execucoes", len(arquivos), len(esperadas))
    linhas, chaves, identidades = [], set(), set()
    destinos = [
        args.csv,
        args.raiz / "contadores_roi.csv",
        args.csv.with_name(args.csv.stem + "_por_core.csv"),
        args.csv.with_name(args.csv.stem + "_resumo.csv"),
        args.csv.with_name(args.csv.stem + "_b_otimo.csv"),
    ]
    exige(
        len({p.resolve() for p in destinos}) == len(destinos),
        "Destinos CSV coincidentes",
    )
    if dirigidos:
        # Preserva as tabelas existentes, inclusive as do nucleo fatorial.
        exige(
            not any(p.exists() for p in destinos),
            "CSV de destino ja existe; preserve-o ou escolha outro destino",
        )
        commit_principal, hash_principal = identidade_principal(
            args.principal_csv
        )
    # Nao publicar CSV parcial se alguma verificacao falhar.
    with tempfile.TemporaryDirectory(prefix="extrai-p06-") as temp:
        tmp = [Path(temp) / f"{i}.csv" for i in range(len(destinos))]
        with tmp[1].open("w", newline="", encoding="utf-8") as arq_raw, tmp[
            2
        ].open("w", newline="", encoding="utf-8") as arq_core:
            raw = csv.writer(arq_raw, lineterminator="\n")
            core = csv.writer(arq_core, lineterminator="\n")
            raw.writerow(["execucao", "estatistica", "valor"])
            core.writerow(["execucao", *FATORES, "regiao", "core", "l1Misses"])
            for i, arquivo in enumerate(arquivos, 1):
                pasta = arquivo.parent
                try:
                    meta = json.loads(arquivo.read_text())
                    exige(
                        meta["concluida"] is True
                        and meta["codigo_saida"] == 0,
                        "Execucao incompleta ou falha",
                    )
                    exige(
                        meta["sem_profiler"] is False,
                        "Execucao sem perfilador",
                    )
                    c = meta["fatores"]
                    chave = tuple(c[k] for k in FATORES)
                    exige(
                        chave in esperadas and c["fase"] == esperadas[chave],
                        "Fatores inesperados",
                    )
                    if dirigidos:
                        verifica_l2(meta)
                        igual(
                            "SHA256 de reduz em relacao ao principal",
                            meta["binario_sha256"],
                            hash_principal,
                        )
                    exige(chave not in chaves, "Configuracao repetida")
                    chaves.add(chave)
                    identidades.add((meta["commit"], meta["binario_sha256"]))
                    exige(
                        len(identidades) == 1,
                        "Commits ou workloads diferentes",
                    )
                    soma, referencia = verifica_console(
                        pasta / "console.txt", c
                    )
                    blocos = le_blocos(pasta / "stats.txt")
                    exige(
                        len(blocos) == 2,
                        f"Esperados dois blocos; encontrados {len(blocos)}",
                    )
                    roi = blocos[0]
                    metricas, matriz = extrai_metricas(roi, c)
                    linhas.append(
                        {
                            **{k: c[k] for k in FATORES},
                            "execucao": pasta.name,
                            "fase": c["fase"],
                            "commit": meta["commit"],
                            "binario_sha256": meta["binario_sha256"],
                            "sem_profiler": meta["sem_profiler"],
                            "soma": soma,
                            "referencia": referencia,
                            "funcional": "OK",
                            "validacao_regioes": "OK",
                            "evidencia": str(pasta.resolve()),
                            **metricas,
                        }
                    )
                    raw.writerows((pasta.name, k, v) for k, v in roi.items())
                    for regiao in REGIOES:
                        for cpu, faltas in enumerate(matriz[regiao]):
                            core.writerow(
                                [pasta.name, *chave, regiao, cpu, faltas]
                            )
                except (
                    ValueError,
                    KeyError,
                    OSError,
                    ArithmeticError,
                ) as erro:
                    raise SystemExit(f"{pasta}: {erro}") from erro
                if i % 48 == 0:
                    print(f"Validadas: {i}/{len(arquivos)}", flush=True)
        igual("matriz experimental", chaves, set(esperadas))
        linhas.sort(key=lambda r: tuple(r[k] for k in FATORES))
        calcula_speedup(linhas)
        resumo, otimos = agrega(linhas)
        igual("configuracoes agregadas", len(resumo), 40 if dirigidos else 192)
        igual("grupos de B otimo", len(otimos), 5 if dirigidos else 24)
        if dirigidos:
            exige(
                all(r["speedup"] is None for r in linhas),
                "Referencia P=1 inesperada nos dirigidos",
            )
        grava_csv(tmp[0], linhas)
        grava_csv(tmp[3], resumo)
        grava_csv(tmp[4], otimos)
        for origem, destino in zip(tmp, destinos):
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origem, destino)
    print(
        f"{len(arquivos)} execucoes: verificacoes funcionais e conservativas passaram."
    )
    if dirigidos:
        commit_dirigidos, _ = next(iter(identidades))
        print("SHA256 do workload igual ao da campanha principal.")
        print(f"Commit principal: {commit_principal}")
        print(f"Commit dirigidos: {commit_dirigidos}")
        print(
            "Identidade do gem5.opt entre campanhas nao verificavel pelos metadados."
        )
        print(
            "Speedup dos dirigidos: vazio por ausencia de referencia P=1 equivalente."
        )
    print(
        "Mapeamento inicial das paginas: nao comprovado pelos contadores da ROI."
    )
    for destino in destinos:
        print(f"Gerado: {destino}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, ArithmeticError) as erro:
        raise SystemExit(str(erro)) from erro
