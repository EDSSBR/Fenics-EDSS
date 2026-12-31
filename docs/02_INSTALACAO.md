# 02 — Instalação e implantação do Fenics-EDSS

Procedimento para colocar o solver em qualquer máquina Linux com Docker. Referenciado em [01_ARQUITETURA.md](01_ARQUITETURA.md), seção 1. Todos os comandos abaixo foram conferidos nos arquivos do repositório (`docker/Dockerfile`, `docker-compose-general.yaml`, `src/job_io.py`) e no código da FemEDSS-app (`app/services/fenics_service.py`).

## 1. Pré-requisitos

| Item | Necessário | Observação |
|---|---|---|
| Sistema | Linux x86_64 com Docker Engine | O solver roda só dentro do container; nada é instalado no host além do Docker e do git. |
| Docker | `docker run` (e `docker compose` para uso interativo) | A FemEDSS-app chama `docker run` pelo socket do Docker. |
| git | para clonar o repositório | Remote: `https://github.com/EDSSBR/Fenics-EDSS.git` |
| Espaço | cerca de 5 GB para a imagem `edss/fenicsx:dev` | Tamanho medido na Nitro: 4,79 GB. |
| Opcional | imagem `ubuntu-calculix:condaforge-2.23` | Só para comparar com o CalculiX 2.23 (referência). Não é usada para resolver. |

## 2. Imagens Docker

### 2.1 `edss/fenicsx:dev` (solver)

O `docker/Dockerfile` parte de `dolfinx/dolfinx:stable` e só acrescenta `git`, `vim` e os exemplos:

```dockerfile
FROM dolfinx/dolfinx:stable
RUN apt-get update && apt-get install -y --no-install-recommends git vim && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY examples/ /app/examples/
```

A imagem validada é `edss/fenicsx:dev` com ID `5c15383e90df`, sem gmsh, desde 31/12/2026 10:45: Ubuntu 24.04, DOLFINx 0.11.0.post0, UFL 2026.1.0, Basix 0.11.0, FFCx 0.11.0, PETSc/SLEPc 3.25.1, MPICH 5.0.1, Python 3.12.3. É a mesma imagem na Nitro e na Avell desde 31/12/2026 10:45. Ela é igual a `edss/fenicsx:dev-nogmsh` e foi derivada da imagem anterior `33180f8f7f1d`. As imagens de rollback são `edss/fenicsx:dev-gmsh-20261231` na Nitro e `edss/fenicsx:pre-prod-20261231b` na Avell, ambas com ID `33180f8f7f1d` (com gmsh).

**Atenção:** a tag `dolfinx/dolfinx:stable` muda com o tempo. Reconstruir o Dockerfile hoje pode trazer outra versão do DOLFINx. Foi o que aconteceu na Avell: uma imagem de 11/12/2026 com DOLFINx 0.12 fazia um teste de contato aceitar um caso que devia ser recusado. Por isso, numa máquina nova, prefira **copiar a imagem validada**:

```bash
# na máquina que já tem a imagem validada (Nitro ou Avell)
docker save edss/fenicsx:dev | gzip > edss-fenicsx-dev-5c15383e90df.tar.gz
# na máquina nova
gunzip -c edss-fenicsx-dev-5c15383e90df.tar.gz | docker load
docker image inspect edss/fenicsx:dev --format '{{.Id}}'
```

O ID deve começar por `5c15383e90df`. Se não for possível copiar, construa a partir do repositório e **confira a versão** antes de usar:

```bash
docker build -f docker/Dockerfile -t edss/fenicsx:dev .
docker run --rm edss/fenicsx:dev python3 -c "import dolfinx; print(dolfinx.__version__)"
# esperado: 0.11.0.post0
```

Alternativa com Compose, a partir da raiz do repositório (o `docker-compose-general.yaml` define `build` com `docker/Dockerfile` e a imagem `edss/fenicsx:dev`):

```bash
docker compose -f docker-compose-general.yaml build
```

O `docker-compose.yaml` é local de cada máquina (caminhos absolutos) e não é versionado.

### Imagem sem gmsh (`edss/fenicsx:dev-nogmsh`)

O `docker/Dockerfile` constrói a imagem a partir de `dolfinx/dolfinx:stable`; o gmsh 4.15.2.dev1 vinha compilado nessa imagem base, em `/usr/local` (não havia pacote apt do gmsh). O Fenics-EDSS não usa o gmsh. Para remover o gmsh sem mudar a versão do DOLFINx, use o Dockerfile derivado, fixado no digest da imagem anterior `33180f8f7f1d` (guardada nas tags de rollback acima):

```bash
docker build --pull=false -f docker/Dockerfile.fenicsx-nogmsh -t edss/fenicsx:dev-nogmsh docker/
docker run --rm edss/fenicsx:dev-nogmsh python3 -c "import dolfinx; print(dolfinx.__version__)"
docker run --rm edss/fenicsx:dev-nogmsh python3 -c "import gmsh"   # deve falhar com ModuleNotFoundError
```

