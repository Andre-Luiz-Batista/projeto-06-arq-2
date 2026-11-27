# Reprodução do Projeto 6

No WSL ou Linux, use um clone limpo com o extrator versionado que aceita
`--fase dirigidos` (commit `35d0fd7f88bea76f4a11eda6ba32ba9519bd5f5a`
ou posterior) e a tag-base `v25.1.0.0`.

Com as dependências de compilação do gem5 instaladas, disponibilize
`pandas` e `matplotlib` para o mesmo `python3` usado no terminal.
A partir da raiz do repositório, execute:

```bash
bash experimentos/p06/reproducao/reproduzir.sh .
```

Também é possível chamar o roteiro de uma cópia do pacote extraída fora
do clone, passando o caminho do repositório como primeiro argumento.

O roteiro compila o gem5 X86, a libm5 e os programas `reduz` e `calibra`.
Depois executa as calibrações e calcula as previsões, executa os 576 casos
principais e os 120 dirigidos, extrai os CSVs e gera os cinco gráficos.

Cada execução cria seu próprio diretório em
`experimentos/p06/resultados/reproducao-*/`. A pasta contém `resultados/`
com as saídas brutas, `tabelas/` com os CSVs, `figuras/` com os PDFs e
`versoes.txt` com o commit, o ambiente, os hashes e o tempo total.
Para alterar o paralelismo da compilação, anteponha `JOBS=4` ao comando.

Os argumentos de calibração foram reconstruídos a partir de
`sistema_p06.py`, `extrai_barreiras.py`, `preve_timing.py` e
`preve_o3.py`. A semente da fase local foi definida como 1. O roteiro
precisa ser executado no ambiente com o gem5 compilável para conferir as
previsões e registrar a duração. Os CSVs da entrega fornecem a referência
para essa comparação.
