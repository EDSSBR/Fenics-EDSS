# 07 — Testes do Fenics-EDSS

Anexo de [01_ARQUITETURA.md](01_ARQUITETURA.md), seção 4.6. Lista gerada com `pytest --collect-only -q` dentro da imagem `edss/fenicsx:dev` (`33180f8f7f1d`) sobre o commit `68b066d`, em 31/12/2026.

**Total: 517 testes em 34 arquivos.** Os scripts `tests/run_fc_*.py` e `tests/fc_verify_meshes.py` são utilitários de verificação e não entram na coleta do pytest.

Para rodar:

```bash
docker run --rm -v "$PWD:/app" -w /app edss/fenicsx:dev python3 -m pytest tests -q -p no:cacheprovider
```

## Resumo por categoria

| Categoria | Arquivos | Testes | O que verifica |
|---|---|---:|---|
| Base, parser e contrato por job | `test_templates.py`, `test_parser_cards.py`, `test_output_dir.py`, `test_inp_generico.py` | 45 | Templates JSON, roteamento de *HEAT TRANSFER e *HYPERELASTIC, isolamento da saída por job, caminho genérico do .inp (capacidades, restrições, semântica de passos, materiais sem fallback). |
| Perfil FC e verificação C3D4 | `test_fc_profile.py`, `test_fc_assembly_maps.py`, `test_fc_b1_mesh.py`, `test_fc_patch_hydrostatic.py`, `test_fc_solver_axial.py` | 50 | Whitelist e recusas do perfil FC, mapas INP/DOF, benchmark B1, patch test T2 e hidrostático T0, prisma axial contra Hooke. |
| Elementos sólidos e cargas (11/2026) | `test_c3d10.py`, `test_dload.py`, `test_hyper.py` | 41 | C3D10 com a regra de integração do CCX, *DLOAD de pressão P1..P6 e semântica de passos, Neo-Hooke com NLGEOM, contra o CCX 2.23. |
| Fases 0 e 1: validador estrito, densidade, unidades e estática completa | `test_strict_validator_f0.py`, `test_body_density_units.py`, `test_phase1_static.py`, `test_f01_review_fixes.py` | 82 | Recusas D1 antes do solve, *DENSITY e D7, GRAV/CENTRIF, conversão de unidades (D8), *SURFACE, *DSLOAD, *AMPLITUDE, *INCLUDE e regressões das correções do Luiz. |
| Fase 2: vínculos lineares e molas | `test_phase2_constraints.py` | 17 | *EQUATION, *SPRING, *RIGID BODY, recusa de *MPC e conflitos de DOF dependente. |
| Fase 3: sólidos 3D | `test_phase3_solids3d.py`, `test_phase3_review_fixes.py` | 13 | C3D20, C3D20R e C3D6 (integração de 2 pontos do CCX); recusa de C3D15, C3D8R e C3D8I. |
| Fases 4 e 4.1: materiais e coordenadas | `test_phase4_materials.py`, `test_phase41_local_output.py` | 31 | ORTHO/ENGINEERING CONSTANTS/ANISO, *ORIENTATION, *TRANSFORM e saída no sistema local. |
| Fase 5: modal e flambagem | `test_phase5_eigen.py`, `test_phase5_buckle_final.py` | 20 | *FREQUENCY e *BUCKLE com SLEPc contra o CCX. |
| Fase 6: térmica | `test_phase6_luiz_fixes.py` | 11 | Condução, k(T), tensões térmicas e transiente; correções da revisão do Luiz. |
| Fase 7: dinâmica | `test_phase7_dynamics.py` | 13 | *DYNAMIC, *MODAL DYNAMIC e *STEADY STATE DYNAMICS contra o CCX 2.23. |
| Fase 8: NLGEOM e plasticidade | `test_phase8_nonlinear.py`, `test_phase8_integration.py` | 25 | NLGEOM estático, *PLASTIC J2 e integração com as fases 5, 6 e 7. |
| Fase 9: contato e TIE | `test_phase9_contact.py` | 21 | *TIE e *CONTACT PAIR NODE TO SURFACE (LINEAR/EXPONENTIAL, *CLEARANCE). |
| Fase 10: cascas e vigas | `test_phase10_shells_beams.py` | 41 | Cascas Reissner-Mindlin e vigas Timoshenko nativas contra soluções analíticas e o CCX. |
| Fase 11a: suíte oficial e correções da F10 | `test_phase11a_suite.py`, `test_phase11a_f10.py` | 36 | Recusas D1 da suíte oficial do CCX e correções da F10, pela CLI. |
| Fase 11b: estado plano CPS/CPE | `test_phase11b_plane2d.py` | 40 | Elementos 2D nativos, pela CLI. |
| Fase 11c: axissimétricos CAX | `test_phase11c_cax.py` | 14 | CAX3 a CAX8R, Lamé e flexão 4R contra o CCX, pela CLI. |
| Fase 11d: saídas e *RESTART | `test_phase11d_outputs_restart.py` | 17 | CENT, EVOL, THE, ENER, ELSE, E(T) e nu(T) nos pontos de integração e recusas D1. |
| **Total** | **34** | **517** | |

## Lista completa

### Base, parser e contrato por job

Templates JSON, roteamento de *HEAT TRANSFER e *HYPERELASTIC, isolamento da saída por job, caminho genérico do .inp (capacidades, restrições, semântica de passos, materiais sem fallback).

#### `tests/test_templates.py` (8)

- `test_linear_elasticity_params_default`
- `test_linear_elasticity_params_invalid_E`
- `test_linear_elasticity_params_invalid_nu`
- `test_heat_params_default`
- `test_heat_params_invalid_mesh`
- `test_hyperelasticity_params_default`
- `test_hyperelasticity_params_invalid_nu`
- `test_params_json_exists`

#### `tests/test_parser_cards.py` (5)

- `test_heat_transfer_roteia_termico`
- `test_hyperelastic_roteia_e_le_parametros`
- `test_hiperelastico_sem_nlgeom_ainda_roteia`
- `test_estatica_linear_continua_linear`
- `test_get_material_for_element_retorna_fallback_e_elset`

#### `tests/test_output_dir.py` (7)

- `test_cli_padrao_nao_cria_saida_global`
- `test_cli_output_dir_formas_equivalentes`
- `test_cli_rejeita_opcao_desconhecida_e_diretorio_vazio`
- `test_prepare_grava_so_no_diretorio_do_job`
- `test_dois_jobs_nao_compartilham_diretorio`
- `test_pvd_fica_com_caminhos_relativos_dentro_do_diretorio`
- `test_pvd_nao_segue_referencia_fora_do_diretorio`

#### `tests/test_inp_generico.py` (25)

- `test_hyper_neo_hooke_e_aceito`
- `test_cartao_nao_implementado_ou_desconhecido[*CREEP\n1e-10, 3., 0.\n-CREEP nao implementado]`
- `test_cartao_nao_implementado_ou_desconhecido[*GAP, ELSET=E1\n0.1, 0., 0., 1.\n-GAP nao implementado]`
- `test_cartao_nao_implementado_ou_desconhecido[*CARTAO INVENTADO\n-nao reconhecido]`
- `test_elemento_nao_implementado`
- `test_heat_transiente_implementado_exige_specific_heat_e_density`
- `test_cload_fora_do_step_e_erro`
- `test_nset_inexistente_e_erro`
- `test_cload_aceita_nset_e_generate`
- `test_elemento_em_linhas_de_continuacao`
- `test_elemento_sem_secao_e_erro`
- `test_secao_com_material_inexistente_e_erro`
- `test_termico_exige_conductivity`
- `test_cload_repetido_no_passo_soma_e_passo_novo_substitui`
- `test_boundary_do_modelo_persiste_e_op_new_remove`
- `test_dois_passos_mecanico_e_termico_nao_implementado`
- `test_restricoes_da_configuracao`
- `test_cli_solver_auto_e_restricoes`
- `test_exemplos_c3d8_batem_umax_do_ccx[beam_2elem]`
- `test_exemplos_c3d8_batem_umax_do_ccx[beam_multimat]`
- `test_exemplos_c3d8_batem_umax_do_ccx[beam_multistep]`
- `test_exemplos_c3d8_batem_umax_do_ccx[beam_nset]`
- `test_exemplos_c3d8_batem_umax_do_ccx[simple_beam]`
- `test_termico_bimaterial_serie_analitico`
- `test_solver_auto_escolhe_pelo_limite`

### Perfil FC e verificação C3D4

Whitelist e recusas do perfil FC, mapas INP/DOF, benchmark B1, patch test T2 e hidrostático T0, prisma axial contra Hooke.

#### `tests/test_fc_profile.py` (29)

