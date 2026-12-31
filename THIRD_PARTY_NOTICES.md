# Avisos de terceiros — Fenics-EDSS

O código próprio da EDSS no Fenics-EDSS é regido pela licença proprietária em [LICENSE](LICENSE). Os componentes abaixo pertencem a seus respectivos autores e continuam regidos pelas próprias licenças. Dados levantados em 31/12/2026 na imagem `33180f8f7f1d` e na imagem derivada dela, que também tem a tag `edss/fenicsx:dev-nogmsh` e é a atual `edss/fenicsx:dev` (`5c15383e90df`, sem gmsh, desde 31/12/2026 10:45), e na imagem `ubuntu-calculix:condaforge-2.23`.

Os textos da LGPL-3.0, da GPL-3.0 (incorporada pela LGPL-3.0) e da GPL-2.0 estão em [licenses/](licenses/).

## Componentes

| Componente | Versão | Licença (SPDX) | Uso no Fenics-EDSS | Fonte upstream | Obrigações |
|---|---|---|---|---|---|
| DOLFINx | 0.11.0.post0 | LGPL-3.0-or-later | biblioteca importada | https://github.com/FEniCS/dolfinx | entregar o texto da licença; permitir modificar e substituir a biblioteca; fornecer o código-fonte da versão exata ou oferta escrita |
| FFCx | 0.11.0 | LGPL-3.0-or-later | biblioteca importada | https://github.com/FEniCS/ffcx | idem DOLFINx; o cabeçalho `ufcx.h` é Unlicense |
| UFL | 2026.1.0 | LGPL-3.0-or-later | biblioteca importada | https://github.com/FEniCS/ufl | idem DOLFINx |
| Basix | 0.11.0 | MIT | biblioteca importada | https://github.com/FEniCS/basix | manter o aviso de copyright e a licença |
| PETSc | 3.25.1 | BSD-2-Clause | biblioteca usada por DOLFINx e petsc4py | https://gitlab.com/petsc/petsc | manter o aviso de copyright e a licença |
| petsc4py | 3.25.1 | BSD-2-Clause | biblioteca importada | https://gitlab.com/petsc/petsc | manter o aviso de copyright e a licença |
| SLEPc | 3.25.1 | BSD-2-Clause | biblioteca usada por slepc4py | https://gitlab.com/slepc/slepc | manter o aviso de copyright e a licença |
| slepc4py | 3.25.1 | BSD-2-Clause | biblioteca importada | https://gitlab.com/slepc/slepc | manter o aviso de copyright e a licença |
| mpi4py | 4.1.2 | BSD-3-Clause | biblioteca importada | https://github.com/mpi4py/mpi4py | manter o aviso de copyright e a licença |
| NumPy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | biblioteca importada | https://github.com/numpy/numpy | manter os avisos de copyright e as licenças |
| SciPy | 1.17.1 | BSD (metadados; identificador SPDX não declarado) | biblioteca importada | https://github.com/scipy/scipy | manter o aviso de copyright e a licença |
| pytest | 9.0.3 | MIT | biblioteca importada somente pelos testes | https://github.com/pytest-dev/pytest | manter o aviso de copyright e a licença |
| MPICH | 5.0.1 | licença permissiva do MPICH, estilo BSD (SPDX `mpich2`); texto em [licenses/MPICH-COPYRIGHT.txt](licenses/MPICH-COPYRIGHT.txt) | biblioteca usada por mpi4py e DOLFINx | https://github.com/pmodels/mpich (tag `v5.0.1`) | manter o aviso de copyright, a licença e a isenção de responsabilidade |
| gmsh | 4.15.2.dev1 | GPL-2.0-or-later | não usado pelo Fenics-EDSS; **removido** da imagem atual `edss/fenicsx:dev` (`5c15383e90df`); ainda presente na `33180f8f7f1d` guardada para rollback (`edss/fenicsx:dev-gmsh-20261231` na Nitro e `edss/fenicsx:pre-prod-20261231b` na Avell) | https://gmsh.info/ | entregar somente a imagem sem gmsh; ver a observação sobre as camadas da imagem abaixo |
| CalculiX (CCX) | 2.23 | GPL-2.0 (o pacote conda-forge declara `GPL-2.0-or-later`) | processo externo, em imagem separada, usado só como referência | http://www.calculix.de/ | não faz parte da entrega ao cliente (decisão de 31/12/2026); não incorporar código do CCX ao solver |
| Exemplos e testes do CalculiX | 2.23 | GPL-2.0 | casos de teste e validação em `examples/` e `tests/fixtures/` | http://www.calculix.de/ (`ccx_2.23.test.tar.bz2`) | manter o aviso e o texto da GPL-2.0 e oferecer o fonte, que são os próprios arquivos |
| Ubuntu | 24.04.4 LTS | várias, conforme cada pacote | sistema base, só presente na imagem | https://ubuntu.com/ | manter os arquivos `/usr/share/doc/*/copyright` e fornecer o fonte dos pacotes GPL/LGPL |