A máquina precisa ter a imagem de origem `33180f8f7f1d`. Depois, rode a suíte e o exemplo 0001 (seção 5) com `edss/fenicsx:dev-nogmsh`. A FemEDSS-app usa `edss/fenicsx:dev` por padrão; a troca dessa tag exige liberação do Valdir. Desde 31/12/2026 10:45, `edss/fenicsx:dev` é essa imagem sem gmsh (`5c15383e90df`). O gmsh continua nas camadas herdadas da imagem de origem; por isso, a imagem precisa ser consolidada antes de qualquer entrega a cliente. Ver [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

### 2.2 `ubuntu-calculix:condaforge-2.23` (referência)

Imagem de referência com o CalculiX 2.23 do conda-forge (`calculix=2.23=pl5321h92dc11e_8`), sobre Debian 12, ID `708c39745b9c` nas duas máquinas. O Dockerfile dela não está no repositório do Fenics-EDSS; leve-a por `docker save`/`docker load`, como acima. Uso típico, só para gerar referência:

```bash
docker run --rm -v "$PWD:/work" -w /work ubuntu-calculix:condaforge-2.23 ccx -i caso
```

## 3. Clone do repositório

```bash
git clone https://github.com/EDSSBR/Fenics-EDSS.git
cd Fenics-EDSS
git checkout dev        # desenvolvimento; produção usa main
git log -1 --oneline    # 68b066d em 31/12/2026
```

A imagem não copia `src/`: o código entra sempre por montagem do repositório em `/app`.

## 4. Montagem do código e execução pela CLI

Um job por container, com o `.inp` em `/job/input` (somente leitura) e a saída em `/job/output`:

```bash
mkdir -p /caminho/job/input /caminho/job/output
cp "examples/0001 - Beam_2elem/beam_2elem.inp" /caminho/job/input/
docker run --rm \
  -v "$PWD:/app" \
  -v /caminho/job/input:/job/input:ro \
  -v /caminho/job/output:/job/output \
  edss/fenicsx:dev \
  python3 /app/src/run_from_inp.py /job/input/beam_2elem.inp --output-dir /job/output
```

Sem `--output-dir`, a saída vai para `/app/output`.

Opções da CLI (`src/job_io.py`, texto de uso):

| Opção | Significado |
|---|---|
| `arquivo.inp` | `.inp` do job (obrigatório) |
| `--output-dir DIR`, `-output DIR` | diretório de saída do job (padrão `/app/output`) |
| `--profile fc` | restrições do perfil FC (C3D4, um passo); ver [06_PERFIL_FC.md](06_PERFIL_FC.md) |
| `--units mm-N-MPa-t-s` | sistema de unidades do deck (obrigatório com `--profile fc`) |
| `--solver lu\|cg-gamg\|auto` | LU (padrão), CG+GAMG ou automático; sem fallback |
| `--auto-lu-max-dofs N` | com `auto`: LU se houver menos de N graus de liberdade |
| `--rtol 1e-10` | tolerância do CG+GAMG (no máximo 1e-10) |
| `--restrictions JSON` | `element_types`, `max_steps`, `blocked_keywords` |
| `--parse-only` | valida o deck e para, sem resolver |
| `-debug=1` | diagnóstico no stdout |

Códigos de saída: `0` sucesso; `2` deck recusado antes do solve (não implementado ou restrito, D1) ou opção inválida; `3` falha durante a execução. Cada execução grava `run_manifest.json` e `run_status.json` na pasta de saída.

## 5. Validação pós-instalação

**Exemplo 0001** (o comando da seção 4). No `run_manifest.json` da saída, `u_max` deve ser `0.34241918876103955`:

```bash
grep -o '"u_max": [0-9.]*' /caminho/job/output/run_manifest.json
ls /caminho/job/output     # beam_2elem_1.pvd, .pvtu/.vtu, *_cell, *_RF, *_reactions.json, run_manifest.json, run_status.json
```

Valor conferido na Nitro em 31/12/2026 com a imagem `33180f8f7f1d` e o commit `68b066d`, e novamente na Nitro e na Avell com a imagem `5c15383e90df`.

**Suíte de testes** (517 testes em `68b066d`):

```bash
docker run --rm -v "$PWD:/app" -w /app edss/fenicsx:dev python3 -m pytest tests -q -p no:cacheprovider
# ou: docker run --rm -v "$PWD:/app" -w /app edss/fenicsx:dev python3 /app/tests/run_tests.py
```

A lista dos testes está em [07_TESTES.md](07_TESTES.md).

## 6. Integração com a FemEDSS-app

A FemEDSS-app monta o repositório do Fenics-EDSS em `/fenics` dentro do seu container e, para cada job, sobe um container novo com `docker run` pelo socket do Docker (`app/services/fenics_service.py`):

```bash
docker run --rm \
  -v "${FENICS_HOST_DIR}:/app" \
  -v "<job>/input:/job/input:ro" \
  -v "<job>/output:/job/output" \
  edss/fenicsx:dev \
  python3 /app/src/run_from_inp.py /job/input/<arquivo>.inp --output-dir /job/output \
  [--profile fc] --units ... --solver ... --rtol ...
```

- `FENICS_HOST_DIR` (no `.env` da app) é o caminho do Fenics-EDSS **no host**, porque o daemon do Docker resolve os volumes no host. Sem ele a app recusa o job.
- `FENICS_IMAGE` troca a imagem (padrão `edss/fenicsx:dev`).
- Perfil, unidades, solver, `rtol` e limites de CPU/memória/tempo vêm da configuração do job (YAML) ou das variáveis `FENICS_*`.
- O contrato completo está em [03_CONTRATO_INTEGRACAO_FEMEDSS.md](03_CONTRATO_INTEGRACAO_FEMEDSS.md).

As plataformas atuais (Nitro e Avell) estão descritas em [01_ARQUITETURA.md](01_ARQUITETURA.md), seção 7.