- `test_fc_aceita_c3d4_estatico_e_bc_duas_colunas`
- `test_fc_rejeita_type_ausente`
- `test_fc_rejeita_c3d8`
- `test_fc_rejeita_multistep`
- `test_fc_rejeita_bloqueados_e_desconhecidos[*DLOAD\nEall, P1, 1.0\n-DLOAD]`
- `test_fc_rejeita_bloqueados_e_desconhecidos[*NLGEOM\n-NLGEOM]`
- `test_fc_rejeita_bloqueados_e_desconhecidos[*HEAT TRANSFER\n-HEAT TRANSFER]`
- `test_fc_rejeita_bloqueados_e_desconhecidos[*HYPERELASTIC, NEO HOOKE\n1.0, 0.1\n-HYPERELASTIC]`
- `test_fc_rejeita_bloqueados_e_desconhecidos[*PLASTIC\n-PLASTIC]`
- `test_fc_rejeita_bloqueados_e_desconhecidos[*FREQUENCY\n-FREQUENCY]`
- `test_fc_rejeita_bloqueados_e_desconhecidos[*TEMPERATURE\n1, 20\n-TEMPERATURE]`
- `test_fc_rejeita_bloqueados_e_desconhecidos[*INITIAL CONDITIONS, TYPE=TEMPERATURE\nNall, 20\n-INITIAL CONDITIONS]`
- `test_fc_rejeita_bloqueados_e_desconhecidos[*FOO\n-whitelist]`
- `test_fc_ignora_metadados_explicitos`
- `test_fc_aceita_el_print`
- `test_element_sem_type_e_erro_sem_default_c3d8`
- `test_cli_profile_e_units`
- `test_principais_algebricos_com_sinal`
- `test_fc_rejeita_output_frequency_nao_honrada`
- `test_fc_aceita_output_frequency_1`
- `test_fc_rejeita_expansion_com_temperatura`
- `test_parse_nao_afirma_solver_valido`
- `test_cli_parse_only`
- `test_run_status_e_lixo_velho_nao_contam`
- `test_principais_compressao_uniaxial_e_cisalhamento`
- `test_fc_rejeita_boundary_3_colunas_valor`
- `test_fc_aceita_boundary_4_colunas_valor`
- `test_t0_hidrostatico_von_mises`
- `test_cli_solver_cg_gamg`

#### `tests/test_fc_assembly_maps.py` (4)

- `test_coord_lookup_unique_and_loose_fallback`
- `test_coord_lookup_rejects_duplicates`
- `test_get_material_for_element_is_not_quadratic`
- `test_locator_matches_geometrical_and_groups_bcs`

#### `tests/test_fc_b1_mesh.py` (3)

- `test_b1_volumes_e_cargas_consistentes`
- `test_b1_niveis_homologos`
- `test_tet_sphere_intersection_volume`

#### `tests/test_fc_patch_hydrostatic.py` (8)

- `test_t0_posprocessador_hidrostatico_proposto`
- `test_t2_patch_dirichlet_contorno`
- `test_t2_patch_12_permutacoes_pares`
- `test_t2_patch_tracao_dirichlet_parcial`
- `test_t0_hidrostatico_solver_lu`
- `test_t0_hidrostatico_solver_cg_gamg`
- `test_fixtures_inp_existem_e_sao_c3d4`
- `test_t2_e_t0_via_fixture_arquivo`

#### `tests/test_fc_solver_axial.py` (6)

- `test_axial_compressao_cload_dofs_livres`
- `test_axial_deslocamento_prescrito_nao_zero`
- `test_parse_only_nao_gera_manifesto_de_sucesso`
- `test_solver_singular_nao_e_sucesso`
- `test_cli_singular_exit_e_status_failed`
- `test_axial_cg_gamg_vs_lu`

### Elementos sólidos e cargas (11/2026)

C3D10 com a regra de integração do CCX, *DLOAD de pressão P1..P6 e semântica de passos, Neo-Hooke com NLGEOM, contra o CCX 2.23.

#### `tests/test_c3d10.py` (5)

- `test_c3d10_bate_com_calculix[beam_c3d10_curvo]`
- `test_c3d10_bate_com_calculix[simple_beam_c3d10]`
- `test_c3d10_patch_distorcido_reproduz_campo_linear`
- `test_no_solto_e_aceito_e_carga_nele_e_erro`
- `test_c3d10_termico_bimaterial_analitico`

#### `tests/test_dload.py` (17)

- `test_dload_semantica_de_passos_bate_com_calculix[a2_dup_mesmo_cartao_id]`
- `test_dload_semantica_de_passos_bate_com_calculix[a_dup_mesmo_passo]`
- `test_dload_semantica_de_passos_bate_com_calculix[b_passo_novo_substitui]`
- `test_dload_semantica_de_passos_bate_com_calculix[beam_dload]`
- `test_dload_semantica_de_passos_bate_com_calculix[c_op_new]`
- `test_dload_semantica_de_passos_bate_com_calculix[d_sem_dload_no_passo2]`
- `test_beam_dload_von_mises`
- `test_dload_todas_as_faces_bate_com_calculix[p_c3d10]`
- `test_dload_todas_as_faces_bate_com_calculix[p_c3d10_curvo]`
- `test_dload_todas_as_faces_bate_com_calculix[p_c3d4]`
- `test_dload_todas_as_faces_bate_com_calculix[p_c3d8]`
- `test_dload_todas_as_faces_bate_com_calculix[p_c3d8_distorcido]`
- `test_dload_fora_do_escopo_e_erro_explicito[1, P4, 1.0\n-InpNotImplementedError-face interna]`
- `test_dload_fora_do_escopo_e_erro_explicito[Eall, BX, 1.0\n-InpNotImplementedError-BX nao implementado]`
- `test_dload_fora_do_escopo_e_erro_explicito[2, P7, 1.0\n-InpNotImplementedError-P7 nao implementado]`
- `test_dload_fora_do_escopo_e_erro_explicito[Nada, P1, 1.0\n-FCProfileError-ELSET inexistente]`
- `test_dload_fora_do_escopo_e_erro_explicito[99, P1, 1.0\n-FCProfileError-elemento inexistente]`

#### `tests/test_hyper.py` (19)

- `test_0003_beam_hyper_bate_com_calculix_no_a_no`
- `test_nlgeom_bate_com_calculix[bloco_nh_c3d10]`
- `test_nlgeom_bate_com_calculix[bloco_nh_c3d4]`
- `test_nlgeom_bate_com_calculix[bloco_nh_c3d8]`
- `test_nlgeom_bate_com_calculix[svk_2p_nl_sem]`
- `test_nlgeom_bate_com_calculix[svk_2p_sem_nl]`
- `test_nlgeom_bate_com_calculix[viga_svk_c3d4]`
- `test_nlgeom_bate_com_calculix[viga_svk_c3d8]`
- `test_outras_formas_hiperelasticas_nao_implementadas[*HYPERELASTIC, MOONEY-RIVLIN\n0.5, 0.1, 0.04\n-MOONEY-RIVLIN nao implementado]`
- `test_outras_formas_hiperelasticas_nao_implementadas[*HYPERELASTIC, OGDEN, N=1\n1.0, 2.0, 0.04\n-OGDEN, N nao implementado]`
- `test_outras_formas_hiperelasticas_nao_implementadas[*HYPERELASTIC, POLYNOMIAL, N=2\n1, 2, 3, 4, 5, 6, 7\n-POLYNOMIAL, N nao implementado]`
- `test_outras_formas_hiperelasticas_nao_implementadas[*HYPERELASTIC, YEOH\n1, 2, 3, 0.1, 0, 0\n-YEOH nao implementado]`
- `test_outras_formas_hiperelasticas_nao_implementadas[*HYPERELASTIC, ARRUDA-BOYCE\n1, 2, 0.1\n-ARRUDA-BOYCE nao implementado]`
- `test_outras_formas_hiperelasticas_nao_implementadas[*HYPERELASTIC\n0.5, 0.1, 0.04\n-Mooney-Rivlin]`
- `test_outras_formas_hiperelasticas_nao_implementadas[*HYPERELASTIC, NEO HOOKE\n0.5, 0.04, 20.\n0.6, 0.04, 100.\n-dependente de temperatura]`
- `test_material_hiperelastico_invalido_e_erro[*HYPERELASTIC, NEO HOOKE\n0.5, 0.0\n-incompressivel]`
- `test_material_hiperelastico_invalido_e_erro[*ELASTIC\n10, 0.3\n*HYPERELASTIC, NEO HOOKE\n0.5, 0.04\n-ao mesmo tempo]`
- `test_nlgeom_no_depois_de_nlgeom_e_dload_com_nlgeom_sao_erro`
- `test_semantica_nlgeom_como_o_calculix`

