# Catálogo de exemplos por carta do CalculiX — Fenics-EDSS

## Tolerâncias de aceite (decisão do Valdir, 30/12/2026, 09:49–09:50)

- Mesma malha, mesma formulação e BCs exatas contra o CCX: frequência até 0,5%, flambagem até 1–2%, deslocamento até 1%.
- Elementos ou formulação diferentes, e comparação com solução analítica ou benchmark: até 5%.
- A precisão de impressão do CCX continua como teste interno de regressão da estática linear (rodas e exemplos).
- Se o erro já estiver abaixo de 1%, no máximo 4 tentativas de ajuste para chegar à precisão de impressão do CCX; se não chegar, aceita-se o resultado, registra-se a diferença e segue-se.


Preparado pelo Luiz (CAE specialist) no box, em 30/12/2026, a pedido do Valdir (09:46, UTC-3). Proposta para o Mike revisar antes do commit.

## Regras aplicadas

- Pasta de exemplos do repositório: `examples/`, padrão `NNNN - Nome`. Os novos exemplos começam em **0011**.
- Nome: `NNNN - <CARTA>_<deck>`, sem `*`, sem espaços depois do hífen.
- Numeração agrupada pela ordem de fases proposta (F0 → F11).
- Origem: suíte oficial `ccx_2.23.test.tar.bz2` (sha256 `be2259fd9a7b990d0453b30708e1b05f2cd4b6df4a90fa96f0e4abd1ae7beaa0`). Decks e referências copiados sem alteração; nada foi recalculado.
- Cada pasta traz o `.inp`, os arquivos que ele lê (`*INCLUDE`, `INPUT=`, `STIFFNESSFILE=`), o `.dat.ref`, o `.frd.ref` quando existe, e um `README.md`.
- Pastas com mais de 2 MB (2 × 1024² bytes): os arquivos ficam em `exemplos_grandes/NNNN - Nome/`, destinados a `/mnt/MAIN/001_EDSS/ZZ_GOOGLE_ONLY/GIT_HUB/FemEDSS/Fenics-EDSS/NNNN - Nome/`; no repositório fica só o `README.md` com o caminho e os SHA-256.
- Padrão observado nos exemplos atuais (0001–0008): `.inp` + `exemplo-calculix_2Gb.yaml` + `exemplo-fenics_2Gb.yaml`. Os YAML não foram copiados para os novos exemplos; o Mike pode acrescentá-los se quiser manter o padrão. 0009 e 0010 têm decks C3D8 preparados pelo Luiz (ver abaixo). Os exemplos atuais não têm README nem referência CCX.
- **D7** (Mike): `*DENSITY` está sendo implementado; deck sem a carta usa a densidade da água, 1,0e-9 t/mm³, com aviso.
- **D8** (Mike): sempre mm–N–t; converte quando a unidade é explícita e recusa quando é ambígua. Nenhum deck escolhido traz indicação explícita de unidades; alguns têm valores incompatíveis com mm–N–t (ver coluna observação).

## Resumo

- Exemplos novos: **77** (0011 a 0087).
- Grandes (> 2 MB): **1** — 0081 - CRACK_PROPAGATION_crackIIcumhcf2.
- Correção de contagem: a matriz anterior falava em 110 cartas estruturais e 33 fora do escopo, mas a lista fora do escopo somava 23. Pelas 143 cartas do manual CCX 2.23, são **120 estruturais** e **23 fora do escopo**.

## Exemplos-base 0009 e 0010

| Exemplo | Deck | Comparação com a solução analítica | max\|U\| Fenics-EDSS (mm) | max\|U\| CCX 2.23 (mm) | Diferença |
|---|---|---|---:|---:|---:|
| [0009 - Beam_simple_supported](../examples/0009%20-%20Beam_simple_supported/DESCRICAO.md) | [beam_simple_supported.inp](../examples/0009%20-%20Beam_simple_supported/beam_simple_supported.inp), 320 C3D8 | Timoshenko: flecha analítica de 0,76262 mm; CCX 2.23 com uz médio de −0,74116 mm no meio do vão (−2,8%). | 7,545557e-01 | 7,524178e-01 | 0,284% |
| [0010 - Plata_with_hole](../examples/0010%20-%20Plata_with_hole/DESCRICAO.md) | plate_with_hole.inp, 1536 C3D8, [fora do repositório](../examples/0010%20-%20Plata_with_hole/README.md) | Heywood: Kt líquido de 2,512; σxx analítica de 314,0 MPa; CCX 2.23 com 317,9 MPa na borda do furo (+1,2%). | 9,985122e-02 | 9,985122e-02 | 0,0000014% |

