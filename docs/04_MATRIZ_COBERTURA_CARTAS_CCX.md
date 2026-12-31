# Matriz de cobertura das cartas do CalculiX 2.23 — Fenics-EDSS

Fonte: manual oficial do CalculiX CrunchiX 2.23, seção 7 (143 cartas). Status atual conforme o plano v0.1 (`c4d695e`) e `src/inp_capabilities.py` (base `4242805`). Fases conforme a proposta do Luiz para consenso com o Mike (30/12/2026).

**Correção:** a versão anterior dizia 110 estruturais + 33 fora do escopo. A lista fora do escopo somava 23 cartas, então o correto é **120 estruturais + 23 fora do escopo = 143**.

Status: **suportada/parcial** = interpretada; **parcial** = interpretada, mas nem todas as variantes; **ignorada hoje** = aceita com registro no manifesto, passa a ser recusada pela D1; **recusada** = erro explícito.

## Cartas estruturais (120)

### Malha, conjuntos e geometria

| carta | status atual | fase | exemplo |
|---|---|---|---|
| `*NODE` | parcial; F11a: coordenada omitida recusada com exit 2 | 0 / existente | 0001 - Beam_2elem |
| `*ELEMENT` | parcial (C3D4/C3D6/C3D8/C3D10/C3D20/C3D20R; Fase 3 em dev) | 3 (sólidos), 10 (cascas/vigas) | 0001 - Beam_2elem; C3D20R: 0027 - ELEMENT_C3D20R_beam20p |
| `*NSET` | parcial | existente | 0006 - Beam_nset |
| `*ELSET` | parcial | existente | 0002 - Beam_dload |
| `*SURFACE` | suportada (`ELEMENT` e `NODE`, extensível) | 1 (concluída) | 0013 - SURFACE_oneel20df2 |
| `*INCLUDE` | suportada (`INPUT=`, relativo e aninhado) | 1 (concluída) | 0016 - INCLUDE_opt3 |
| `*ORIENTATION` | parcial (retangular e cilíndrica, com rotação adicional; por `*DISTRIBUTION` e `DEFINITION=` recusadas) | 4 | 0028 - ORIENTATION_c3d6 |
| `*TRANSFORM` | implementada (TYPE=R e TYPE=C, estática linear); F11a: define também os eixos de *EQUATION | 4 | 0029 - TRANSFORM_beamptrans |
| `*DISTRIBUTION` | recusada | 4 | 0030 - DISTRIBUTION_beampo4 |
| `*NORMAL` | implementada (Fase 10: cascas e orientação de vigas); F11a: normal oposta ou perpendicular à conectividade recusada com exit 2, como o CCX rejeita | 10 | 0069 - NORMAL_shellnor |
| `*NODAL THICKNESS` | recusada | 10 | 0066 - SHELL_SECTION_shell1 |

### Materiais