### Fases 0 e 1: validador estrito, densidade, unidades e estática completa

Recusas D1 antes do solve, *DENSITY e D7, GRAV/CENTRIF, conversão de unidades (D8), *SURFACE, *DSLOAD, *AMPLITUDE, *INCLUDE e regressões das correções do Luiz.

#### `tests/test_strict_validator_f0.py` (24)

- `test_parametros_nao_implementados_recusados_com_carta_param_e_linha[*NODE, NSET=NALL, SYSTEM=C\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n*ELEMENT, TYPE=C3D8, ELSET=EALL\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*NSET, NSET=FIX\n1, 4, 5, 8\n*MATERIAL, NAME=MAT\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=MAT\n*BOUNDARY\nFIX, 1, 3, 0.\n*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n-NODE-SYSTEM]`
- `test_parametros_nao_implementados_recusados_com_carta_param_e_linha[*NODE, NSET=NALL, INPUT=nodes.inc\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n*ELEMENT, TYPE=C3D8, ELSET=EALL\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*NSET, NSET=FIX\n1, 4, 5, 8\n*MATERIAL, NAME=MAT\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=MAT\n*BOUNDARY\nFIX, 1, 3, 0.\n*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n-NODE-INPUT]`
- `test_parametros_nao_implementados_recusados_com_carta_param_e_linha[*NODE, NSET=NALL\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n*ELEMENT, TYPE=C3D8, ELSET=EALL\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*NSET, NSET=FIX\n1, 4, 5, 8\n*MATERIAL, NAME=MAT\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=MAT\n*BOUNDARY\nFIX, 1, 3, 0.\n*STEP, AMPLITUDE=STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n-STEP-AMPLITUDE]`
- `test_parametros_nao_implementados_recusados_com_carta_param_e_linha[*NODE, NSET=NALL\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n*ELEMENT, TYPE=C3D8, ELSET=EALL\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*NSET, NSET=FIX\n1, 4, 5, 8\n*MATERIAL, NAME=MAT\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=MAT, ORIENTATION=ORI1\n*BOUNDARY\nFIX, 1, 3, 0.\n*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n-SOLID SECTION-ORIENTATION]`
- `test_parametros_nao_implementados_recusados_com_carta_param_e_linha[*NODE, NSET=NALL\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n*ELEMENT, TYPE=C3D8, ELSET=EALL\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*NSET, NSET=FIX\n1, 4, 5, 8\n*MATERIAL, NAME=MAT\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=MAT\n*BOUNDARY\nFIX, 1, 3, 0.\n*STEP\n*STATIC, SOLVER=SPOOLES\n*CLOAD\n2, 1, 10.\n*END STEP\n-STATIC-SOLVER0]`
- `test_parametros_nao_implementados_recusados_com_carta_param_e_linha[*NODE, NSET=NALL\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n*ELEMENT, TYPE=C3D8, ELSET=EALL\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*NSET, NSET=FIX\n1, 4, 5, 8\n*MATERIAL, NAME=MAT\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=MAT\n*BOUNDARY\nFIX, 1, 3, 0.\n*STEP\n*STATIC, SOLVER=SPOOLES\n*CLOAD\n2, 1, 10.\n*END STEP\n-STATIC-SOLVER1]`
- `test_parametros_nao_implementados_recusados_com_carta_param_e_linha[*NODE, NSET=NALL\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n*ELEMENT, TYPE=C3D8, ELSET=EALL\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*NSET, NSET=FIX\n1, 4, 5, 8\n*MATERIAL, NAME=MAT\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=MAT\n*BOUNDARY\nFIX, 1, 3, 0.\n*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*NODE FILE, FREQUENCY=2\nU\n*END STEP\n-NODE FILE-FREQUENCY]`
- `test_parametros_nao_implementados_recusados_com_carta_param_e_linha[*NODE, NSET=NALL\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n*ELEMENT, TYPE=C3D8, ELSET=EALL\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*NSET, NSET=FIX\n1, 4, 5, 8\n*MATERIAL, NAME=MAT\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=MAT\n*BOUNDARY\nFIX, 1, 3, 0.\n*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*NODE FILE, GLOBAL=NO\nU\n*END STEP\n-NODE FILE-GLOBAL]`
- `test_parametros_nao_implementados_recusados_com_carta_param_e_linha[*NODE, NSET=NALL\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n*ELEMENT, TYPE=C3D8, ELSET=EALL\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*NSET, NSET=FIX\n1, 4, 5, 8\n*MATERIAL, NAME=MAT\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=MAT\n*BOUNDARY\nFIX, 1, 3, 0.\n*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*EL FILE, FREQUENCY=2\nS\n*END STEP\n-EL FILE-FREQUENCY]`
- `test_parametros_nao_implementados_recusados_com_carta_param_e_linha[*NODE, NSET=NALL\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n*ELEMENT, TYPE=C3D8, ELSET=EALL\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*NSET, NSET=FIX\n1, 4, 5, 8\n*MATERIAL, NAME=MAT\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=MAT\n*BOUNDARY\nFIX, 1, 3, 0.\n*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*EL FILE, GLOBAL=FOO\nS\n*END STEP\n-EL FILE-GLOBAL]`
- `test_elastic_dependente_de_temperatura_recusado_duas_linhas`
- `test_elastic_dependente_de_temperatura_recusado_terceira_coluna`
- `test_freecad_step_inc_e_output_frequency_1_aceitos_em_estatica_linear`
- `test_step_inc_aceito_em_nlgeom_fase8`
- `test_output_frequency_diferente_de_1_recusado`
- `test_expansion_aceito_sem_fisica_termica_e_recusado_com_termica`
- `test_physical_constants_aceito_em_estatica_e_recusado_com_radiacao`
- `test_campo_saida_nao_implementado_recusado_antes_do_solve[*NODE FILE-NT]`
- `test_campo_saida_nao_implementado_recusado_antes_do_solve[*EL FILE-CEEQ]`
- `test_campo_saida_nao_implementado_recusado_antes_do_solve[*EL FILE-HFL]`
- `test_campo_saida_nao_implementado_recusado_antes_do_solve[*NODE PRINT, NSET=NALL-NT]`
- `test_campo_saida_nao_implementado_recusado_antes_do_solve[*EL PRINT, ELSET=EALL-CEEQ]`
- `test_c3d20r_recusado_como_nao_implementado_e_nao_incompleto`
- `test_cli_exit_2_antes_do_solve_para_parametro_e_campo_invalidos`

#### `tests/test_body_density_units.py` (27)

- `test_grav_centrif_igual_ccx[C3D8-GRAV]`
- `test_grav_centrif_igual_ccx[C3D8-CENTRIF]`
- `test_grav_centrif_igual_ccx[C3D4-GRAV]`
- `test_grav_centrif_igual_ccx[C3D4-CENTRIF]`
- `test_grav_centrif_igual_ccx[C3D10-GRAV]`
- `test_grav_centrif_igual_ccx[C3D10-CENTRIF]`
- `test_grav_peso_total`
- `test_sem_density_usa_agua_com_aviso[C3D8]`
- `test_sem_density_usa_agua_com_aviso[C3D4]`
- `test_sem_density_usa_agua_com_aviso[C3D10]`
- `test_density_dependente_de_temperatura_recusada`
- `test_parser_density`
- `test_body_nlgeom_recusado`
- `test_deck_si_convertido_igual_mm[C3D8-GRAV]`
- `test_deck_si_convertido_igual_mm[C3D8-CENTRIF]`
- `test_deck_si_convertido_igual_mm[C3D4-GRAV]`
- `test_deck_si_convertido_igual_mm[C3D4-CENTRIF]`
- `test_deck_si_convertido_igual_mm[C3D10-GRAV]`
- `test_deck_si_convertido_igual_mm[C3D10-CENTRIF]`
- `test_heading_si`
- `test_sem_indicacao_assume_mm`
- `test_indicacao_ambigua_ou_parcial_recusada[** Unidades: mm, N]`
- `test_indicacao_ambigua_ou_parcial_recusada[** Units: mm]`
- `test_indicacao_ambigua_ou_parcial_recusada[** Unidades: mm, N, kg, s]`
- `test_indicacao_ambigua_ou_parcial_recusada[** Unidades: cm, N, kg, s]`
- `test_indicacao_ambigua_ou_parcial_recusada[** all units in mm]`
- `test_indicacoes_conflitantes_recusadas`

#### `tests/test_phase1_static.py` (10)

