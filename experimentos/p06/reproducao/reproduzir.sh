#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 ]]; then
  printf 'Uso: bash %s /caminho/para/o/clone-do-projeto-6\n' "$0" >&2
  exit 2
fi

pacote="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
repo="$(cd -- "$1" && pwd -P)"
cd "$repo"

experimentos=experimentos/p06
campanha=configs/projetos/p06/campanha_p06.py
config=configs/projetos/p06/sistema_p06.py
extrator=configs/projetos/p06/extrai_p06.py
gem5=build/X86/gem5.opt
calibra=workloads/p06/bin/calibra

if [[ ! -f "$campanha" || ! -f "$config" ]]; then
  printf 'O caminho precisa apontar para a raiz do repositório do Projeto 6.\n' >&2
  exit 2
fi
if [[ -n "$(git status --porcelain)" ]]; then
  printf 'Use uma cópia de trabalho limpa para registrar o commit das execuções.\n' >&2
  exit 2
fi

previsores=(extrai_barreiras.py preve_timing.py preve_o3.py)
graficos=(grafico_tempo.py grafico_speedup.py grafico_snoops_invalidacao.py
          grafico_b_otimo.py grafico_l1_padding.py)
for arquivo in "$extrator" "${graficos[@]/#/$pacote/}" \
               "${previsores[@]/#/$experimentos/}"; do
  if [[ ! -f "$arquivo" ]]; then
    printf 'Arquivo ausente: %s\n' "$arquivo" >&2
    exit 2
  fi
done

for ferramenta in scons make g++ m4 python3; do
  if ! command -v "$ferramenta" >/dev/null; then
    printf 'Ferramenta ausente: %s\n' "$ferramenta" >&2
    exit 2
  fi
done
python3 -c 'import matplotlib, pandas'
export MPLBACKEND=Agg

inicio=$SECONDS
mkdir -p "$experimentos/resultados"
saida="$(mktemp -d "$repo/$experimentos/resultados/reproducao-XXXXXXXX")"
mkdir -p "$saida"/{resultados,tabelas,figuras}
printf 'Saídas da reprodução: %s\n' "$saida"

{
  date -Iseconds
  git rev-parse HEAD
  git rev-parse 'v25.1.0.0^{commit}'
  uname -srm
  lscpu
  free -h
  g++ --version
  scons --version
  python3 --version
  python3 -c 'import matplotlib, pandas; print("pandas", pandas.__version__); print("matplotlib", matplotlib.__version__)'
} > "$saida/versoes.txt"

printf 'Compilando o gem5 e os programas simulados.\n'
scons "$gem5" -j"${JOBS:-2}" > "$saida/build-gem5.log" 2>&1
scons -C util/m5 build/x86/out/m5 > "$saida/build-libm5.log" 2>&1
make -C workloads/p06 instrumentado calibra > "$saida/build-workloads.log" 2>&1
sha256sum "$gem5" workloads/p06/bin/reduz "$calibra" >> "$saida/versoes.txt"

executa_calibracao() {
  local nome=$1 cpu=$2 threads=$3 modo=$4 tamanho=$5
  shift 5
  local pasta="$saida/resultados/$nome"
  mkdir -p "$pasta"
  "$gem5" -d "$pasta" "$config" \
    --size "$tamanho" --block 1 --threads "$threads" \
    --cpu "$cpu" --cost ramp --seed 1 --l2-size 1MiB \
    --no-profiler --calibra-modo "$modo" "$@" "$calibra" \
    > "$pasta/console.txt" 2>&1
}

printf 'Calibrando a TimingSimpleCPU e a O3.\n'
for p in 1 2 4 8; do
  executa_calibracao "calibra-barreira-p$p-r10000" timing "$p" barreira 1 \
    --calibra-repeticoes 10000
  for modo in parciais atomico-local; do
    for m in "$((64*p))" "$((256*p))"; do
      executa_calibracao "custo-isolado-$modo-p$p-m$m" timing "$p" "$modo" 1 \
        --calibra-blocos "$m"
    done
  done
done
executa_calibracao calibra-atomicos-p2-r10000 timing 2 atomicos 1 \
  --calibra-repeticoes 10000
for n in 32768 262144 1048576; do
  executa_calibracao "calibra-local-ramp-n$n-retomada" timing 1 local "$n" \
    --calibra-repeticoes 10
done

executa_calibracao calibra-o3-local-n262144 o3 1 local 262144 \
  --calibra-repeticoes 10
executa_calibracao calibra-o3-barreira-p4 o3 4 barreira 1 \
  --calibra-repeticoes 10000
executa_calibracao calibra-o3-atomicos-p2 o3 2 atomicos 1 \
  --calibra-repeticoes 10000
for modo in parciais atomico-local; do
  for m in 256 1024; do
    executa_calibracao "calibra-o3-$modo-p4-m$m" o3 4 "$modo" 1 \
      --calibra-blocos "$m"
  done
done
cp "${previsores[@]/#/$experimentos/}" "$saida/"
for script in "${previsores[@]}"; do
  python3 "$saida/$script"
done

printf 'Executando as campanhas principal e dirigida.\n'
for fase in principal dirigidos; do
  python3 "$campanha" --fase "$fase" --saida "$saida/resultados/$fase" \
    | tee "$saida/campanha-$fase.log"
done

principal="$saida/tabelas/principal.csv"
python3 "$extrator" --fase principal \
  --raiz "$saida/resultados/principal" --csv "$principal"
python3 "$extrator" --fase dirigidos \
  --raiz "$saida/resultados/dirigidos" --principal-csv "$principal" \
  --csv "$saida/tabelas/dirigidos.csv"

printf 'Gerando os cinco gráficos.\n'
cp "${graficos[@]/#/$pacote/}" "$saida/tabelas/"
for script in "${graficos[@]}"; do
  python3 "$saida/tabelas/$script"
done

for figura in tempo_por_bloco speedup_por_threads snoops_invalidacao_por_bloco \
              b_otimo_medido_previsto faltas_l1_padding; do
  mv "$saida/tabelas/$figura.pdf" "$saida/figuras/"
done
printf 'duracao_total_s=%s\n' "$((SECONDS - inicio))" >> "$saida/versoes.txt"
printf 'Reprodução concluída. Figuras em %s/figuras\n' "$saida"