As duas diferenças contra a solução analítica estão dentro dos 5% da D9. Os dois decks trazem referências CCX 2.23 (.dat.ref e .frd.ref). O 0010, com 2.796.362 bytes, fica em `/mnt/MAIN/001_EDSS/ZZ_GOOGLE_ONLY/GIT_HUB/FemEDSS/Fenics-EDSS/0010 - Plata_with_hole/`.

**Pendência:** os dois decks originais são recusados pelo Fenics-EDSS com código de saída 2, porque o comentário de unidades (linha 9 no 0009 e linha 10 no 0010) junta a declaração e a descrição do material: `** Unidades: mm - N - t - s (tensao em MPa). Aco: ...`. Os valores do Fenics-EDSS acima foram obtidos em cópias temporárias nas quais somente esse comentário foi separado em `** Unidades: mm, N, MPa, t, s` e uma linha de descrição do material. Os arquivos do Luiz foram preservados sem alteração.

No 0009, a diferença entre os dois solvers está nos deslocamentos ux e uy; uz coincide (diferença nodal máxima de 5,0e-8 mm). Os apoios desse deck não impedem a rotação de corpo rígido em torno do eixo z.

Os PNGs de condições de contorno foram refeitos pelo Luiz para corrigir a direção das setas de pressão negativa em 0002, 0009, 0010, 0014, 0015, 0044, 0048, 0053, 0055, 0062, 0066, 0070 e 0085.

## Exemplos novos