- `test_eval_amplitude_interpolacao_clamping_e_shifts`
- `test_amplitude_step_time_vs_total_time_em_dois_passos`
- `test_surface_extensivel_e_tipo_node`
- `test_dsload_em_surface_node_ou_inexistente_recusado`
- `test_dsload_op_new_limpa_pressao_e_gravidade_como_ccx`
- `test_dsload_e_amplitude_recusados_em_nlgeom`
- `test_include_relativo_e_aninhado`
- `test_include_arquivo_faltando_erro_explicito`
- `test_include_circular_erro_explicito`
- `test_regressao_numerica_surface_dsload_amplitude_include_vs_ccx223`

#### `tests/test_f01_review_fixes.py` (21)

- `test_include_dois_niveis_relativo_ao_deck_raiz_vs_ccx223`
- `test_include_relativo_ao_arquivo_incluido_recusado`
- `test_passo_com_carga_nula_apos_op_new_vs_ccx223`
- `test_boundary_amplitude_fora_de_step_recusado[False]`
- `test_boundary_amplitude_fora_de_step_recusado[True]`
- `test_tetraedro_aceita_s1_a_s4[S1-C3D4]`
- `test_tetraedro_aceita_s1_a_s4[S1-C3D10]`
- `test_tetraedro_aceita_s1_a_s4[S2-C3D4]`
- `test_tetraedro_aceita_s1_a_s4[S2-C3D10]`
- `test_tetraedro_aceita_s1_a_s4[S3-C3D4]`
- `test_tetraedro_aceita_s1_a_s4[S3-C3D10]`
- `test_tetraedro_aceita_s1_a_s4[S4-C3D4]`
- `test_tetraedro_aceita_s1_a_s4[S4-C3D10]`
- `test_tetraedro_recusa_faces_5_e_6_antes_do_solve[SURFACE-5-C3D4]`
- `test_tetraedro_recusa_faces_5_e_6_antes_do_solve[SURFACE-5-C3D10]`
- `test_tetraedro_recusa_faces_5_e_6_antes_do_solve[SURFACE-6-C3D4]`
- `test_tetraedro_recusa_faces_5_e_6_antes_do_solve[SURFACE-6-C3D10]`
- `test_tetraedro_recusa_faces_5_e_6_antes_do_solve[DLOAD-5-C3D4]`
- `test_tetraedro_recusa_faces_5_e_6_antes_do_solve[DLOAD-5-C3D10]`
- `test_tetraedro_recusa_faces_5_e_6_antes_do_solve[DLOAD-6-C3D4]`
- `test_tetraedro_recusa_faces_5_e_6_antes_do_solve[DLOAD-6-C3D10]`

### Fase 2: vínculos lineares e molas

*EQUATION, *SPRING, *RIGID BODY, recusa de *MPC e conflitos de DOF dependente.

#### `tests/test_phase2_constraints.py` (17)

- `test_mpc_nao_linear_recusado_citando_ccx_sec_7_92[PLANE]`
- `test_mpc_nao_linear_recusado_citando_ccx_sec_7_92[STRAIGHT]`
- `test_mpc_nao_linear_recusado_citando_ccx_sec_7_92[BEAM]`
- `test_spring_nonlinear_orientation_e_temp_recusados`
- `test_rigid_body_nlgeom_e_rot_node_solido_recusados`
- `test_equation_nlgeom_e_dof_invalido_recusados`
- `test_0020_springa_equation_bate_ccx223_em_lu_e_cg_gamg[lu]`
- `test_0020_springa_equation_bate_ccx223_em_lu_e_cg_gamg[cg-gamg]`
- `test_spring_unidades_m_n_kg_s_convertidas_corretamente`
- `test_rigid_body_nset_rotacao_e_momento_e_elset_automatico`
- `test_equation_remove_e_remove_all_em_dois_passos`
- `test_equation_dependente_com_boundary_recusado_antes_do_solve`
- `test_equation_mesmo_dof_dependente_em_duas_equacoes_recusado_antes_do_solve`
- `test_equation_termos_independentes_com_boundary_e_remocao_aceitos`
- `test_rigid_body_com_boundary_em_no_do_corpo_recusado_antes_do_solve`
- `test_equation_dependente_em_no_de_rigid_body_recusado_antes_do_solve`
- `test_rigid_body_boundary_no_ref_node_e_equation_independente_aceitos`

### Fase 3: sólidos 3D

C3D20, C3D20R e C3D6 (integração de 2 pontos do CCX); recusa de C3D15, C3D8R e C3D8I.

#### `tests/test_phase3_solids3d.py` (8)

- `test_hex20_aceito[C3D20]`
- `test_hex20_aceito[C3D20R]`
- `test_c3d6_aceito`
- `test_nao_implementados_recusados_exit_2[C3D15-6]`
- `test_nao_implementados_recusados_exit_2[C3D8R-8]`
- `test_nao_implementados_recusados_exit_2[C3D8I-8]`
- `test_malha_mista_c3d8_c3d20_recusada`
- `test_hex20_elemento_serendipity_nodal`

#### `tests/test_phase3_review_fixes.py` (5)

- `test_c3d6_contra_ccx223[wedge_dist-5.482811e-06]`
- `test_c3d6_contra_ccx223[c3d6-5.230933526e-06]`
- `test_c3d6_quadratura_ccx`
- `test_c3d15_recusado_antes_do_despacho`
- `test_solver_run_falso_sem_condicoes_de_contorno`

### Fases 4 e 4.1: materiais e coordenadas

ORTHO/ENGINEERING CONSTANTS/ANISO, *ORIENTATION, *TRANSFORM e saída no sistema local.

#### `tests/test_phase4_materials.py` (17)

- `test_ortho_equivalente_isotropico`
- `test_engineering_constants_equivalente_isotropico`
- `test_orientation_girada_em_material_isotropico_nao_altera`
- `test_transform_retangular_carga_local_equivale_global`
- `test_node_system_continua_recusado`
- `test_orientation_inexistente_recusada`
- `test_elastic_tipo_desconhecido_recusado`
- `test_saida_nodal_global_yes_aceita_com_transform[NODE PRINT, NSET=NALL]`
- `test_saida_nodal_global_yes_aceita_com_transform[NODE FILE]`
- `test_saida_nodal_global_local_ou_invalido_recusado[False-NO-NODE PRINT, NSET=NALL]`
- `test_saida_nodal_global_local_ou_invalido_recusado[False-NO-NODE FILE]`
- `test_saida_nodal_global_local_ou_invalido_recusado[False-FOO-NODE PRINT, NSET=NALL]`
- `test_saida_nodal_global_local_ou_invalido_recusado[False-FOO-NODE FILE]`
- `test_saida_nodal_global_local_ou_invalido_recusado[True-NO-NODE PRINT, NSET=NALL]`
- `test_saida_nodal_global_local_ou_invalido_recusado[True-NO-NODE FILE]`
- `test_saida_nodal_global_local_ou_invalido_recusado[True-FOO-NODE PRINT, NSET=NALL]`
- `test_saida_nodal_global_local_ou_invalido_recusado[True-FOO-NODE FILE]`

#### `tests/test_phase41_local_output.py` (14)

- `test_anel_pontos_integracao_contra_ccx[default]`
- `test_anel_pontos_integracao_contra_ccx[local]`
- `test_anel_pontos_integracao_contra_ccx[global]`
- `test_vtu_local_independe_de_global`
- `test_elemento_sem_orientation_continua_global`
- `test_modelo_sem_orientation_mantem_saida_anterior`
- `test_el_file_global[-]`
- `test_el_file_global[, GLOBAL=YES-]`
- `test_el_file_global[, GLOBAL=NO-CYL]`
- `test_global_invalido_recusado_antes_do_solve[FOO-*EL PRINT, ELSET=EALL]`
- `test_global_invalido_recusado_antes_do_solve[FOO-*EL FILE]`
- `test_global_invalido_recusado_antes_do_solve[-*EL PRINT, ELSET=EALL]`
- `test_global_invalido_recusado_antes_do_solve[-*EL FILE]`
- `test_global_por_passo`

### Fase 5: modal e flambagem

*FREQUENCY e *BUCKLE com SLEPc contra o CCX.

#### `tests/test_phase5_eigen.py` (16)