| carta | status atual | fase | exemplo |
|---|---|---|---|
| `*MATERIAL` | suportada/parcial | existente | 0001 - Beam_2elem |
| `*ELASTIC` | parcial (isotrópico, ORTHO, ENGINEERING CONSTANTS e ANISO; tabela de temperatura sem campo de temperatura usa a primeira temperatura, como o CCX; F11a: estática linear termomecânica usa E e ν da temperatura) | existente; anisotrópico em 4 | 0031 - ELASTIC_ANISO_aniso |
| `*HYPERELASTIC` | parcial (só NEO HOOKE) | existente; Ogden em 8 | 0003 - Beam_hyper; Ogden: 0052 - HYPERELASTIC_OGDEN_beamog |
| `*DENSITY` | suportada (constante; D7 água se ausente; tabela T recusada) | 0 (concluída) | 0011 - DENSITY_achtelg |
| `*EXPANSION` | implementada (F6: estática com `*TEMPERATURE`, ISO/ORTHO/ANISO) | 0 / 6 | 0033 - EXPANSION_beam8t |
| `*PLASTIC` | suportada (`HARDENING=ISOTROPIC`, pequenas deformações, encruamento linear por partes, `PEEQ`; `KINEMATIC`/`COMBINED`/temp/`NLGEOM` recusados por D1) | 8 (concluída) | 0048 - PLASTIC_anipla2 |
| `*CYCLIC HARDENING` | recusada | 8 | 0054 - CYCLIC_HARDENING_beampik |
| `*RATE DEPENDENT` | recusada | 8 | 0055 - RATE_DEPENDENT_beam8pjc |
| `*HYPERFOAM` | recusada | 8 | 0051 - HYPERFOAM_beamhf |
| `*DEFORMATION PLASTICITY` | recusada | 8 | 0056 - DEFORMATION_PLASTICITY_beampl |
| `*MOHR COULOMB` | recusada | 8 | 0057 - MOHR_COULOMB_mohr1 |
| `*MOHR COULOMB HARDENING` | recusada | 8 | 0057 - MOHR_COULOMB_mohr1 |
| `*CREEP` | recusada | 8 | 0053 - CREEP_beamcr4 |
| `*DAMPING` | implementada (Rayleigh, em *DYNAMIC) | 7 | 0045 - DAMPING_dashpot6 |
| `*CONDUCTIVITY` | parcial (isotrópica) | existente | 0007 - Beam_thermal |
| `*SPECIFIC HEAT` | implementada (F6, transiente) | 6 | 0035 - SPECIFIC_HEAT_ring4 |
| `*CHANGE MATERIAL` | recusada | 11 | 0070 - CHANGE_MATERIAL_anipla5 |
| `*CHANGE PLASTIC` | recusada | 11 | 0070 - CHANGE_MATERIAL_anipla5 |
| `*DEPVAR` | recusada | 11 | 0071 - USER_MATERIAL_sc123creep |
| `*USER MATERIAL` | recusada | 11 | 0071 - USER_MATERIAL_sc123creep |
| `*DAMAGE INITIATION` | recusada | 11 | 0072 - DAMAGE_INITIATION_damage2 |

### Seções e elementos especiais

| carta | status atual | fase | exemplo |
|---|---|---|---|
| `*SOLID SECTION` | parcial | existente | 0001 - Beam_2elem |
| `*SPRING` | parcial (`SPRINGA`/`SPRING1`/`SPRING2` linear constante; `NONLINEAR`/`ORIENTATION`/T recusados) | 2 (parcial) | 0020 - SPRING_FREQUENCY_spring3 |
| `*MASS` | recusada | 2 | 0021 - MASS_mass3 |
| `*PRE-TENSION SECTION` | recusada | 2 | 0022 - PRETENSION_SECTION_pret2 |
| `*DASHPOT` | recusada | 7 | 0043 - MODAL_DYNAMIC_dashpot1 |
| `*SHELL SECTION` | parcial (Fase 10: isotrópica, OFFSET=0, S3/S4/S4R/S6/S8/S8R; COMPOSITE/OFFSET!=0/NODAL THICKNESS recusados; S3 em malha grossa é limitação conhecida, preferir S4/S8R) | 10 | 0066 - SHELL_SECTION_shell1 |
| `*BEAM SECTION` | parcial (Fase 10: RECT/CIRC/PIPE, OFFSET=0, B31/B32/B32R; outras seções/OFFSET!=0 recusados) | 10 | 0067 - BEAM_SECTION_beammix |
| `*MEMBRANE SECTION` | recusada | 10 | 0068 - MEMBRANE_SECTION_membrane2 |
| `*GAP` | recusada | 9 | 0064 - GAP_gap2 |
| `*CHANGE SOLID SECTION` | recusada | 11 | 0073 - CHANGE_SOLID_SECTION_changesolidsection |
| `*USER ELEMENT` | recusada | 11 | 0074 - USER_ELEMENT_userbeam |
| `*USER SECTION` | recusada | 11 | 0075 - USER_SECTION_freq_test |

### Contornos, vínculos e MPC

