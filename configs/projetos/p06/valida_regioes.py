from decimal import Decimal

REGIOES = ("vetor", "parciais", "contador", "sinc", "outros")


def validar(valores, fatores):
    def contador(nome):
        if nome not in valores:
            raise ValueError(f"Contador ausente: {nome}")
        valor = Decimal(str(valores[nome]))
        if (
            not valor.is_finite()
            or valor < 0
            or valor != valor.to_integral_value()
        ):
            raise ValueError(f"Contador invalido: {nome}")
        return int(valor)

    def regiao(metrica, nome):
        return contador(f"system.profiler.{metrica}::{nome}")

    def total(metrica):
        return sum(regiao(metrica, nome) for nome in REGIOES)

    def iguais(metrica, esperado):
        observado = total(metrica)
        if observado != esperado:
            raise ValueError(
                f"Conservacao falhou em {metrica}: "
                f"regioes={observado}, global={esperado}"
            )

    p = fatores["p"]
    nomes_cpu = ["cpu"] if p == 1 else [f"cpu{i}" for i in range(p)]

    for metrica, global_nome in (
        ("l1Accesses", "demandAccesses"),
        ("l1Misses", "demandMisses"),
    ):
        esperado = sum(
            contador(f"system.{cpu}.dcache.{global_nome}::total")
            for cpu in nomes_cpu
        )
        iguais(metrica, esperado)

    for metrica, global_nome in (
        ("l2Accesses", "demandAccesses"),
        ("l2Misses", "demandMisses"),
    ):
        iguais(
            metrica,
            contador(f"system.l2cache.{global_nome}::total"),
        )

    prefixo = "system.tol2bus.snoopFanout::"
    if contador(prefixo + "underflows") or contador(prefixo + "overflows"):
        raise ValueError("Fanout fora dos buckets: referencia inexata")

    buckets = {
        int(nome[len(prefixo) :]): contador(nome)
        for nome in valores
        if nome.startswith(prefixo) and nome[len(prefixo) :].isdigit()
    }
    if not buckets:
        raise ValueError("Buckets de fanout ausentes")

    if sum(buckets.values()) != contador(prefixo + "samples"):
        raise ValueError("Histograma de fanout incompleto")

    iguais(
        "snoopsSent", sum(k * quantidade for k, quantidade in buckets.items())
    )

    for nome in ("pagesUnmapped", "overlaps"):
        if contador(f"system.profiler.{nome}") != 0:
            raise ValueError(f"{nome} deve ser zero")

    m = (fatores["n"] + fatores["b"] - 1) // fatores["b"]
    esperado = m if fatores["metodo"] == "atomic" else 0
    if regiao("atomics", "contador") != esperado:
        raise ValueError(f"atomics[contador] deve ser {esperado}")

    metricas = {}
    for nome in REGIOES:
        for metrica in (
            "l1Accesses",
            "l1Misses",
            "l2Accesses",
            "l2Misses",
            "l2Evictions",
            "atomics",
            "snoopsSent",
            "invSnoops",
            "c2cTransfers",
        ):
            metricas[f"{metrica}_{nome}"] = regiao(metrica, nome)

        for nivel in ("l1", "l2"):
            acessos = regiao(nivel + "Accesses", nome)
            faltas = regiao(nivel + "Misses", nome)
            if faltas > acessos:
                raise ValueError(f"Mais faltas que acessos: {nivel}, {nome}")
            metricas[f"{nivel}MissRate_{nome}"] = (
                faltas / acessos if acessos else ""
            )

        for metrica in ("snoopsSent", "invSnoops", "c2cTransfers"):
            metricas[f"{metrica}_por_mil_{nome}"] = (
                regiao(metrica, nome) * 1000 / fatores["n"]
            )

        if p == 1 and (
            regiao("invSnoops", nome) or regiao("c2cTransfers", nome)
        ):
            raise ValueError(f"Coerencia entre caches com P=1: {nome}")

    return metricas