- `TestPhase5Frequency::test_0020_spring_frequency_linear_matches_ccx`
- `TestPhase5Frequency::test_cantilever_all_solid_elements_vs_ccx`
- `TestPhase5Frequency::test_d7_missing_density_defaults_to_water_with_warning`
- `TestPhase5Frequency::test_free_free_rigid_body_modes`
- `TestPhase5Frequency::test_frequency_with_rigid_body_constraint`
- `TestPhase5Frequency::test_multiplicity_and_frequency_range_storage`
- `TestPhase5Buckle::test_0032_beam8b_original_deck_matches_ccx_10_modes`
- `TestPhase5Buckle::test_euler_column_elements_and_dsload`
- `TestPhase5StrictRefusals::test_refuse_buckle_missing_modes`
- `TestPhase5StrictRefusals::test_refuse_buckle_nlgeom`
- `TestPhase5StrictRefusals::test_refuse_complex_frequency`
- `TestPhase5StrictRefusals::test_refuse_frequency_global_param`
- `TestPhase5StrictRefusals::test_refuse_frequency_missing_modes_and_bad_range`
- `TestPhase5StrictRefusals::test_refuse_frequency_nlgeom`
- `TestPhase5StrictRefusals::test_refuse_heat_plus_frequency`
- `TestPhase5StrictRefusals::test_refuse_perturbation`

#### `tests/test_phase5_buckle_final.py` (4)

- `TestPhase5BuckleFinal::test_coluna_fina_C3D20R_h3_euler_e_ccx_p100`
- `TestPhase5BuckleFinal::test_falha_do_eigensolver_grava_manifesto_exit_2`
- `TestPhase5BuckleFinal::test_fatores_negativos_separados_dos_modos_positivos`
- `TestPhase5BuckleFinal::test_somente_fatores_negativos_falha_com_manifesto`

### Fase 6: térmica

Condução, k(T), tensões térmicas e transiente; correções da revisão do Luiz.

#### `tests/test_phase6_luiz_fixes.py` (11)

- `test_deformacao_termica_c3d8_com_gradiente[iso_grad]`
- `test_deformacao_termica_c3d8_com_gradiente[ortho_grad]`
- `test_transiente_com_salto[trans_c3d4]`
- `test_transiente_com_salto[trans_c3d8]`
- `test_transiente_com_salto[trans_c3d10]`
- `test_transiente_com_salto[trans_c3d20]`
- `test_condutividade_dependente_da_temperatura_c3d8[steady_c3d8_kconst]`
- `test_condutividade_dependente_da_temperatura_c3d8[steady_c3d8_kT_plain]`
- `test_nome_de_job_com_ponto`
- `test_aviso_nome_de_job_sanitizado[cp_0.5]`
- `test_aviso_nome_de_job_sanitizado[cp_0_5]`

### Fase 7: dinâmica

*DYNAMIC, *MODAL DYNAMIC e *STEADY STATE DYNAMICS contra o CCX 2.23.

#### `tests/test_phase7_dynamics.py` (13)

- `test_dinamica_contra_ccx[0042_dyncube]`
- `test_dinamica_contra_ccx[0042_transform]`
- `test_dinamica_contra_ccx[0045_rayleigh]`
- `test_dinamica_contra_ccx[0043_modal]`
- `test_dinamica_contra_ccx[0043_rayleigh]`
- `test_dinamica_contra_ccx[0043_zeta]`
- `test_dinamica_contra_ccx[0043_amplitude]`
- `test_dinamica_contra_ccx[harmonica]`
- `test_dinamica_contra_ccx[harmonica_zeta]`
- `test_modal_dynamic_ignora_damping_do_material`
- `test_ssd_ignora_damping_do_material`
- `test_amplitude_periodic_recusada`
- `test_node_print_ener_avisa`

### Fase 8: NLGEOM e plasticidade

NLGEOM estático, *PLASTIC J2 e integração com as fases 5, 6 e 7.

#### `tests/test_phase8_nonlinear.py` (19)

- `test_f8_nlgeom_0029_beamptrans_original`
- `test_f8_nlgeom_direct_and_amplitude_and_inc_limit`
- `test_f8_plastic_algorithmic_tangent_fd`
- `test_f8_plastic_tension_unloading_vs_ccx[C3D8]`
- `test_f8_plastic_tension_unloading_vs_ccx[C3D10]`
- `test_f8_plastic_tension_unloading_vs_ccx[C3D20]`
- `test_f8_plastic_cyclic_shear_vs_ccx[C3D8]`
- `test_f8_plastic_cyclic_shear_vs_ccx[C3D10]`
- `test_f8_plastic_cyclic_shear_vs_ccx[C3D20]`
- `test_f8_plastic_auto_increments_and_manifest`
- `test_f8_plastic_d1_refusals[*ELASTIC\n210000., 0.3\n*PLASTIC, HARDENING=KINEMATIC\n250., 0.\n-HARDENING=KINEMATIC]`
- `test_f8_plastic_d1_refusals[*ELASTIC\n210000., 0.3\n*PLASTIC, HARDENING=COMBINED\n250., 0.\n-HARDENING=COMBINED]`
- `test_f8_plastic_d1_refusals[*ELASTIC\n210000., 0.3\n*PLASTIC\n250., 0., 20.\n300., 0.01, 20.\n-temperatura]`
- `test_f8_plastic_d1_refusals[*ELASTIC\n210000., 0.3\n*PLASTIC\n250., 0.\n300., 0.01\n200., 0.\n-nao crescente]`
- `test_f8_plastic_d1_refusals[*ELASTIC\n210000., 0.3\n*PLASTIC\n250., 0.01\n-inicial 0.0]`
- `test_f8_plastic_d1_refusals[*ELASTIC, TYPE=ENGINEERING CONSTANTS\n210000.,210000.,210000.,0.3,0.3,0.3,80000.,80000.,\n80000.\n*PLASTIC\n250., 0.\n-isotropico]`
- `test_f8_plastic_d1_refusals[*PLASTIC\n250., 0.\n-exige \\*ELASTIC]`
- `test_f8_plastic_d1_refusals[*ELASTIC\n210000., 0.3\n*HYPERELASTIC, NEO HOOKE\n1.0, 0.1\n*PLASTIC\n250., 0.\n-HYPERELASTIC]`
- `test_f8_plastic_with_nlgeom_refused`

#### `tests/test_phase8_integration.py` (6)

- `test_carga_termica_combinada_com_fase8[linear]`
- `test_carga_termica_combinada_com_fase8[nlgeom]`
- `test_carga_termica_combinada_com_fase8[plastic]`
- `test_plastic_recusado_fora_da_estatica[*FREQUENCY\n2\n]`
- `test_plastic_recusado_fora_da_estatica[*BUCKLE\n2\n]`
- `test_plastic_recusado_fora_da_estatica[*DYNAMIC, DIRECT\n0.001, 0.01\n]`

### Fase 9: contato e TIE

*TIE e *CONTACT PAIR NODE TO SURFACE (LINEAR/EXPONENTIAL, *CLEARANCE).

#### `tests/test_phase9_contact.py` (21)