| carta | status atual | fase | exemplo |
|---|---|---|---|
| `*BOUNDARY` | parcial | existente | 0001 - Beam_2elem |
| `*EQUATION` | suportada em estática linear (homogênea, não homogênea via nó prescrito, `NSET`, `REMOVE`/`REMOVE ALL`); F11a: em eixos locais de *TRANSFORM; DOFs inativos de nós auxiliares removidos | 2 (concluída) | 0017 - EQUATION_achtel2 |
| `*MPC` | recusada explicitamente (`PLANE`/`STRAIGHT`/`BEAM`/`USER` são não lineares no CCX 2.23 sec. 7.92 -> Fase 8; `MEANROT` pendente) | 2 / 8 | 0018 - MPC_beammpc |
| `*RIGID BODY` | suportada em estática linear (`NSET`/`ELSET`, `REF NODE`/`ROT NODE` ou padrões; `NLGEOM` recusado -> Fase 8) | 2 (concluída); NLGEOM em 8 | 0019 - RIGID_BODY_beamrb |
| `*TIE` | parcial (F9: linear, POSITION TOLERANCE, ADJUST) | 2 / 9 | 0023 - TIE_beamptied1 |
| `*COUPLING` | recusada | 2 | 0024 - COUPLING_hinge |
| `*KINEMATIC` | recusada | 2 | 0024 - COUPLING_hinge |
| `*DISTRIBUTING` | recusada | 2 | 0025 - DISTRIBUTING_coupling12 |
| `*DISTRIBUTING COUPLING` | recusada | 2 | 0026 - DISTRIBUTING_COUPLING_pret3 |
| `*CYCLIC SYMMETRY MODEL` | recusada | 11 | 0076 - CYCLIC_SYMMETRY_MODEL_segmentnum |
| `*SELECT CYCLIC SYMMETRY MODES` | recusada | 11 | 0076 - CYCLIC_SYMMETRY_MODEL_segmentnum |
| `*SUBMODEL` | recusada | 11 | 0077 - SUBMODEL_submodeltwobeam |

### Contato

| carta | status atual | fase | exemplo |
|---|---|---|---|
| `*CONTACT PAIR` | parcial (F9: NODE TO SURFACE, estático, sem atrito) | 9 | 0058 - CONTACT_PAIR_contact1 |
| `*SURFACE INTERACTION` | implementada (F9) | 9 | 0058 - CONTACT_PAIR_contact1 |
| `*SURFACE BEHAVIOR` | parcial (F9: LINEAR e EXPONENTIAL; HARD/TABULAR recusados) | 9 | 0058 - CONTACT_PAIR_contact1 |
| `*FRICTION` | recusada | 9 | 0015 - AMPLITUDE_FRICTION_friction3 |
| `*CLEARANCE` | implementada (F9: VALUE em NODE TO SURFACE) | 9 | 0059 - CLEARANCE_contact14 |
| `*CONTACT DAMPING` | recusada | 9 | 0060 - CONTACT_DAMPING_contdamp3 |
| `*CHANGE CONTACT TYPE` | recusada | 9 | 0061 - CHANGE_CONTACT_TYPE_changecontacttype1 |
| `*CHANGE FRICTION` | recusada | 9 | 0062 - CHANGE_FRICTION_friction2 |
| `*CHANGE SURFACE BEHAVIOR` | recusada | 9 | 0063 - CHANGE_SURFACE_BEHAVIOR_changesurfbeh |
| `*GAP CONDUCTANCE` | recusada | 9 | 0049 - CONTROLS_GAP_CONDUCTANCE_contact7 |
| `*GAP HEAT GENERATION` | recusada | 6 | 0035 - SPECIFIC_HEAT_ring4 |

### Passos e procedimentos