| número | nome da pasta | carta(s) | fase | deck de origem | tamanho total (bytes) | >2MB | caminho Nitro (se grande) | status atual | observação |
|---|---|---|---|---|---:|---|---|---|---|
| 0011 | 0011 - DENSITY_achtelg | *DENSITY | F0 | achtelg.inp | 12833 | não | — | *DENSITY: ignorada hoje (D1: recusada até implementar); D7 em implementação | Cubo sob gravidade (*DLOAD GRAV). Também traz *HEADING, *NODE PRINT e *EL PRINT. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0012 | 0012 - DLOAD_achtelc | *DLOAD | F1 | achtelc.inp | 13131 | não | — | *DLOAD: parcial (só pressão P1..P6 sem NLGEOM) | Cubo sob força centrífuga (*DLOAD CENTRIF). A pressão já está no 0002. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. A densidade informada (0.01) não é compatível com t/mm³, o que sugere outro sistema de unidades. |
| 0013 | 0013 - SURFACE_oneel20df2 | *SURFACE | F1 | oneel20df2.inp | 3485 | não | — | *SURFACE: recusada | Menor deck sólido com *SURFACE; a superfície também recebe *DFLUX (Fase 6). O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0014 | 0014 - DSLOAD_beamd3 | *DSLOAD | F1 | beamd3.inp | 58664 | não | — | *DSLOAD: recusada | Pressão em superfície nomeada. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0015 | 0015 - AMPLITUDE_FRICTION_friction3 | *AMPLITUDE, *FRICTION | F1, F9 | friction3.inp | 4611 | não | — | *AMPLITUDE: recusada; *FRICTION: recusada | Contato com atrito e carga por amplitude; deck C3D8 pequeno. Compartilha o deck com *AMPLITUDE. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0016 | 0016 - INCLUDE_opt3 | *INCLUDE | F1 | opt3.inp | 135063 | não | — | *INCLUDE: recusada | Único deck da suíte com *INCLUDE (opt3.inc). É deck de otimização, mas o include é de dados do modelo. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0017 | 0017 - EQUATION_achtel2 | *EQUATION | F2 | achtel2.inp | 18503 | não | — | *EQUATION: recusada | Equações lineares de 2 termos. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0018 | 0018 - MPC_beammpc | *MPC | F2 | beammpc.inp | 19517 | não | — | *MPC: recusada | MPC entre nós. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0019 | 0019 - RIGID_BODY_beamrb | *RIGID BODY | F2 | beamrb.inp | 72909 | não | — | *RIGID BODY: recusada | Corpo rígido. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0020 | 0020 - SPRING_FREQUENCY_spring3 | *SPRING, *FREQUENCY | F2, F5 | spring3.inp | 3616 | não | — | *SPRING: recusada; *FREQUENCY: recusada | Mola + massa, estático e frequências. Compartilha com *FREQUENCY. Compartilha o deck com *SPRING (segundo passo, *FREQUENCY). O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0021 | 0021 - MASS_mass3 | *MASS | F2 | mass3.inp | 3802 | não | — | *MASS: recusada | Massa concentrada (elemento MASS) em modelo CAX8R. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0022 | 0022 - PRETENSION_SECTION_pret2 | *PRE-TENSION SECTION | F2 | pret2.inp | 7148 | não | — | *PRE-TENSION SECTION: recusada | Pré-tensão em modelo CAX8. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0023 | 0023 - TIE_beamptied1 | *TIE | F2 | beamptied1.inp | 64942 | não | — | *TIE: recusada | Tied contact com superfície escrava nodal. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0024 | 0024 - COUPLING_hinge | *COUPLING, *KINEMATIC | F2 | hinge.inp | 19368 | não | — | *COUPLING: recusada; *KINEMATIC: recusada | *COUPLING com *KINEMATIC. As duas cartas compartilham este deck. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0025 | 0025 - DISTRIBUTING_coupling12 | *DISTRIBUTING | F2 | coupling12.inp | 20062 | não | — | *DISTRIBUTING: recusada | *COUPLING com *DISTRIBUTING. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0026 | 0026 - DISTRIBUTING_COUPLING_pret3 | *DISTRIBUTING COUPLING | F2 | pret3.inp | 16447 | não | — | *DISTRIBUTING COUPLING: recusada | Acoplamento distribuidor (DCOUP3D). O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0027 | 0027 - ELEMENT_C3D20R_beam20p | *ELEMENT | F3 | beam20p.inp | 118842 | não | — | *ELEMENT: parcial (só C3D4/C3D8/C3D10) | Variante C3D20R de *ELEMENT. A carta em si já aparece no 0001. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0028 | 0028 - ORIENTATION_c3d6 | *ORIENTATION | F4 | c3d6.inp | 5158 | não | — | *ORIENTATION: recusada | Orientação retangular em prisma C3D6, com *SOLID SECTION, ORIENTATION=. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. A densidade informada (0.00073315) sugere unidade de massa diferente de tonelada. O módulo E (29000000.) sugere psi (sistema imperial). |
| 0029 | 0029 - TRANSFORM_beamptrans | *TRANSFORM | F4 | beamptrans.inp | 20573 | não | — | *TRANSFORM: recusada | Sistema cilíndrico nodal e amplitudes A1/A2. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0030 | 0030 - DISTRIBUTION_beampo4 | *DISTRIBUTION | F4 | beampo4.inp | 73512 | não | — | *DISTRIBUTION: recusada | Distribuição de orientação. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0031 | 0031 - ELASTIC_ANISO_aniso | *ELASTIC | F4 | aniso.inp | 58789 | não | — | *ELASTIC: parcial (só isotrópico) | Material totalmente anisotrópico. O isotrópico já está no 0001. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0032 | 0032 - BUCKLE_beam8b | *BUCKLE | F5 | beam8b.inp | 41812 | não | — | *BUCKLE: recusada | Flambagem linear, C3D8. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0033 | 0033 - EXPANSION_beam8t | *EXPANSION, *TEMPERATURE | F6 | beam8t.inp | 268077 | não | — | *EXPANSION: ignorada hoje (D1); *TEMPERATURE: recusada | Tensões térmicas por temperatura prescrita. *EXPANSION e *TEMPERATURE compartilham este deck. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0034 | 0034 - INITIAL_CONDITIONS_INITIAL_STRAIN_INCREASE_inistrain2 | *INITIAL CONDITIONS, *INITIAL STRAIN INCREASE | F6, F11 | inistrain2.inp | 2781 | não | — | *INITIAL CONDITIONS: recusada; *INITIAL STRAIN INCREASE: recusada | Condições iniciais; também traz *INITIAL STRAIN INCREASE. Compartilha o deck com *INITIAL CONDITIONS. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0035 | 0035 - SPECIFIC_HEAT_ring4 | *SPECIFIC HEAT, *COUPLED TEMPERATURE-DISPLACEMENT, *GAP HEAT GENERATION | F6 | ring4.inp | 2485 | não | — | *SPECIFIC HEAT: recusada; *COUPLED TEMPERATURE-DISPLACEMENT: recusada; *GAP HEAT GENERATION: recusada | Anel CAX8 termo-mecânico acoplado com atrito. Três cartas compartilham este deck. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0036 | 0036 - DFLUX_oneel20df | *DFLUX | F6 | oneel20df.inp | 3446 | não | — | *DFLUX: recusada | Fluxo distribuído. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0037 | 0037 - CFLUX_oneel20cf | *CFLUX | F6 | oneel20cf.inp | 3507 | não | — | *CFLUX: recusada | Fluxo concentrado. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0038 | 0038 - FILM_oneel20fi | *FILM | F6 | oneel20fi.inp | 3454 | não | — | *FILM: recusada | Convecção. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0039 | 0039 - RADIATE_oneel8ra | *RADIATE, *PHYSICAL CONSTANTS | F6 | oneel8ra.inp | 2129 | não | — | *RADIATE: recusada; *PHYSICAL CONSTANTS: ignorada hoje (D1) | Radiação em um C3D8. Compartilha com *PHYSICAL CONSTANTS. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0040 | 0040 - UNCOUPLED_TEMP_DISP_thermomech2 | *UNCOUPLED TEMPERATURE-DISPLACEMENT | F6 | thermomech2.inp | 419419 | não | — | *UNCOUPLED TEMPERATURE-DISPLACEMENT: recusada | Único deck da suíte com esta carta. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0041 | 0041 - VIEWFACTOR_furnace | *VIEWFACTOR | F6 | furnace.inp | 66052 | não | — | *VIEWFACTOR: recusada | Radiação em cavidade com viewfactors. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. A densidade informada (7800.) não é compatível com t/mm³, o que sugere outro sistema de unidades. |
| 0042 | 0042 - DYNAMIC_dyncube | *DYNAMIC | F7 | dyncube.inp | 7861 | não | — | *DYNAMIC: recusada | Dinâmica implícita de um cubo C3D8. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. A densidade informada (1.) não é compatível com t/mm³, o que sugere outro sistema de unidades. |
| 0043 | 0043 - MODAL_DYNAMIC_dashpot1 | *MODAL DYNAMIC, *DASHPOT | F7 | dashpot1.inp | 9039 | não | — | *MODAL DYNAMIC: recusada; *DASHPOT: recusada | Modal dynamic com amortecedor. Compartilha com *DASHPOT. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0044 | 0044 - STEADY_STATE_DYNAMICS_shellf2 | *STEADY STATE DYNAMICS, *MODAL DAMPING | F7 | shellf2.inp | 9177 | não | — | *STEADY STATE DYNAMICS: recusada; *MODAL DAMPING: recusada | Resposta harmônica de casca S8. Compartilha com *MODAL DAMPING. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0045 | 0045 - DAMPING_dashpot6 | *DAMPING | F7 | dashpot6.inp | 13956 | não | — | *DAMPING: recusada | Amortecimento de material em dinâmica. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0046 | 0046 - BASE_MOTION_beamdy7bm | *BASE MOTION | F7 | beamdy7bm.inp | 27590 | não | — | *BASE MOTION: recusada | Excitação de base. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0047 | 0047 - COMPLEX_FREQUENCY_rotor | *COMPLEX FREQUENCY | F7 | rotor.inp | 250010 | não | — | *COMPLEX FREQUENCY: recusada | Frequências complexas de rotor. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0048 | 0048 - PLASTIC_anipla2 | *PLASTIC | F8 | anipla2.inp | 14375 | não | — | *PLASTIC: recusada | Plasticidade. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0049 | 0049 - CONTROLS_GAP_CONDUCTANCE_contact7 | *CONTROLS, *GAP CONDUCTANCE | F8, F9 | contact7.inp | 6961 | não | — | *CONTROLS: recusada; *GAP CONDUCTANCE: recusada | Controles de convergência em contato térmico. Condução através do contato. Compartilha o deck com *CONTROLS. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0050 | 0050 - TIME_POINTS_beamnlptp | *TIME POINTS | F8 | beamnlptp.inp | 176878 | não | — | *TIME POINTS: recusada | Saída em instantes definidos. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0051 | 0051 - HYPERFOAM_beamhf | *HYPERFOAM | F8 | beamhf.inp | 58990 | não | — | *HYPERFOAM: recusada | Hiperfoam. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0052 | 0052 - HYPERELASTIC_OGDEN_beamog | *HYPERELASTIC | F8 | beamog.inp | 72852 | não | — | *HYPERELASTIC: parcial (só NEO HOOKE) | Ogden. O Neo-Hooke já está no 0003. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0053 | 0053 - CREEP_beamcr4 | *CREEP, *VISCO | F8 | beamcr4.inp | 9103 | não | — | *CREEP: recusada; *VISCO: recusada | Fluência em passo *VISCO. As duas cartas compartilham este deck. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0054 | 0054 - CYCLIC_HARDENING_beampik | *CYCLIC HARDENING | F8 | beampik.inp | 98639 | não | — | *CYCLIC HARDENING: recusada | Encruamento cinemático/cíclico. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0055 | 0055 - RATE_DEPENDENT_beam8pjc | *RATE DEPENDENT | F8 | beam8pjc.inp | 209562 | não | — | *RATE DEPENDENT: recusada | Plasticidade dependente da taxa (Johnson-Cook), C3D8. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0056 | 0056 - DEFORMATION_PLASTICITY_beampl | *DEFORMATION PLASTICITY | F8 | beampl.inp | 84413 | não | — | *DEFORMATION PLASTICITY: recusada | Plasticidade por deformação (Ramberg-Osgood). O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0057 | 0057 - MOHR_COULOMB_mohr1 | *MOHR COULOMB, *MOHR COULOMB HARDENING | F8 | mohr1.inp | 5222 | não | — | *MOHR COULOMB: recusada; *MOHR COULOMB HARDENING: recusada | Mohr-Coulomb. As duas cartas compartilham este deck. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0058 | 0058 - CONTACT_PAIR_contact1 | *CONTACT PAIR, *SURFACE INTERACTION, *SURFACE BEHAVIOR | F9 | contact1.inp | 5356 | não | — | *CONTACT PAIR: recusada; *SURFACE INTERACTION: recusada; *SURFACE BEHAVIOR: recusada | Dois cubos C3D8 em contato. Três cartas compartilham este deck. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0059 | 0059 - CLEARANCE_contact14 | *CLEARANCE, *MODEL CHANGE | F9 | contact14.inp | 4365 | não | — | *CLEARANCE: recusada; *MODEL CHANGE: recusada | Folga inicial e mudança de modelo. Compartilha com *MODEL CHANGE. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0060 | 0060 - CONTACT_DAMPING_contdamp3 | *CONTACT DAMPING | F9 | contdamp3.inp | 22357 | não | — | *CONTACT DAMPING: recusada | Amortecimento de contato. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0061 | 0061 - CHANGE_CONTACT_TYPE_changecontacttype1 | *CHANGE CONTACT TYPE | F9 | changecontacttype1.inp | 55527 | não | — | *CHANGE CONTACT TYPE: recusada | Mudança do tipo de contato entre passos. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0062 | 0062 - CHANGE_FRICTION_friction2 | *CHANGE FRICTION | F9 | friction2.inp | 5377 | não | — | *CHANGE FRICTION: recusada | Mudança do atrito entre passos. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0063 | 0063 - CHANGE_SURFACE_BEHAVIOR_changesurfbeh | *CHANGE SURFACE BEHAVIOR, *CONTACT FILE | F9 | changesurfbeh.inp | 9521 | não | — | *CHANGE SURFACE BEHAVIOR: recusada; *CONTACT FILE: recusada | Mudança do comportamento da superfície. Compartilha com *CONTACT FILE. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0064 | 0064 - GAP_gap2 | *GAP | F9 | gap2.inp | 5902 | não | — | *GAP: recusada | Elemento GAPUNI. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0065 | 0065 - CONTACT_PRINT_contactenergy | *CONTACT PRINT | F9 | contactenergy.inp | 4978 | não | — | *CONTACT PRINT: recusada | Saída impressa de contato. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0066 | 0066 - SHELL_SECTION_shell1 | *SHELL SECTION, *NODAL THICKNESS | F10 | shell1.inp | 25600 | não | — | *SHELL SECTION: recusada; *NODAL THICKNESS: recusada | Casca S8R em balanço com espessura nodal. Compartilha com *NODAL THICKNESS. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0067 | 0067 - BEAM_SECTION_beammix | *BEAM SECTION | F10 | beammix.inp | 6741 | não | — | *BEAM SECTION: recusada | Viga B32. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0068 | 0068 - MEMBRANE_SECTION_membrane2 | *MEMBRANE SECTION | F10 | membrane2.inp | 8563 | não | — | *MEMBRANE SECTION: recusada | Membrana M3D3. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0069 | 0069 - NORMAL_shellnor | *NORMAL | F10 | shellnor.inp | 3777 | não | — | *NORMAL: recusada | Normais nodais de casca S8R. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0070 | 0070 - CHANGE_MATERIAL_anipla5 | *CHANGE MATERIAL, *CHANGE PLASTIC | F11 | anipla5.inp | 12659 | não | — | *CHANGE MATERIAL: recusada; *CHANGE PLASTIC: recusada | Troca de material e de plasticidade entre passos. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0071 | 0071 - USER_MATERIAL_sc123creep | *USER MATERIAL, *DEPVAR | F11 | sc123creep.inp | 15415 | não | — | *USER MATERIAL: recusada; *DEPVAR: recusada | Material de usuário com variáveis de estado. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0072 | 0072 - DAMAGE_INITIATION_damage2 | *DAMAGE INITIATION | F11 | damage2.inp | 19858 | não | — | *DAMAGE INITIATION: recusada | Início de dano. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0073 | 0073 - CHANGE_SOLID_SECTION_changesolidsection | *CHANGE SOLID SECTION | F11 | changesolidsection.inp | 67736 | não | — | *CHANGE SOLID SECTION: recusada | Troca de seção sólida. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0074 | 0074 - USER_ELEMENT_userbeam | *USER ELEMENT | F11 | userbeam.inp | 1116 | não | — | *USER ELEMENT: recusada | Elemento de usuário U1. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. O módulo E (1.e7) sugere psi (sistema imperial). |
| 0075 | 0075 - USER_SECTION_freq_test | *USER SECTION | F11 | freq_test.inp | 96889 | não | — | *USER SECTION: recusada | Seção de usuário. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. O módulo E (2.1e+11) sugere Pa (SI m–N–kg–s). |
| 0076 | 0076 - CYCLIC_SYMMETRY_MODEL_segmentnum | *CYCLIC SYMMETRY MODEL, *SELECT CYCLIC SYMMETRY MODES | F11 | segmentnum.inp | 55573 | não | — | *CYCLIC SYMMETRY MODEL: recusada; *SELECT CYCLIC SYMMETRY MODES: recusada | Simetria cíclica de segmento de disco. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0077 | 0077 - SUBMODEL_submodeltwobeam | *SUBMODEL | F11 | submodeltwobeam.inp | 83599 | não | — | *SUBMODEL: recusada | Submodelo estrutural; lê o resultado global twobeam.frd. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0078 | 0078 - GREEN_green1 | *GREEN | F11 | green1.inp | 54445 | não | — | *GREEN: recusada | Funções de Green. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0079 | 0079 - NO_ANALYSIS_beamnoan | *NO ANALYSIS | F11 | beamnoan.inp | 19200 | não | — | *NO ANALYSIS: recusada | Checagem do deck sem análise. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0080 | 0080 - MATRIX_ASSEMBLE_beampsuper2 | *MATRIX ASSEMBLE | F11 | beampsuper2.inp | 454876 | não | — | *MATRIX ASSEMBLE: recusada | Superelemento; lê beampsuper2.stiff. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0081 | 0081 - CRACK_PROPAGATION_crackIIcumhcf2 | *CRACK PROPAGATION, *HCF | F11 | crackIIcumhcf2.inp | 16511656 | sim | /mnt/MAIN/001_EDSS/ZZ_GOOGLE_ONLY/GIT_HUB/FemEDSS/Fenics-EDSS/0081 - CRACK_PROPAGATION_crackIIcumhcf2/ | *CRACK PROPAGATION: recusada; *HCF: recusada | Propagação de trinca e HCF. As duas cartas compartilham este deck. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0082 | 0082 - EL_FILE_patch_c3d8i | *EL FILE | F11 | patch_c3d8i.inp | 6994 | não | — | *EL FILE: parcial | Saída de elementos para .frd, patch C3D8I. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0083 | 0083 - SECTION_PRINT_capacitor | *SECTION PRINT | F11 | capacitor.inp | 10782 | não | — | *SECTION PRINT: recusada | Forças de seção. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0084 | 0084 - OUTPUT_beam_sens_ps13 | *OUTPUT | F11 | beam_sens_ps13.inp | 80619 | não | — | *OUTPUT: parcial | Único deck da suíte com *OUTPUT; é deck de sensibilidade. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0085 | 0085 - RESTART_beamwrite | *RESTART | F11 | beamwrite.inp | 58807 | não | — | *RESTART: recusada | Gravação de reinício (parte de escrita). O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0086 | 0086 - SUBSTRUCTURE_substructure | *SUBSTRUCTURE GENERATE, *SUBSTRUCTURE MATRIX OUTPUT, *RETAINED NODAL DOFS | F11 | substructure.inp | 19375 | não | — | *SUBSTRUCTURE GENERATE: recusada; *SUBSTRUCTURE MATRIX OUTPUT: recusada; *RETAINED NODAL DOFS: recusada | Subestruturação. As três cartas compartilham este deck. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |
| 0087 | 0087 - GEOMETRIC_TOLERANCES_beamprand | *GEOMETRIC TOLERANCES | F11 | beamprand.inp | 455569 | não | — | *GEOMETRIC TOLERANCES: recusada | Tolerâncias geométricas; o deck também é de robust design. O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. |