- `test_tie_catalog_beamptied1_c3d20r`
- `test_tie_adjust_yes_vs_no`
- `test_tie_noncoincident_1x1_to_2x2`
- `test_contact_linear_two_blocks_exact`
- `test_contact_incremental_gap_and_clearance`
- `test_contact_hertz_partial_active_set`
- `test_contact_exponential_catalog_contact1_adapted`
- `test_phase9_d1_rejections_exit2[s2s-*NODE, NSET=Nall\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n9, 0., 0., 1.0\n10, 1., 0., 1.0\n11, 1., 1., 1.0\n12, 0., 1., 1.0\n13, 0., 0., 2.0\n14, 1., 0., 2.0\n15, 1., 1., 2.0\n16, 0., 1., 2.0\n*ELEMENT, TYPE=C3D8, ELSET=Ebot\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*ELEMENT, TYPE=C3D8, ELSET=Etop\n2, 9, 10, 11, 12, 13, 14, 15, 16\n*ELSET, ELSET=Eall\nEbot, Etop\n*NSET, NSET=Nfix\n1, 2, 3, 4\n*NSET, NSET=Nxy\n5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16\n*NSET, NSET=Ntop\n13, 14, 15, 16\n*SURFACE, NAME=Smast, TYPE=ELEMENT\nEbot, S2\n*SURFACE, NAME=Sslav, TYPE=ELEMENT\nEtop, S1\n*MATERIAL, NAME=EL\n*ELASTIC\n10000., 0.0\n*SOLID SECTION, ELSET=Eall, MATERIAL=EL\n*BOUNDARY\nNfix, 1, 3\nNxy, 1, 2\n*SURFACE INTERACTION, NAME=SI1\n*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n100000., 1.e-6, 1.e-6\n*CONTACT PAIR, INTERACTION=SI1, TYPE=SURFACE TO SURFACE\nSslav, Smast\n*STEP\n*STATIC\n*CLOAD\nNtop, 3, -25.\n*END STEP\n]`
- `test_phase9_d1_rejections_exit2[hard-*NODE, NSET=Nall\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n9, 0., 0., 1.0\n10, 1., 0., 1.0\n11, 1., 1., 1.0\n12, 0., 1., 1.0\n13, 0., 0., 2.0\n14, 1., 0., 2.0\n15, 1., 1., 2.0\n16, 0., 1., 2.0\n*ELEMENT, TYPE=C3D8, ELSET=Ebot\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*ELEMENT, TYPE=C3D8, ELSET=Etop\n2, 9, 10, 11, 12, 13, 14, 15, 16\n*ELSET, ELSET=Eall\nEbot, Etop\n*NSET, NSET=Nfix\n1, 2, 3, 4\n*NSET, NSET=Nxy\n5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16\n*NSET, NSET=Ntop\n13, 14, 15, 16\n*SURFACE, NAME=Smast, TYPE=ELEMENT\nEbot, S2\n*SURFACE, NAME=Sslav, TYPE=ELEMENT\nEtop, S1\n*MATERIAL, NAME=EL\n*ELASTIC\n10000., 0.0\n*SOLID SECTION, ELSET=Eall, MATERIAL=EL\n*BOUNDARY\nNfix, 1, 3\nNxy, 1, 2\n*SURFACE INTERACTION, NAME=SI1\n*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=HARD\n*CONTACT PAIR, INTERACTION=SI1, TYPE=NODE TO SURFACE\nSslav, Smast\n*STEP\n*STATIC\n*CLOAD\nNtop, 3, -25.\n*END STEP\n]`
- `test_phase9_d1_rejections_exit2[friction-*NODE, NSET=Nall\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n9, 0., 0., 1.0\n10, 1., 0., 1.0\n11, 1., 1., 1.0\n12, 0., 1., 1.0\n13, 0., 0., 2.0\n14, 1., 0., 2.0\n15, 1., 1., 2.0\n16, 0., 1., 2.0\n*ELEMENT, TYPE=C3D8, ELSET=Ebot\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*ELEMENT, TYPE=C3D8, ELSET=Etop\n2, 9, 10, 11, 12, 13, 14, 15, 16\n*ELSET, ELSET=Eall\nEbot, Etop\n*NSET, NSET=Nfix\n1, 2, 3, 4\n*NSET, NSET=Nxy\n5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16\n*NSET, NSET=Ntop\n13, 14, 15, 16\n*SURFACE, NAME=Smast, TYPE=ELEMENT\nEbot, S2\n*SURFACE, NAME=Sslav, TYPE=ELEMENT\nEtop, S1\n*MATERIAL, NAME=EL\n*ELASTIC\n10000., 0.0\n*SOLID SECTION, ELSET=Eall, MATERIAL=EL\n*BOUNDARY\nNfix, 1, 3\nNxy, 1, 2\n*SURFACE INTERACTION, NAME=SI1\n*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n100000., 1.e-6, 1.e-6\n*FRICTION\n0.2, 1000.\n*CONTACT PAIR, INTERACTION=SI1, TYPE=NODE TO SURFACE\nSslav, Smast\n*STEP\n*STATIC\n*CLOAD\nNtop, 3, -25.\n*END STEP\n]`
- `test_phase9_d1_rejections_exit2[tie_cyclic-*NODE, NSET=Nall\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n9, 0., 0., 1.0\n10, 1., 0., 1.0\n11, 1., 1., 1.0\n12, 0., 1., 1.0\n13, 0., 0., 2.0\n14, 1., 0., 2.0\n15, 1., 1., 2.0\n16, 0., 1., 2.0\n*ELEMENT, TYPE=C3D8, ELSET=Ebot\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*ELEMENT, TYPE=C3D8, ELSET=Etop\n2, 9, 10, 11, 12, 13, 14, 15, 16\n*ELSET, ELSET=Eall\nEbot, Etop\n*NSET, NSET=Nfix\n1, 2, 3, 4\n*NSET, NSET=Nxy\n5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16\n*NSET, NSET=Ntop\n13, 14, 15, 16\n*SURFACE, NAME=Smast, TYPE=ELEMENT\nEbot, S2\n*SURFACE, NAME=Sslav, TYPE=ELEMENT\nEtop, S1\n*MATERIAL, NAME=EL\n*ELASTIC\n10000., 0.0\n*SOLID SECTION, ELSET=Eall, MATERIAL=EL\n*BOUNDARY\nNfix, 1, 3\nNxy, 1, 2\n*TIE, NAME=T1, CYCLIC SYMMETRY\nSslav, Smast\n*SURFACE INTERACTION, NAME=SI1\n*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n100000., 1.e-6, 1.e-6\n*CONTACT PAIR, INTERACTION=SI1, TYPE=NODE TO SURFACE\nSslav, Smast\n*STEP\n*STATIC\n*CLOAD\nNtop, 3, -25.\n*END STEP\n]`
- `test_cli_contact_pair_exit0_vtu_manifest[force-*NODE, NSET=Nall\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n9, 0., 0., 1.0\n10, 1., 0., 1.0\n11, 1., 1., 1.0\n12, 0., 1., 1.0\n13, 0., 0., 2.0\n14, 1., 0., 2.0\n15, 1., 1., 2.0\n16, 0., 1., 2.0\n*ELEMENT, TYPE=C3D8, ELSET=Ebot\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*ELEMENT, TYPE=C3D8, ELSET=Etop\n2, 9, 10, 11, 12, 13, 14, 15, 16\n*ELSET, ELSET=Eall\nEbot, Etop\n*NSET, NSET=Nfix\n1, 2, 3, 4\n*NSET, NSET=Nxy\n5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16\n*NSET, NSET=Ntop\n13, 14, 15, 16\n*SURFACE, NAME=Smast, TYPE=ELEMENT\nEbot, S2\n*SURFACE, NAME=Sslav, TYPE=ELEMENT\nEtop, S1\n*MATERIAL, NAME=EL\n*ELASTIC\n10000., 0.0\n*SOLID SECTION, ELSET=Eall, MATERIAL=EL\n*BOUNDARY\nNfix, 1, 3\nNxy, 1, 2\n*SURFACE INTERACTION, NAME=SI1\n*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n100000., 1.e-6, 1.e-6\n*CONTACT PAIR, INTERACTION=SI1, TYPE=NODE TO SURFACE\nSslav, Smast\n*STEP\n*STATIC\n*CLOAD\nNtop, 3, -25.\n*END STEP\n]`
- `test_cli_contact_pair_exit0_vtu_manifest[geom-*NODE, NSET=Nall\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n9, 0., 0., 1.005\n10, 1., 0., 1.005\n11, 1., 1., 1.005\n12, 0., 1., 1.005\n13, 0., 0., 2.005\n14, 1., 0., 2.005\n15, 1., 1., 2.005\n16, 0., 1., 2.005\n*ELEMENT, TYPE=C3D8, ELSET=Ebot\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*ELEMENT, TYPE=C3D8, ELSET=Etop\n2, 9, 10, 11, 12, 13, 14, 15, 16\n*ELSET, ELSET=Eall\nEbot, Etop\n*NSET, NSET=Nfix\n1, 2, 3, 4\n*NSET, NSET=Nxy\n5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16\n*NSET, NSET=Ntop\n13, 14, 15, 16\n*SURFACE, NAME=Smast, TYPE=ELEMENT\nEbot, S2\n*SURFACE, NAME=Sslav, TYPE=ELEMENT\nEtop, S1\n*MATERIAL, NAME=EL\n*ELASTIC\n10000., 0.0\n*SOLID SECTION, ELSET=Eall, MATERIAL=EL\n*BOUNDARY\nNfix, 1, 3\nNxy, 1, 2\n*SURFACE INTERACTION, NAME=SI1\n*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n100000., 1.e-6, 1.e-6\n*CONTACT PAIR, INTERACTION=SI1, TYPE=NODE TO SURFACE\nSslav, Smast\n*STEP\n*STATIC, DIRECT\n0.25, 1.0\n*BOUNDARY\nNtop, 3, 3, -0.02\n*END STEP\n]`
- `test_cli_contact_pair_exit0_vtu_manifest[clear-*NODE, NSET=Nall\n1, 0., 0., 0.\n2, 1., 0., 0.\n3, 1., 1., 0.\n4, 0., 1., 0.\n5, 0., 0., 1.\n6, 1., 0., 1.\n7, 1., 1., 1.\n8, 0., 1., 1.\n9, 0., 0., 1.0\n10, 1., 0., 1.0\n11, 1., 1., 1.0\n12, 0., 1., 1.0\n13, 0., 0., 2.0\n14, 1., 0., 2.0\n15, 1., 1., 2.0\n16, 0., 1., 2.0\n*ELEMENT, TYPE=C3D8, ELSET=Ebot\n1, 1, 2, 3, 4, 5, 6, 7, 8\n*ELEMENT, TYPE=C3D8, ELSET=Etop\n2, 9, 10, 11, 12, 13, 14, 15, 16\n*ELSET, ELSET=Eall\nEbot, Etop\n*NSET, NSET=Nfix\n1, 2, 3, 4\n*NSET, NSET=Nxy\n5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16\n*NSET, NSET=Ntop\n13, 14, 15, 16\n*SURFACE, NAME=Smast, TYPE=ELEMENT\nEbot, S2\n*SURFACE, NAME=Sslav, TYPE=ELEMENT\nEtop, S1\n*MATERIAL, NAME=EL\n*ELASTIC\n10000., 0.0\n*SOLID SECTION, ELSET=Eall, MATERIAL=EL\n*BOUNDARY\nNfix, 1, 3\nNxy, 1, 2\n*SURFACE INTERACTION, NAME=SI1\n*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n100000., 1.e-6, 1.e-6\n*CONTACT PAIR, INTERACTION=SI1, TYPE=NODE TO SURFACE\nSslav, Smast\n*CLEARANCE, MASTER=Smast, SLAVE=Sslav, VALUE=0.005\n*STEP\n*STATIC, DIRECT\n0.25, 1.0\n*BOUNDARY\nNtop, 3, 3, -0.02\n*END STEP\n]`
- `test_cli_contact_pair_exit0_vtu_manifest[expon-None]`
- `test_cli_tie_exit0_vtu_manifest`
- `test_cli_clearance_direct_4_increments`
- `test_direct_no_cutback_explicit_error`
- `test_linear_without_k_uses_ccx_default_50E`
- `test_small_sliding_freezes_active_set_like_ccx`
- `test_small_sliding_delayed_activation`