| carta | status atual | fase | exemplo |
|---|---|---|---|
| `*STEP` | suportada (`NLGEOM=YES|NO`, `INC=N`); F11a: INC verificado também em dinâmica e contato | 8 (concluída) | 0001 - Beam_2elem |
| `*END STEP` | suportada/parcial | existente | 0001 - Beam_2elem |
| `*STATIC` | suportada (`DIRECT`, incrementos automáticos com cutback/crescimento) | 8 (concluída) | 0001 - Beam_2elem |
| `*FREQUENCY` | suportada (SLEPc GHEP/shift-invert, faixa Hz, STORAGE, corpo rígido, participação/massa efetiva, D7, vínculos F2; PERTURBATION/GLOBAL/CYCMPC/NLGEOM recusados); F11a: 4º campo de escala seletiva de massa recusado; F11a: faixa de frequências recusada em cascas/vigas nativas | 5 (branch fase5) | 0020 - SPRING_FREQUENCY_spring3 |
| `*BUCKLE` | suportada (pré-carga estática linear + K_g, SLEPc GHEP, vínculos F2; NLGEOM/HYPERELASTIC recusados) | 5 (branch fase5) | 0032 - BUCKLE_beam8b |
| `*HEAT TRANSFER` | implementada (STEADY STATE; transiente só com DIRECT) | existente; transiente em 6 | 0007 - Beam_thermal |
| `*UNCOUPLED TEMPERATURE-DISPLACEMENT` | recusada | 6 | 0040 - UNCOUPLED_TEMP_DISP_thermomech2 |
| `*COUPLED TEMPERATURE-DISPLACEMENT` | recusada | 6 | 0035 - SPECIFIC_HEAT_ring4 |
| `*DYNAMIC` | parcial (DIRECT implicito; explicito e automatico recusados) | 7 | 0042 - DYNAMIC_dyncube |
| `*MODAL DYNAMIC` | implementada | 7 | 0043 - MODAL_DYNAMIC_dashpot1 |
| `*STEADY STATE DYNAMICS` | parcial (harmonico) | 7 | 0044 - STEADY_STATE_DYNAMICS_shellf2 |
| `*COMPLEX FREQUENCY` | recusada | 7 | 0047 - COMPLEX_FREQUENCY_rotor |
| `*VISCO` | recusada | 8 | 0053 - CREEP_beamcr4 |
| `*GREEN` | recusada | 11 | 0078 - GREEN_green1 |
| `*NO ANALYSIS` | recusada | 11 | 0079 - NO_ANALYSIS_beamnoan |
| `*MATRIX ASSEMBLE` | recusada | 11 | 0080 - MATRIX_ASSEMBLE_beampsuper2 |
| `*CRACK PROPAGATION` | recusada | 11 | 0081 - CRACK_PROPAGATION_crackIIcumhcf2 |
| `*HCF` | recusada | 11 | 0081 - CRACK_PROPAGATION_crackIIcumhcf2 |

### Cargas e condições iniciais

| carta | status atual | fase | exemplo |
|---|---|---|---|
| `*CLOAD` | parcial; F11a: momento de flexão concentrado em viga nativa aceito com aviso de diferença conhecida em relação ao CCX (D4); força transversal em B31 de um único elemento recusada (diferença > 5% contra o CCX) | existente | 0001 - Beam_2elem |
| `*DLOAD` | parcial (`P1..P6`, `GRAV`, `CENTRIF` + `AMPLITUDE` sem NLGEOM) | 1 (concluída); seguidora em 8 | 0012 - DLOAD_achtelc |
| `*DSLOAD` | parcial (pressão `P` em superfície `ELEMENT` + `OP`/`AMPLITUDE`, sem NLGEOM) | 1 (concluída); seguidora em 8 | 0014 - DSLOAD_beamd3 |
| `*AMPLITUDE` | suportada em estática linear, `NLGEOM` e `*PLASTIC` (`STEP TIME`/`TOTAL TIME`, `SHIFTX`/`SHIFTY`) | 1 e 8 (concluídas) | 0015 - AMPLITUDE_FRICTION_friction3 |
| `*TEMPERATURE` | implementada (F6, estática) | 6 | 0033 - EXPANSION_beam8t |
| `*INITIAL CONDITIONS` | parcial (F6: só TYPE=TEMPERATURE) | 6 | 0034 - INITIAL_CONDITIONS_INITIAL_STRAIN_INCREASE_inistrain2 |
| `*CFLUX` | implementada (F6) | 6 | 0037 - CFLUX_oneel20cf |
| `*DFLUX` | implementada (F6: S1..S6, BF) | 6 | 0036 - DFLUX_oneel20df |
| `*FILM` | implementada (F6) | 6 | 0038 - FILM_oneel20fi |
| `*RADIATE` | recusada | 6 | 0039 - RADIATE_oneel8ra |
| `*VIEWFACTOR` | recusada | 6 | 0041 - VIEWFACTOR_furnace |
| `*BASE MOTION` | recusada | 7 | 0046 - BASE_MOTION_beamdy7bm |
| `*MODAL DAMPING` | implementada (Rayleigh e direto) | 7 | 0044 - STEADY_STATE_DYNAMICS_shellf2 |
| `*INITIAL STRAIN INCREASE` | recusada | 11 | 0034 - INITIAL_CONDITIONS_INITIAL_STRAIN_INCREASE_inistrain2 |

### Saídas