## Cartas sem pasta própria

| carta | aponta para | status atual | justificativa |
|---|---|---|---|
| *NODE | 0001 - Beam_2elem | parcial | Carta já exercitada por exemplo existente do repositório. |
| *ELEMENT | 0001 - Beam_2elem | parcial (C3D4/C3D8/C3D10) | Carta já exercitada por exemplo existente do repositório. |
| *NSET | 0006 - Beam_nset | parcial | Carta já exercitada por exemplo existente do repositório. |
| *ELSET | 0002 - Beam_dload | parcial | Carta já exercitada por exemplo existente do repositório. |
| *MATERIAL | 0001 - Beam_2elem | suportada/parcial | Carta já exercitada por exemplo existente do repositório. |
| *SOLID SECTION | 0001 - Beam_2elem | parcial | Carta já exercitada por exemplo existente do repositório. |
| *BOUNDARY | 0001 - Beam_2elem | parcial | Carta já exercitada por exemplo existente do repositório. |
| *CLOAD | 0001 - Beam_2elem | parcial | Carta já exercitada por exemplo existente do repositório. |
| *STEP | 0001 - Beam_2elem | parcial | Carta já exercitada por exemplo existente do repositório. |
| *STATIC | 0001 - Beam_2elem | parcial | Carta já exercitada por exemplo existente do repositório. |
| *END STEP | 0001 - Beam_2elem | suportada/parcial | Carta já exercitada por exemplo existente do repositório. |
| *NODE FILE | 0001 - Beam_2elem | parcial | Carta já exercitada por exemplo existente do repositório. |
| *HYPERELASTIC | 0003 - Beam_hyper | parcial (só NEO HOOKE) | Carta já exercitada por exemplo existente do repositório. |
| *CONDUCTIVITY | 0007 - Beam_thermal | parcial (isotrópica) | Carta já exercitada por exemplo existente do repositório. |
| *HEAT TRANSFER | 0007 - Beam_thermal | parcial (só STEADY STATE) | Carta já exercitada por exemplo existente do repositório. |
| *HEADING | 0011 - DENSITY_achtelg | ignorada hoje (D1) | Carta trivial de título; os exemplos 0001–0008 não a usam, por isso aponta para o 0011, que a contém. |
| *NODE PRINT | 0011 - DENSITY_achtelg | parcial | Saída comum; aponta para o 0011, que a contém. |
| *EL PRINT | 0011 - DENSITY_achtelg | parcial | Saída comum; aponta para o 0011, que a contém. |
| *NODE OUTPUT | — (sem deck na suíte) | parcial (via *OUTPUT) | Nenhum deck da suíte oficial 2.23 usa esta carta; não foi criado exemplo. Criar deck próprio se o Mike e o Valdir quiserem. |
| *ELEMENT OUTPUT | — (sem deck na suíte) | parcial (via *OUTPUT) | Nenhum deck da suíte oficial 2.23 usa esta carta; não foi criado exemplo. Criar deck próprio se o Mike e o Valdir quiserem. |
| *CONTACT OUTPUT | — (sem deck na suíte) | recusada | Nenhum deck da suíte oficial 2.23 usa esta carta; não foi criado exemplo. Criar deck próprio se o Mike e o Valdir quiserem. |