### Fase 10: cascas e vigas

Cascas Reissner-Mindlin e vigas Timoshenko nativas contra soluções analíticas e o CCX.

#### `tests/test_phase10_shells_beams.py` (41)

- `test_plate_simply_supported_navier[S4-12-0.01]`
- `test_plate_simply_supported_navier[S4R-12-0.01]`
- `test_plate_simply_supported_navier[S8-8-0.01]`
- `test_plate_simply_supported_navier[S8R-8-0.01]`
- `test_plate_simply_supported_navier[S6-8-0.015]`
- `test_plate_simply_supported_navier[S3-12-0.05]`
- `test_plate_clamped_timoshenko[S4-12-0.01]`
- `test_plate_clamped_timoshenko[S6-12-0.01]`
- `test_plate_clamped_timoshenko[S8-8-0.01]`
- `test_plate_clamped_timoshenko[S8R-8-0.01]`
- `test_plate_clamped_timoshenko[S3-12-0.05]`
- `test_s3_plate_convergence[SS-2.112422]`
- `test_s3_plate_convergence[C-0.657966]`
- `test_scordelis_lo_roof[S4-16]`
- `test_scordelis_lo_roof[S8R-8]`
- `test_shell_normal_and_rotational_cload`
- `test_beam_cantilever_rect_circ_pipe_timoshenko[B31]`
- `test_beam_cantilever_rect_circ_pipe_timoshenko[B32]`
- `test_shell_and_beam_modal_and_buckle`
- `test_phase10_strict_refusals_d1[nodal_thickness-*NODE\n1,0,0,0\n2,10,0,0\n3,10,10,0\n4,0,10,0\n*ELEMENT, TYPE=S4, ELSET=EALL\n1,1,2,3,4\n*MATERIAL, NAME=M\n*ELASTIC\n210000,0.3\n*NODAL THICKNESS\n1,2.0\n*SHELL SECTION, ELSET=EALL, MATERIAL=M, NODAL THICKNESS\n*BOUNDARY\n1,1,6\n*STEP\n*STATIC\n*END STEP\n]`
- `test_phase10_strict_refusals_d1[shell_offset-*NODE\n1,0,0,0\n2,10,0,0\n3,10,10,0\n4,0,10,0\n*ELEMENT, TYPE=S4, ELSET=EALL\n1,1,2,3,4\n*MATERIAL, NAME=M\n*ELASTIC\n210000,0.3\n*SHELL SECTION, ELSET=EALL, MATERIAL=M, OFFSET=0.5\n2.0\n*BOUNDARY\n1,1,6\n*STEP\n*STATIC\n*END STEP\n]`
- `test_phase10_strict_refusals_d1[shell_composite-*NODE\n1,0,0,0\n2,10,0,0\n3,10,10,0\n4,0,10,0\n*ELEMENT, TYPE=S4, ELSET=EALL\n1,1,2,3,4\n*MATERIAL, NAME=M\n*ELASTIC\n210000,0.3\n*SHELL SECTION, ELSET=EALL, MATERIAL=M, COMPOSITE\n1.0,,M\n*BOUNDARY\n1,1,6\n*STEP\n*STATIC\n*END STEP\n]`
- `test_phase10_strict_refusals_d1[membrane-*NODE\n1,0,0,0\n2,10,0,0\n3,10,10,0\n4,0,10,0\n*ELEMENT, TYPE=S4, ELSET=EALL\n1,1,2,3,4\n*MATERIAL, NAME=M\n*ELASTIC\n210000,0.3\n*MEMBRANE SECTION, ELSET=EALL, MATERIAL=M\n1.0\n*BOUNDARY\n1,1,6\n*STEP\n*STATIC\n*END STEP\n]`
- `test_phase10_strict_refusals_d1[mixed_shell_solid-*NODE\n1,0,0,0\n2,10,0,0\n3,10,10,0\n4,0,10,0\n5,0,0,10\n6,10,0,10\n7,10,10,10\n8,0,10,10\n*ELEMENT, TYPE=C3D8, ELSET=ESOL\n1,1,2,3,4,5,6,7,8\n*ELEMENT, TYPE=S4, ELSET=ESH\n2,5,6,7,8\n*MATERIAL, NAME=M\n*ELASTIC\n210000,0.3\n*SOLID SECTION, ELSET=ESOL, MATERIAL=M\n*SHELL SECTION, ELSET=ESH, MATERIAL=M\n1.0\n*BOUNDARY\n1,1,3\n*STEP\n*STATIC\n*END STEP\n]`
- `test_phase10_strict_refusals_d1[shell_nlgeom-*NODE\n1,0,0,0\n2,10,0,0\n3,10,10,0\n4,0,10,0\n*ELEMENT, TYPE=S4, ELSET=EALL\n1,1,2,3,4\n*MATERIAL, NAME=M\n*ELASTIC\n210000,0.3\n*SHELL SECTION, ELSET=EALL, MATERIAL=M\n2.0\n*BOUNDARY\n1,1,6\n*STEP, NLGEOM\n*STATIC\n*END STEP\n]`
- `test_phase10_strict_refusals_d1[beam_offset-*NODE\n1,0,0,0\n2,100,0,0\n*ELEMENT, TYPE=B31, ELSET=EALL\n1,1,2\n*MATERIAL, NAME=M\n*ELASTIC\n210000,0.3\n*BEAM SECTION, ELSET=EALL, MATERIAL=M, SECTION=RECT, OFFSET1=0.5\n10,20\n*BOUNDARY\n1,1,6\n*STEP\n*STATIC\n*END STEP\n]`
- `test_phase10_strict_refusals_d1[beam_box_unsupported-*NODE\n1,0,0,0\n2,100,0,0\n*ELEMENT, TYPE=B31, ELSET=EALL\n1,1,2\n*MATERIAL, NAME=M\n*ELASTIC\n210000,0.3\n*BEAM SECTION, ELSET=EALL, MATERIAL=M, SECTION=BOX\n10,20,1,1,1,1\n*BOUNDARY\n1,1,6\n*STEP\n*STATIC\n*END STEP\n]`
- `test_structural_refuses_cross_phase_features_cli[plastic-*PLASTIC\n250, 0\n300, 0.1\n---*PLASTIC]`
- `test_structural_refuses_cross_phase_features_cli[temperature-*EXPANSION\n1.2e-5\n--*TEMPERATURE\n1, 100\n-*TEMPERATURE]`
- `test_structural_refuses_cross_phase_features_cli[initial_temperature--*INITIAL CONDITIONS, TYPE=TEMPERATURE\n1, 20\n--*INITIAL CONDITIONS]`
- `test_structural_refuses_cross_phase_features_cli[peeq---*EL PRINT, ELSET=EALL\nPEEQ\n-PEEQ]`
- `test_structural_refuses_tie_and_contact_cli[tie-S4]`
- `test_structural_refuses_tie_and_contact_cli[tie-B31]`
- `test_structural_refuses_tie_and_contact_cli[contact-S4]`
- `test_structural_refuses_tie_and_contact_cli[contact-B31]`
- `test_structural_refuses_tie_and_contact_cli[clearance-S4]`
- `test_structural_refuses_tie_and_contact_cli[clearance-B31]`
- `test_pipe_b31_warns_ccx_incompatibility_cli[B31-PIPE]`
- `test_pipe_b31_warns_ccx_incompatibility_cli[B32R-PIPE]`
- `test_pipe_b31_warns_ccx_incompatibility_cli[B31-RECT]`
- `test_shell_normal_defines_top_bottom_and_pressure`

