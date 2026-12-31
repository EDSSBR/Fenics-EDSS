# FeniCS-EDSS

Solver FEM baseado em FEniCSx (DOLFINx) para o ecossistema EDSS / FemEDSS.

## Objetivo

Oferecer o FEniCSx como terceira opção de solver (ao lado de CalculiX e OpenCourant), com execução isolada em Docker.

## Estrutura

```
Fenics-EDSS/
├── docker/
│   └── Dockerfile
├── examples/
│   └── poisson.py
├── scripts/
│   └── run_fenics.sh
├── docs/
├── tests/
├── docker-compose-general.yaml  # versionado
├── docker-compose.yaml         # local (gitignored)
├── README.md
└── .gitignore
```

## Ambientes

- **Nitro** (dev/test): `/run/media/valdir/MAIN/001_EDSS/GIT_PJR/FemEDSS/Fenics-EDSS`
- **Avell** (prod): `/home/valdir/000_VALDIR/00_CAE/FemEDSS/Fenics-EDSS`


## Docker Compose

- Shared: [`docker-compose-general.yaml`](docker-compose-general.yaml)
- Por máquina: `docker-compose.yaml` (gitignored)
- Detalhes da instalação: [docs/02_INSTALACAO.md](docs/02_INSTALACAO.md) (compose por máquina: [docs/historico/DOCKER_COMPOSE.md](docs/historico/DOCKER_COMPOSE.md))

```bash
docker compose -f docker-compose-general.yaml -f docker-compose.yaml build
docker compose -f docker-compose-general.yaml -f docker-compose.yaml run --rm fenicsx python3 /app/examples/poisson.py
```
## Uso rápido

```bash
# Build
docker compose build

# Executar exemplo Poisson
docker compose run --rm fenicsx python3 /app/examples/poisson.py
```

## Documentação

- Overview técnico (fluxo, maturidade, riscos): [docs/01_ARQUITETURA.md](docs/01_ARQUITETURA.md)
- Índice: [docs/00_README.md](docs/00_README.md)
## Solver a partir de .inp

Cada job informa o arquivo de entrada e o diretório de saída daquele job.
Se `--output-dir` for omitido, a saída continua em `/app/output`.

```bash
python3 /app/src/run_from_inp.py /job/input/caso.inp --output-dir /job/output
```

Formas aceitas da opção: `--output-dir DIR`, `--output-dir=DIR`, `-output DIR`, `-output=DIR`.
O diagnóstico segue `-debug=1`.

O solver grava `{nome}_{passo}.pvd`, `.pvtu` e `.vtu` somente nesse diretório
(na térmica, também `.xdmf`/`.h5`). As referências do `.pvd` para os `.vtu`
ficam relativas, para o zip da pasta abrir no ParaView. Não há limpeza nem
busca de arquivos em outras pastas.

### Jobs simultâneos

O `docker-compose.yaml` deste repositório não fixa `container_name`.
O FemEDSS-app deve subir um container por job, com o layout
`uploads/<CNPJ>/<id do usuário>/<id do job>/{input,output}`:

```bash
docker run --rm \
  -v "${FENICS_EDSS}:/app" \
  -v "${JOB}/input:/job/input:ro" \
  -v "${JOB}/output:/job/output" \
  edss/fenicsx:dev \
  python3 /app/src/run_from_inp.py /job/input/caso.inp --output-dir /job/output
```

Não reutilize um container de nome fixo (`docker exec fenicsx-edss`).
Dois jobs ao mesmo tempo precisam de diretórios de saída diferentes.
O contrato completo está em `docs/03_CONTRATO_INTEGRACAO_FEMEDSS.md`.

## Licença

Código da EDSS: [LICENSE](LICENSE), proprietária. Componentes de terceiros: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