## Decks compartilhados

- `0015 - AMPLITUDE_FRICTION_friction3`: *AMPLITUDE, *FRICTION
- `0020 - SPRING_FREQUENCY_spring3`: *SPRING, *FREQUENCY
- `0024 - COUPLING_hinge`: *COUPLING, *KINEMATIC
- `0033 - EXPANSION_beam8t`: *EXPANSION, *TEMPERATURE
- `0034 - INITIAL_CONDITIONS_INITIAL_STRAIN_INCREASE_inistrain2`: *INITIAL CONDITIONS, *INITIAL STRAIN INCREASE
- `0035 - SPECIFIC_HEAT_ring4`: *SPECIFIC HEAT, *COUPLED TEMPERATURE-DISPLACEMENT, *GAP HEAT GENERATION
- `0039 - RADIATE_oneel8ra`: *RADIATE, *PHYSICAL CONSTANTS
- `0043 - MODAL_DYNAMIC_dashpot1`: *MODAL DYNAMIC, *DASHPOT
- `0044 - STEADY_STATE_DYNAMICS_shellf2`: *STEADY STATE DYNAMICS, *MODAL DAMPING
- `0049 - CONTROLS_GAP_CONDUCTANCE_contact7`: *CONTROLS, *GAP CONDUCTANCE
- `0053 - CREEP_beamcr4`: *CREEP, *VISCO
- `0057 - MOHR_COULOMB_mohr1`: *MOHR COULOMB, *MOHR COULOMB HARDENING
- `0058 - CONTACT_PAIR_contact1`: *CONTACT PAIR, *SURFACE INTERACTION, *SURFACE BEHAVIOR
- `0059 - CLEARANCE_contact14`: *CLEARANCE, *MODEL CHANGE
- `0063 - CHANGE_SURFACE_BEHAVIOR_changesurfbeh`: *CHANGE SURFACE BEHAVIOR, *CONTACT FILE
- `0066 - SHELL_SECTION_shell1`: *SHELL SECTION, *NODAL THICKNESS
- `0070 - CHANGE_MATERIAL_anipla5`: *CHANGE MATERIAL, *CHANGE PLASTIC
- `0071 - USER_MATERIAL_sc123creep`: *USER MATERIAL, *DEPVAR
- `0076 - CYCLIC_SYMMETRY_MODEL_segmentnum`: *CYCLIC SYMMETRY MODEL, *SELECT CYCLIC SYMMETRY MODES
- `0081 - CRACK_PROPAGATION_crackIIcumhcf2`: *CRACK PROPAGATION, *HCF
- `0086 - SUBSTRUCTURE_substructure`: *SUBSTRUCTURE GENERATE, *SUBSTRUCTURE MATRIX OUTPUT, *RETAINED NODAL DOFS

## Para o Mike

```bash
# no box, conteúdo de /workspace/fenics_plano/exemplos/ -> examples/ do repositório
rsync -av "/workspace/fenics_plano/exemplos/" "<repo>/examples/"
# arquivos grandes -> pasta ZZ_GOOGLE_ONLY na Nitro
rsync -av "/workspace/fenics_plano/exemplos_grandes/" "/mnt/MAIN/001_EDSS/ZZ_GOOGLE_ONLY/GIT_HUB/FemEDSS/Fenics-EDSS/"
```

O catálogo e a matriz podem ir para `docs/` ou `examples/`, a critério do Mike.