| carta | status atual | fase | exemplo |
|---|---|---|---|
| `*NODE FILE` | parcial (`GLOBAL=YES` aceito; `GLOBAL=NO` recusado) | existente | 0001 - Beam_2elem |
| `*EL FILE` | parcial; F11d: EVOL, THE e ENER implementados em estática linear de sólidos 3D | 11 | 0082 - EL_FILE_patch_c3d8i |
| `*NODE PRINT` | parcial (`GLOBAL=YES` aceito; `GLOBAL=NO` recusado) | 0011 | 0011 - DENSITY_achtelg |
| `*EL PRINT` | parcial; F11d: CENT, EVOL, ENER e ELSE implementados em estática linear de sólidos 3D; ENER/ELSE somente com um passo | 0011 | 0011 - DENSITY_achtelg |
| `*OUTPUT` | parcial | 11 | 0084 - OUTPUT_beam_sens_ps13 |
| `*NODE OUTPUT` | parcial (via *OUTPUT) | 11 | — (sem deck na suíte) |
| `*ELEMENT OUTPUT` | parcial (via *OUTPUT) | 11 | — (sem deck na suíte) |
| `*SECTION PRINT` | recusada (F11d) | 11 | 0083 - SECTION_PRINT_capacitor |
| `*CONTACT FILE` | recusada | 9 | 0063 - CHANGE_SURFACE_BEHAVIOR_changesurfbeh |
| `*CONTACT OUTPUT` | recusada | 9 | — (sem deck na suíte) |
| `*CONTACT PRINT` | recusada | 9 | 0065 - CONTACT_PRINT_contactenergy |

### Controles, reinício e diversos

| carta | status atual | fase | exemplo |
|---|---|---|---|
| `*HEADING` | suportada (texto + detecção de unidades D8) | 0 (concluída) | 0011 - DENSITY_achtelg |
| `*PHYSICAL CONSTANTS` | lida (F6); só entra com `*RADIATE`, que segue recusado | 0 / 6 | 0039 - RADIATE_oneel8ra |
| `*CONTROLS` | recusada | 8 | 0049 - CONTROLS_GAP_CONDUCTANCE_contact7 |
| `*TIME POINTS` | recusada | 8 | 0050 - TIME_POINTS_beamnlptp |
| `*RESTART` | recusada (F11d: READ depende do binário .rin do CCX; ver docs/historico/Fases/FASE_11d_saidas_restart.md) | 11 | 0085 - RESTART_beamwrite |
| `*MODEL CHANGE` | recusada | 9 | 0059 - CLEARANCE_contact14 |
| `*SUBSTRUCTURE GENERATE` | recusada | 11 | 0086 - SUBSTRUCTURE_substructure |
| `*SUBSTRUCTURE MATRIX OUTPUT` | recusada | 11 | 0086 - SUBSTRUCTURE_substructure |
| `*RETAINED NODAL DOFS` | recusada | 11 | 0086 - SUBSTRUCTURE_substructure |
| `*GEOMETRIC TOLERANCES` | recusada | 11 | 0087 - GEOMETRIC_TOLERANCES_beamprand |

Total de cartas estruturais listadas: 120.

## Fora do escopo (23)