A imagem base também contém outros pacotes Python (por exemplo matplotlib, IPython e numba) e bibliotecas nativas (HDF5, ADIOS2, entre outras) que o Fenics-EDSS não importa. Ao distribuir a imagem, incluir também os avisos desses componentes.

**Camadas da imagem Docker.** A remoção do gmsh em `docker/Dockerfile.fenicsx-nogmsh` oculta os arquivos, mas o gmsh continua nas camadas herdadas da imagem de origem `33180f8f7f1d`. Quem receber a imagem derivada por `docker save` pode recuperar essas camadas. Antes de entregar a imagem a um cliente, consolidar a imagem numa cópia sem as camadas antigas ou fornecer também o código-fonte do gmsh.

## Exemplos da distribuição do CalculiX

Os decks copiados do CalculiX, com os arquivos complementares e os resultados de referência, são **GPL-2.0**, de autoria dos autores do CalculiX, e são usados como casos de teste e validação. Eles continuam no repositório e na entrega.

Comparação feita com o pacote oficial `ccx_2.23.test.tar.bz2` (sha256 `be2259fd9a7b990d0453b30708e1b05f2cd4b6df4a90fa96f0e4abd1ae7beaa0`), o mesmo registrado em [docs/05_CATALOGO_EXEMPLOS_CARTAS.md](docs/05_CATALOGO_EXEMPLOS_CARTAS.md):

| Grupo | Resultado |
|---|---|
| `examples/0011` a `examples/0087` (77 pastas) | Os 175 arquivos de deck, complementares e de referência presentes no repositório são idênticos aos do pacote oficial do CalculiX. O deck do exemplo 0081 fica fora do repositório, apontado pelo README da pasta. |
| `examples/0001` a `examples/0008` e `examples/old/` | Decks criados neste repositório; nenhum é idêntico a um arquivo do pacote oficial. |
| `examples/0009` e `examples/0010` | Decks preparados pelo Luiz; o 0010 fica fora do repositório. Os arquivos `.dat.ref` e `.frd.ref` são resultados gerados com o CCX. |
| `examples/*.py` | Scripts Python deste repositório. |
| `tests/fixtures/` | Contém 32 arquivos idênticos aos do pacote oficial do CalculiX, além de decks adaptados a partir deles; a parte proveniente do CalculiX também é GPL-2.0. |

A descrição, as imagens e os arquivos YAML de cada pasta foram acrescentados neste repositório. A parte proveniente do CalculiX não fica sob a licença proprietária da EDSS. O aviso está em [examples/LICENSE_CALCULIX_EXAMPLES.md](examples/LICENSE_CALCULIX_EXAMPLES.md). A imagem `edss/fenicsx` copia `examples/` durante o build.

## Distribuição na infraestrutura do cliente

- [ ] Entregar este arquivo e os textos das licenças ([licenses/](licenses/) e as licenças dos demais componentes).
- [ ] Entregar o código-fonte das versões exatas dos componentes LGPL e GPL, ou uma oferta escrita válida por 3 anos, incluindo as fontes dos pacotes do Ubuntu sob essas licenças.
- [ ] Usar a imagem sem gmsh (`edss/fenicsx:dev`, ID `5c15383e90df`). O gmsh continua nas camadas herdadas; consolidar a imagem antes de qualquer entrega a cliente, como descrito acima. Não entregar as imagens de rollback.
- [ ] Não proibir, no contrato ou na configuração, a modificação e a substituição das bibliotecas LGPL, nem a engenharia reversa para depurar essas modificações.
- [ ] Exemplos do CalculiX: continuam na entrega, com o aviso GPL-2.0 ([examples/LICENSE_CALCULIX_EXAMPLES.md](examples/LICENSE_CALCULIX_EXAMPLES.md)) e o texto da GPL-2.0; o fonte são os próprios arquivos.
- Decisão do Valdir em 31/12/2026: o programa CalculiX (CCX) e a imagem `ubuntu-calculix` **não fazem parte da entrega** ao cliente. Ficam só na EDSS, para validação interna.
- [x] Licença do MPICH confirmada em 31/12/2026: a imagem não traz o arquivo `COPYRIGHT` (`/usr/local/share/doc/mpich` só tem a documentação), então o texto foi obtido do repositório oficial na tag da versão instalada, https://raw.githubusercontent.com/pmodels/mpich/v5.0.1/COPYRIGHT (sha256 `60fc73dd0d561c98aa1987fcd68c57be2fcb55add62ad69d3a35f42e10967399`), e copiado para [licenses/MPICH-COPYRIGHT.txt](licenses/MPICH-COPYRIGHT.txt). A versão 5.0.1 foi confirmada com `mpichversion` dentro da imagem, e o `docker history` mostra `ARG MPI=mpich` e `MPICH_VERSION=5.0.1` na imagem base do DOLFINx. A licença permite usar, reproduzir, preparar obras derivadas e redistribuir; é permissiva e não impõe abertura de código.