### Fase 11a: suíte oficial e correções da F10

Recusas D1 da suíte oficial do CCX e correções da F10, pela CLI.

#### `tests/test_phase11a_suite.py` (16)

- `test_frequency_selective_mass_scaling_refused[3,,,3.e-8]`
- `test_frequency_selective_mass_scaling_refused[3,0.,1000.,3.e-8]`
- `test_frequency_selective_mass_scaling_refused[3,,,,5]`
- `test_frequency_empty_trailing_fields_still_accepted`
- `test_dynamic_inc_limit_refused_before_solve[2]`
- `test_dynamic_inc_limit_refused_before_solve[0]`
- `test_dynamic_inc_limit_refused_before_solve[abc]`
- `test_inc_sufficient_is_honored_not_recorded_as_ignored[*STEP, INC=400\n*DYNAMIC, DIRECT\n0.001, 0.002\n*CLOAD\n3, 1, 10.\n*NODE FILE\nU\n*END STEP\n]`
- `test_inc_sufficient_is_honored_not_recorded_as_ignored[*STEP, INC=100\n*STATIC\n*CLOAD\n3, 1, 10.\n*NODE FILE\nU\n*END STEP\n]`
- `test_node_omitted_coordinate_is_zero_like_ccx[1, 0., 0.\n]`
- `test_node_omitted_coordinate_is_zero_like_ccx[1, 0., 0.,\n]`
- `test_node_without_id_refused`
- `test_nlgeom_constraint_refusal_names_line`
- `test_official_example_dynamic_refusal_before_solve`
- `test_classifier_cli_comparison_and_refusal`
- `test_frd_uses_actual_step_number`

#### `tests/test_phase11a_f10.py` (20)

- `test_former_exit3_decks_are_approved[beamt4]`
- `test_former_exit3_decks_are_approved[disk2]`
- `test_former_exit3_decks_are_approved[largerot3]`
- `test_former_exit3_decks_are_approved[opt2]`
- `test_opposite_or_perpendicular_normal_refused_cli[normal0]`
- `test_opposite_or_perpendicular_normal_refused_cli[normal1]`
- `test_reversed_connectivity_with_negative_normal_runs`
- `test_structural_nlgeom_refusal_names_line_and_card`
- `test_beam_bending_moment_accepted_with_warning[5-B31]`
- `test_beam_bending_moment_accepted_with_warning[5-B32]`
- `test_beam_bending_moment_accepted_with_warning[6-B31]`
- `test_beam_bending_moment_accepted_with_warning[6-B32]`
- `test_official_rotation_decks_compare_with_euler[rot1]`
- `test_official_rotation_decks_compare_with_euler[rot2]`
- `test_beam_torsion_still_runs`
- `test_single_b31_transverse_force_refused_but_axial_runs`
- `test_structural_frequency_respects_requested_modes`
- `test_structural_frequency_range_refused`
- `test_dat_ref_takes_priority_over_other_outputs`
- `test_expanded_beam_torsion_frd_comparison`

### Fase 11b: estado plano CPS/CPE

Elementos 2D nativos, pela CLI.

#### `tests/test_phase11b_plane2d.py` (40)

- `test_official_plane_decks_match_ccx[planestrain-1e-06]`
- `test_official_plane_decks_match_ccx[planestrain2-1e-06]`
- `test_official_plane_decks_match_ccx[planestress-1e-06]`
- `test_official_plane_decks_match_ccx[planestress3-0.05]`
- `test_cpe_s33_in_vtu`
- `test_uniaxial_tension_matches_analytical[cload-CPS4]`
- `test_uniaxial_tension_matches_analytical[cload-CPS4R]`
- `test_uniaxial_tension_matches_analytical[cload-CPS8]`
- `test_uniaxial_tension_matches_analytical[cload-CPS8R]`
- `test_uniaxial_tension_matches_analytical[cload-CPE4]`
- `test_uniaxial_tension_matches_analytical[cload-CPE4R]`
- `test_uniaxial_tension_matches_analytical[cload-CPE8]`
- `test_uniaxial_tension_matches_analytical[cload-CPE8R]`
- `test_uniaxial_tension_matches_analytical[pressure-CPS4]`
- `test_uniaxial_tension_matches_analytical[pressure-CPS4R]`
- `test_uniaxial_tension_matches_analytical[pressure-CPS8]`
- `test_uniaxial_tension_matches_analytical[pressure-CPS8R]`
- `test_uniaxial_tension_matches_analytical[pressure-CPE4]`
- `test_uniaxial_tension_matches_analytical[pressure-CPE4R]`
- `test_uniaxial_tension_matches_analytical[pressure-CPE8]`
- `test_uniaxial_tension_matches_analytical[pressure-CPE8R]`
- `test_omitted_coordinates_are_zero`
- `test_cax_now_implemented_in_phase11c`
- `test_refuse_nlgeom`
- `test_refuse_frequency`
- `test_refuse_dof3`
- `test_refuse_contact`
- `test_refuse_mixed_plane_and_solid`
- `test_q8_mesh_analytical_and_ccx[trac-CPS8]`
- `test_q8_mesh_analytical_and_ccx[trac-CPS8R]`
- `test_q8_mesh_analytical_and_ccx[trac-CPE8]`
- `test_q8_mesh_analytical_and_ccx[trac-CPE8R]`
- `test_q8_mesh_analytical_and_ccx[press-CPS8]`
- `test_q8_mesh_analytical_and_ccx[press-CPS8R]`
- `test_q8_mesh_analytical_and_ccx[press-CPE8]`
- `test_q8_mesh_analytical_and_ccx[press-CPE8R]`
- `test_q8_mesh_analytical_and_ccx[grav-CPS8]`
- `test_q8_mesh_analytical_and_ccx[grav-CPS8R]`
- `test_q8_mesh_analytical_and_ccx[grav-CPE8]`
- `test_q8_mesh_analytical_and_ccx[grav-CPE8R]`

### Fase 11c: axissimétricos CAX

CAX3 a CAX8R, Lamé e flexão 4R contra o CCX, pela CLI.

#### `tests/test_phase11c_cax.py` (14)

- `test_official_axial_matches_dat_ref`
- `test_ax6_nlgeom_refused`
- `test_ax6_linear_cload_matches_dat_ref`
- `test_lame_thick_cylinder[lame_cax8r-1e-09]`
- `test_lame_thick_cylinder[lame_cax4-0.001]`
- `test_lame_s33_hoop_and_szz`
- `test_refuse_nlgeom`
- `test_refuse_frequency`
- `test_refuse_contact`
- `test_refuse_expansion`
- `test_refuse_negative_radius`
- `test_refuse_dof3`
- `test_bending_4r_matches_ccx[plate_cax4r_5x1-1]`
- `test_bending_4r_matches_ccx[beam_cps4r_10x2-22]`

### Fase 11d: saídas e *RESTART

CENT, EVOL, THE, ENER, ELSE, E(T) e nu(T) nos pontos de integração e recusas D1.

#### `tests/test_phase11d_outputs_restart.py` (17)

- `test_cent_centrifugal_omega_square`
- `test_cent_without_centrif_is_zero`
- `test_evol_matches_ccx`
- `test_the_thermal_strain_matches_ccx`
- `test_restart_refused_d1`
- `test_section_print_refused_d1`
- `test_cent_refused_on_el_file`
- `test_no_extra_file_when_not_requested`
- `test_temperature_dependent_elasticity_matches_ccx[beam20t]`
- `test_temperature_dependent_elasticity_matches_ccx[beamt4]`
- `test_beam20t_energy_matches_ccx`
- `test_energy_fields_refused_outside_scope[multistep-ENER]`
- `test_energy_fields_refused_outside_scope[multistep-ELSE]`
- `test_energy_fields_refused_outside_scope[constraints-ENER]`
- `test_energy_fields_refused_outside_scope[constraints-ELSE]`
- `test_energy_fields_refused_outside_scope[node-ENER]`
- `test_energy_fields_refused_outside_scope[node-ELSE]`