| grupo | carta | tratamento |
|---|---|---|
| CFD e redes de fluidos | `*CFD` | Plano posterior (D3); recusa explícita |
| CFD e redes de fluidos | `*FLUID CONSTANTS` | Plano posterior (D3); recusa explícita |
| CFD e redes de fluidos | `*FLUID SECTION` | Plano posterior (D3); recusa explícita |
| CFD e redes de fluidos | `*MASS FLOW` | Plano posterior (D3); recusa explícita |
| CFD e redes de fluidos | `*NETWORK MPC` | Plano posterior (D3); recusa explícita |
| CFD e redes de fluidos | `*VALUES AT INFINITY` | Plano posterior (D3); recusa explícita |
| CFD e redes de fluidos | `*SPECIFIC GAS CONSTANT` | Plano posterior (D3); recusa explícita |
| Eletromagnetismo | `*ELECTRICAL CONDUCTIVITY` | Plano posterior (D3); recusa explícita |
| Eletromagnetismo | `*ELECTROMAGNETICS` | Plano posterior (D3); recusa explícita |
| Eletromagnetismo | `*MAGNETIC PERMEABILITY` | Plano posterior (D3); recusa explícita |
| Otimização e sensibilidade | `*CONSTRAINT` | Fora da análise estrutural direta; recusa explícita até o Valdir decidir |
| Otimização e sensibilidade | `*DESIGN RESPONSE` | Fora da análise estrutural direta; recusa explícita até o Valdir decidir |
| Otimização e sensibilidade | `*DESIGN VARIABLES` | Fora da análise estrutural direta; recusa explícita até o Valdir decidir |
| Otimização e sensibilidade | `*FEASIBLE DIRECTION` | Fora da análise estrutural direta; recusa explícita até o Valdir decidir |
| Otimização e sensibilidade | `*FILTER` | Fora da análise estrutural direta; recusa explícita até o Valdir decidir |
| Otimização e sensibilidade | `*GEOMETRIC CONSTRAINT` | Fora da análise estrutural direta; recusa explícita até o Valdir decidir |
| Otimização e sensibilidade | `*OBJECTIVE` | Fora da análise estrutural direta; recusa explícita até o Valdir decidir |
| Otimização e sensibilidade | `*ROBUST DESIGN` | Fora da análise estrutural direta; recusa explícita até o Valdir decidir |
| Otimização e sensibilidade | `*SENSITIVITY` | Fora da análise estrutural direta; recusa explícita até o Valdir decidir |
| Refino de malha e correlação | `*REFINE MESH` | Ligadas a sensibilidade/robust design; recusa explícita até o Valdir decidir |
| Refino de malha e correlação | `*USE REFINED MESH` | Ligadas a sensibilidade/robust design; recusa explícita até o Valdir decidir |
| Refino de malha e correlação | `*INITIAL MESH` | Ligadas a sensibilidade/robust design; recusa explícita até o Valdir decidir |
| Refino de malha e correlação | `*CORRELATION LENGTH` | Ligadas a sensibilidade/robust design; recusa explícita até o Valdir decidir |

Total fora do escopo: 23. Soma: 143.

## Térmico acoplado

Recomendação: manter dentro do escopo estrutural as tensões térmicas (`*EXPANSION`, `*TEMPERATURE`, `*UNCOUPLED TEMPERATURE-DISPLACEMENT`) e o `*COUPLED TEMPERATURE-DISPLACEMENT`, porque produzem tensão e deslocamento. O deck do FreeCAD das rodas já traz `*EXPANSION`. A condução térmica entra como meio de obter o campo de temperatura.


## Fase 6 (30/12/2026)

Ver docs/historico/Fases/FASE_06_termica.md. Condução permanente com CFLUX/DFLUX/FILM, estática com carga térmica (iso e ortotrópico) e transiente com DIRECT implementados; RADIATE, transiente sem DIRECT e DELTMX seguem recusados.

## Fase 11a (30/12/2026)

Classificação da suíte oficial do CCX 2.23 em docs/historico/Fases/FASE_11a_suite_oficial.md. CPS/CPE (F11b, estática linear) integrados em `dev` (`fd270a5`; ver `docs/historico/Fases/FASE_11b_2D.md`); CAX3/CAX4/CAX4R/CAX6/CAX8/CAX8R (F11c, estática linear) implementados sobre esse `dev` (ver `docs/historico/Fases/FASE_11c_CAX.md`); CAX com NLGEOM, contato, térmica, *FREQUENCY e misturas continua recusado explicitamente. CFD e eletromagnetismo continuam recusados (D3). Nenhum aceite silencioso restante.

Atualização sobre a F10 (dev 1cbf031): correções de *ELASTIC dependente de temperatura (a rigidez usa E e ν da temperatura), *EQUATION com *TRANSFORM, Newton em rotação de corpo rígido e número de modos em cascas/vigas nativas. Zero falhas e zero aceites silenciosos na suíte oficial.

## Fase 11d (30/12/2026)

Saídas CENT, EVOL, THE, ENER e ELSE implementadas em estática linear de sólidos 3D; NOE em sólidos, ERR, *SECTION PRINT, saídas de contato (*CONTACT PRINT/FILE/OUTPUT) e *RESTART encerram o plano como recusas D1. Pacote oficial: 84 APROVADO, 554 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO. Ver docs/historico/Fases/FASE_11d_saidas_restart.md.
