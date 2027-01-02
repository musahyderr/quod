"""The check loop, in three tiers.

  python -I -B tests/check.py quick             after each fix: the test questions that ran changed code, the suites
                                                that belong to the changed files, and a smoke set of about a minute
  python -I -B tests/check.py full              per batch, before a commit: every registered suite and test question,
                                                nothing from the cache. NOT included (R04 of the audit at 81321db): the
                                                27 slow probes named in run_tests.py, and the separate scripts
                                                tests/mcp_tests.py, certify_tests.py, security_tests.py, k1_tests.py,
                                                bench/adversarial_v2.py and bench/soundness.py, which a batch runs too
  python -I -B tests/check.py papers [--fresh]  the saved papers against the accepted answers; --fresh (once a day or
                                                overnight) computes every answer again
  python -I -B tests/check.py accept            write the present paper answers down as accepted (after looking at them)
  python -I -B tests/check.py map               which suites and how many test questions belong to which engine file

--jobs 2 allows a second worker while the whole computer is under 70 % CPU. Exit code 1: a test failed or a paper
answer changed; the batch stops there. The cache (.cache/) keeps no answer in which a time limit had a say,
and its keys contain the time limits: under other limits everything is computed again.
"""
import collections
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [p for p in (ROOT, os.path.join(ROOT, 'tools'), os.path.join(ROOT, 'tests'), os.path.join(ROOT, 'bench')) if p not in sys.path]
sys.setrecursionlimit(5000)
import fingerprint
from quod import guard, isolate, pool, program
from quod.final_check import engine_view, trust
from quod.program import parse_program

CACHE = os.path.join(ROOT, '.cache')
ACCEPTED = os.path.join(ROOT, 'bench', 'results', 'accepted_answers.json')
CONFIRMED = os.path.join(ROOT, 'bench', 'results', 'final_confirmed.json')  # answers the final check must keep confirming
UNCONFIRMED = os.path.join(ROOT, 'bench', 'results', 'unconfirmed_answers.json')
PAPERS = []  # the exam papers used during development are not part of this repository

# suites that are not lists of questions: the files that they test directly ('*': any engine file)
FILES = {
    't9_functions': {'tests/review/t9.quod', 'tests/t9_functions_tests.py', '*'},
    't9_endpoints': {'tests/review/t9.quod', 'tests/t9_endpoints_tests.py', '*'},
    't8_names': {'tests/review/t8.quod', 'tests/t8_names_tests.py', '*'},
    't7_types': {'tests/review/t7.quod', 'tests/t7_types_tests.py', '*'},
    't6_conditions': {'tests/review/t6.quod', 'tests/t6_cases.py', 'tests/t6_conditions_tests.py',
                      'quod/symdiff.py', 'quod/evaluate.py', 'quod/_solve_search.py'},
    't6_boolean': {'tests/review/t6.quod', 'tests/t6_cases.py', 'tests/t6_boolean_tests.py',
                   'quod/symdiff.py', 'quod/evaluate.py', 'quod/_solve_search.py'},
    't5_discard': {'tests/review/t5.quod', 'tests/t5_cases.py', 'tests/t5_discard_tests.py',
                    'quod/symdiff.py', 'quod/_solve_search.py'},
    't5_cases_order': {'tests/review/t5.quod', 'tests/t5_cases.py', 'tests/t5_cases_order_tests.py',
                        'quod/symdiff.py', 'quod/evaluate.py', 'quod/_solve_search.py'},
    't5_prime': {'tests/review/t5.quod', 'tests/t5_cases.py', 'tests/t5_prime_tests.py',
                  'quod/symdiff.py', 'quod/evaluate.py', 'quod/explain.py'},
    't5_memo': {'tests/review/t5.quod', 'tests/t5_cases.py', 'tests/t5_memo_tests.py',
                 'quod/evaluate.py', 'quod/polys.py', 'quod/interval.py'},
    't4_zero': {'tests/review/t4.quod', 'tests/t4_cases.py', 'tests/t4_zero_tests.py',
                 'quod/program.py', 'quod/factorsplit.py'},
    't4_freeze': {'tests/review/t4.quod', 'tests/t4_cases.py', 'tests/t4_freeze_tests.py',
                   'quod/_solve_search.py', 'quod/evaluate.py', 'quod/root_scope.py'},
    't4_coeffs': {'tests/review/t4.quod', 'tests/t4_cases.py', 'tests/t4_coeffs_tests.py',
                   'quod/_eval_operators.py', 'quod/polys.py', 'quod/evaluate.py'},
    't4_dependencies': {'tests/review/t4.quod', 'tests/t4_cases.py', 'tests/t4_dependencies_tests.py',
                         'quod/evaluate.py', 'quod/program.py'},
    'cli_files': {'run.py', 'tests/cli_files_tests.py'},
    'coeffs_reciprocal': {'tests/review/coeffs_reciprocal.quod', 'tests/coeffs_reciprocal_tests.py',
                          'quod/polys.py', 'quod/evaluate.py', 'quod/_eval_operators.py'},
    't3_roots': {'tests/review/t3_roots.quod', 'tests/t3_roots_tests.py', 'quod/root_scope.py',
                 'quod/program.py', 'quod/polys.py', 'quod/evaluate.py', 'quod/_eval_operators.py'},
    't2_names': {'run.py', 'mcp_server.py', 'tools/agree.py', 'quod/checkpoint.py', 'quod/cppcheck.py',
                 'README.md', 'docs/LANGUAGE.md', 'quod/LANGUAGE.md', 'docs/TRANSLATOR_BRIEF.md',
                 'tests/t2_names_tests.py', 'examples/first.quod', '.github/workflows/tests.yml'},
    't2_reading': {'quod/program.py', 'run.py', 'mcp_server.py', 'tests/t2_reading_tests.py',
                   'docs/LANGUAGE.md', 'quod/LANGUAGE.md', 'docs/TRANSLATOR_BRIEF.md'},
    't1_bounds': {'tests/review/t1_bounds.flk', 'tests/t1_bounds_tests.py', 'run.py', 'mcp_server.py', '*'},
    't1_roots': {'tests/review/t1_roots.flk', 'tests/t1_roots_tests.py', 'run.py', 'mcp_server.py', '*'},
    't1_docs': {'docs/CONVENTIONS.md', 'docs/CONVENTIONS_AUDIT.md', 'docs/TRANSLATOR_BRIEF.md',
                'docs/LANGUAGE.md', 'quod/LANGUAGE.md', 'mcp_server.py', 'tests/t1_docs_tests.py'},
    'rounding': {'quod/interval.py'},
    'faults': {'quod/guard.py', 'quod/program.py', 'quod/solve.py'},
    'explain': {'tools/explain.py', 'tools/why.py', 'quod/program.py', 'quod/guard.py'},
    'tools': {'tools/size.py', 'tools/vocab.py', 'tools/agree.py', '*'},  # the vocabulary is generated from the engine
    'warnings': {'quod/program.py', 'quod/guard.py', 'quod/parse.py', 'tools/explain.py', 'tools/agree.py'},
    'isolation': {'quod/isolate.py', 'quod/pool.py', '*'},  # it reads every engine file for loose handlers
    'slips': {'quod/program.py', 'quod/parse.py', 'run.py'},
    'limits': {'quod/converge.py', 'quod/evaluate.py', 'quod/solve.py', 'quod/program.py'},
    'docs': {'docs/LANGUAGE.md', 'docs/VOCABULARY.md', 'docs/TRANSLATOR_BRIEF.md'},
    'areas': {'quod/sections.py', 'quod/evaluate.py', 'quod/symdiff.py', 'quod/interval.py'},
    'coeffs': {'quod/polys.py', 'quod/evaluate.py'},
    'growth': {'quod/gruntz.py'},
    'power': {'quod/converge.py', 'quod/gruntz.py'},
    'ends': {'quod/singular.py', 'quod/evaluate.py', 'quod/interval.py', 'quod/symdiff.py'},
    'exactops': {'quod/polys.py', 'quod/evaluate.py', '*'},
    'linalg': {'quod/linalg.py', 'quod/evaluate.py', 'quod/symdiff.py'},
    'hiprec': {'quod/hiprec.py', 'quod/program.py'},
    'final': {'quod/final_check.py', '*'},
    'hint': {'quod/certify.py', 'quod/solve.py', 'quod/program.py'},
    'intblock': {'quod/solve.py', 'quod/evaluate.py', 'quod/interval.py'},
    'claim': {'mcp_claim.py', 'quod/program.py'},
    'floor': {'quod/hiprec.py', 'quod/program.py', 'quod/quadratic.py'},
    'quantifier': {'quod/solve.py', 'quod/program.py', 'quod/interval.py', 'quod/final_check.py'},
    'k1': {'quod/k1export.py', 'quod/solve.py', 'quod/program.py'},
    'series_x01': {'quod/exactcore/series/expr.py', 'quod/evaluate.py', 'quod/program.py'},
    'audit_med': {'quod/evaluate.py', 'quod/program.py', 'mcp_claim.py', 'mcp_server.py', 'quod/exactcore/real.py', 'quod/exactcore/check.py', 'tools/certify_replay.py', 'tools/certify_claim.py', 'quod/exactcore/cplx.py', 'bench/regress.py'},
    'plan_port': {'quod/plan.py', 'quod/sum_replay.py', 'quod/lattice.py', 'quod/finite_math.py', 'quod/jets.py', 'quod/blocks.py', 'quod/plan_trace.py', 'quod/pool.py', 'experimental/k2/k2.py', 'experimental/k2/blocks.py', 'experimental/k2/extremum.py', '*'},
    'audit_k2': {'quod/plan.py', 'quod/sum_replay.py', 'quod/lattice.py', 'quod/finite_math.py', 'quod/jets.py', 'quod/blocks.py', 'quod/plan_trace.py', 'quod/pool.py', 'experimental/k2/k2.py', 'experimental/k2/blocks.py', 'experimental/k2/extremum.py', '*'},
    'finite_plan': {'quod/plan.py', 'quod/sum_replay.py', 'quod/lattice.py', 'quod/finite_math.py', 'quod/jets.py', 'quod/blocks.py', 'quod/plan_trace.py', 'quod/pool.py', 'experimental/k2/k2.py', 'experimental/k2/blocks.py', 'experimental/k2/extremum.py', '*'},
    'phase2_k2': {'quod/plan.py', 'quod/sum_replay.py', 'quod/lattice.py', 'quod/finite_math.py', 'quod/jets.py', 'quod/blocks.py', 'quod/plan_trace.py', 'quod/pool.py', 'experimental/k2/k2.py', 'experimental/k2/blocks.py', 'experimental/k2/extremum.py', '*'},
    'phase2_replay_exact': {'quod/plan.py', 'quod/sum_replay.py', 'quod/lattice.py', 'quod/finite_math.py', 'quod/jets.py', 'quod/blocks.py', 'quod/plan_trace.py', 'quod/pool.py', 'experimental/k2/k2.py', 'experimental/k2/blocks.py', 'experimental/k2/extremum.py', '*'},
    'plan_pool': {'quod/plan.py', 'quod/sum_replay.py', 'quod/lattice.py', 'quod/finite_math.py', 'quod/jets.py', 'quod/blocks.py', 'quod/plan_trace.py', 'quod/pool.py', 'experimental/k2/k2.py', 'experimental/k2/blocks.py', 'experimental/k2/extremum.py', '*'},
    'recur': {'quod/recur.py', 'quod/evaluate.py', 'quod/converge.py', '*'},
    'periodic': {'quod/periodic.py', 'quod/evaluate.py', 'quod/converge.py', '*'},
    'conicbox': {'quod/conicbox.py', 'quod/program.py', 'quod/solve.py', '*'},
    'scope': {'quod/evaluate.py', 'quod/program.py', 'quod/symdiff.py', '*'},
    'floorexact': {'quod/evaluate.py', 'quod/interval.py', '*'},
    'constlimit': {'quod/evaluate.py', 'quod/claims.py', 'quod/converge.py', '*'},
    'claimtails': {'quod/solve.py', 'quod/program.py', '*'},
    'intpromote': {'quod/evaluate.py', '*'},
    'intpromise': {'quod/program.py', '*'},
    'divisors': {'quod/evaluate.py', '*'},
    'witness': {'quod/solve.py', 'quod/bounds.py', 'quod/program.py', '*'},
    'factorsplit': {'quod/factorsplit.py', 'quod/program.py', '*'},
    'memo': {'quod/evaluate.py', '*'},
    'reader': {'quod/reader.py', 'run.py', 'quod/final_check.py'},
    'tailproof': {'quod/solve.py', 'quod/attain.py', '*'},
    'eliminate': {'quod/eliminate.py', 'quod/program.py', 'quod/solve.py', '*'},
    'quadopt': {'quod/quadopt.py', 'quod/eliminate.py', 'quod/program.py', '*'},
    'excluded': {'quod/solve.py', '*'},
    'consistency': {'quod/program.py', '*'},
    'realset': {'quod/realset.py', 'quod/program.py', '*'},
    'review_regroup': {'tests/review/regroup.flk', '*'},
    'review_partial_identity': {'tests/review/partial_identity.flk', '*'},
    'review_integrand': {'tests/review/integrand.flk', '*'},
    'review_pole': {'tests/review/pole.flk', '*'},
    'review_series_domain': {'tests/review/series_domain.flk', '*'},
    'review_gate': {'tests/review/gate.flk', 'tests/review_gate_tests.py', 'tests/check.py', 'tests/run_tests.py',
                    'tests/labels_tests.py', 'bench/soundness.py', 'bench/strict_score.py', 'bench/soundness_keys.py', 'bench/soundness.flk', '*'},
    'review_binder_scope': {'tests/review/binder_scope.flk', '*'},
    'review_tangent': {'tests/review/tangent.flk', '*'},
    'review_unused': {'tests/review/unused.flk', '*'},
    'review_endpoints': {'tests/review/endpoints.flk', '*'},
    'review_matrixbox': {'tests/review/matrixbox.flk', '*'},
    'review_common_root': {'tests/review/common_root.flk', '*'},
    'review_value_unique': {'tests/review/value_unique.flk', '*'},
    'review_target_domain': {'tests/review/target_domain.flk', '*'},
    'review_boolean_domain': {'tests/review/boolean_domain.flk', '*'},
    'review_reading_pick': {'tests/review/reading_pick.flk', '*'},
    'review_integer_guard': {'tests/review/integer_guard.flk', '*'},
    'review_claim_total': {'tests/review/claim_total.flk', '*'},
    'review_option_separation': {'tests/review/option_separation.flk', '*'},
    'review_filter_convention': {'tests/review/filter_convention.flk', '*'},
    'review_any_extrema': {'tests/review/any_extrema.flk', '*'},
    'review_phase_domain': {'tests/review/phase_domain.flk', '*'},
    'review_stable_poly': {'tests/review_stable_poly_tests.py', '*'},
    'review_k1_floor_cells': {'tests/review/k1_floor_cells.flk', 'tests/review_k1_floor_cells_tests.py', '*'},
    'review_k1_poly_identities': {'tests/review/k1_poly_identities.flk', 'tests/review_k1_poly_identities_tests.py', '*'},
    'review_k1_finite_det': {'tests/review/k1_finite_det.flk', 'tests/review_k1_finite_det_tests.py', '*'},
    'review_k1_list_folds': {'tests/review/k1_list_folds.flk', 'tests/review_k1_list_folds_tests.py', '*'},
    'review_k1_named_polynomial': {'tests/review/k1_named_polynomial.flk', 'tests/review_k1_named_polynomial_tests.py', '*'},
    'review_k1_poly_integral': {'tests/review/k1_poly_integral.flk', 'tests/review_k1_poly_integral_tests.py', '*'},
    'review_k1_integral_params': {'tests/review/k1_integral_params.flk', 'tests/review_k1_integral_params_tests.py', '*'},
    'review_k1_integral_cut': {'tests/review/k1_integral_cut.flk', 'tests/review_k1_integral_cut_tests.py', '*'},
    'review_k1_linear_systems': {'tests/review/k1_linear_systems.flk', 'tests/review_k1_linear_systems_tests.py', '*'},
    'review_k1_disk': {'tests/review/k1_disk.flk', 'tests/review_k1_disk_tests.py', '*'},
    'review_k1_waves': {'tests/review/k1_waves.flk', 'tests/review_k1_waves_tests.py', '*'},
    'review_k1_trig_peak': {'tests/review/k1_trig_peak.flk', 'tests/review_k1_trig_peak_tests.py', '*'},
    'review_k1_abs_extrema': {'tests/review/k1_abs_extrema.flk', 'tests/review_k1_abs_extrema_tests.py', '*'},
    'review_k1_vectors': {'tests/review/k1_vectors.flk', 'tests/review_k1_vectors_tests.py', '*'},
    'review_k1_root_order': {'tests/review/k1_root_order.flk', 'tests/review_k1_root_order_tests.py', '*'},
    'review_k1_extremum_claims': {'tests/review/k1_extremum_claims.flk', 'tests/review_k1_extremum_claims_tests.py', '*'},
    'review_k1_integer_output': {'tests/review/k1_integer_output.flk', 'tests/review_k1_integer_output_tests.py', '*'},
    'review_k1_log_cuts': {'tests/review/k1_log_cuts.flk', 'tests/review_k1_log_cuts_tests.py', '*'},
    'review_k1_integral_derivative': {'tests/review/k1_integral_derivative.flk', 'tests/review_k1_integral_derivative_tests.py', '*'},
    'review_k1_contact': {'tests/review/k1_contact.flk', 'tests/review_k1_contact_tests.py', '*'},
    'review_k1_log_witness': {'tests/review/k1_log_witness.flk', 'tests/review_k1_log_witness_tests.py', '*'},
    'review_k1_fractional_sup': {'tests/review/k1_fractional_sup.flk', 'tests/review_k1_fractional_sup_tests.py', '*'},
    'review_k1_double_angle': {'tests/review/k1_double_angle.flk', 'tests/review_k1_double_angle_tests.py', '*'},
    'review_k1_means': {'tests/review/k1_means.flk', 'tests/review_k1_means_tests.py', '*'},
    'review_k1_analytic_geometric': {'tests/review/k1_analytic_geometric.flk', 'tests/review_k1_analytic_geometric_tests.py', '*'},
    'review_k1_factorial_series': {'tests/review/k1_factorial_series.flk', 'tests/review_k1_factorial_series_tests.py', '*'},
    'review_k1_positive_root': {'tests/review/k1_positive_root.flk', 'tests/review_k1_positive_root_tests.py', '*'},
    'review_k1_two_harmonics': {'tests/review/k1_two_harmonics.flk', 'tests/review_k1_two_harmonics_tests.py', '*'},
    'review_k1_analytic_limits': {'tests/review/k1_analytic_limits.flk', 'tests/review_k1_analytic_limits_tests.py', '*'},
    'review_k1_area_equation': {'tests/review/k1_area_equation.flk', 'tests/review_k1_area_equation_tests.py', '*'},
    'review_k1_integral_equation': {'tests/review/k1_integral_equation.flk', 'tests/review_k1_integral_equation_tests.py', '*'},
    'review_k1_smooth_absolute': {'tests/review/k1_smooth_absolute.flk', 'tests/review_k1_smooth_absolute_tests.py', '*'},
    'review_k1_split_extrema': {'tests/review/k1_split_extrema.flk', 'tests/review_k1_split_extrema_tests.py', '*'},
    'review_k1_absolute_identity': {'tests/review/k1_absolute_identity.flk', 'tests/review_k1_absolute_identity_tests.py', '*'},
    'review_k1_mixed_product': {'tests/review/k1_mixed_product.flk', 'tests/review_k1_mixed_product_tests.py', '*'},
    'review_k1_disjoint_rays': {'tests/review/k1_disjoint_rays.flk', 'tests/review_k1_disjoint_rays_tests.py', '*'},
    'review_k1_sorted_pair': {'tests/review/k1_sorted_pair.flk', 'tests/review_k1_sorted_pair_tests.py', '*'},
    'review_k1_list_moments': {'tests/review/k1_list_moments.flk', 'tests/review_k1_list_moments_tests.py', '*'},
    'review_k1_fractional_pair': {'tests/review/k1_fractional_pair.flk', 'tests/review_k1_fractional_pair_tests.py', '*'},
    'review_k1_finite_exp': {'tests/review/k1_finite_exp.flk', 'tests/review_k1_finite_exp_tests.py', '*'},
    'review_k1_series_pole': {'tests/review/k1_series_pole.flk', 'tests/review_k1_series_pole_tests.py', '*'},
    'review_k1_sine_integral': {'tests/review/k1_sine_integral.flk', 'tests/review_k1_sine_integral_tests.py', '*'},
    'review_k1_telescoping_tail': {'tests/review/k1_telescoping_tail.flk', 'tests/review_k1_telescoping_tail_tests.py', '*'},
    'review_k1_multiplicity': {'tests/review/k1_multiplicity.flk', 'tests/review_k1_multiplicity_tests.py', '*'},
    'review_k1_cube': {'tests/review/k1_cube.flk', 'tests/review_k1_cube_tests.py', '*'},
    'review_k1_audit_index': {'tests/review/k1_audit_index.flk', 'tests/review_k1_audit_index_tests.py', '*'},
    'review_k1_index_bounds': {'tests/review_k1_index_bounds_tests.py', '*'},
    'review_k1_audit_coverage': {'tests/review/k1_audit_archive.flk', 'tests/review_k1_audit_coverage_tests.py', '*'},
    'review_k1_audit_replay': {'tests/review/k1_audit_archive.flk', 'tests/review_k1_audit_replay_tests.py', '*'},
    'review_k1_audit_witness': {'tests/review/k1_audit_witness.flk', 'tests/review_k1_audit_witness_tests.py', '*'},
    'review_k1_witness_binding': {'tests/review_k1_witness_binding_tests.py', '*'},
    'review_k1_audit_sqrt': {'tests/review/k1_audit_sqrt.flk', 'tests/review_k1_audit_sqrt_tests.py', '*'},
    'review_k1_real_sqrt_domain': {'tests/review_k1_real_sqrt_domain_tests.py', '*'},
    'review_k1_naturals': {'tests/review/k1_audit_wording.flk', 'tests/review_k1_naturals_tests.py', '*'},
    'review_k1_preload': {'tests/review/k1_preload.flk', 'tests/review_k1_preload_tests.py', '*'},
    'review_k1_monotone': {'tests/review/k1_monotone.flk', 'tests/review_k1_monotone_tests.py', '*'},
    'review_k1_hermitian': {'tests/review/k1_hermitian.flk', 'tests/review_k1_hermitian_tests.py', '*'},
    'review_k1_jets': {'tests/review/k1_jets.flk', 'tests/review_k1_jets_tests.py', '*'},
    'review_k1_geometric': {'tests/review/k1_geometric.flk', 'tests/review_k1_geometric_tests.py', '*'},
    'review_k1_polyscope': {'tests/review/k1_polyscope.flk', 'tests/review_k1_polyscope_tests.py', '*'},
    'review_k1_affine': {'tests/review/k1_affine.flk', 'tests/review_k1_affine_tests.py', '*'},
    'review_k1_extrema': {'tests/review/k1_extrema.flk', 'tests/review_k1_extrema_tests.py', '*'},
    'review_k1_warm': {'tests/review/k1_warm.flk', 'tests/review_k1_warm_tests.py', '*'},
    'review_k1_finite': {'tests/review/k1_finite.flk', 'tests/review_k1_finite_tests.py', '*'},
    'review_k1_install': {'tests/review/k1_install.flk', 'tests/review_k1_install_tests.py', '*'},
    'review_k1_rules': {'tests/review/k1_rules.flk', 'tests/review_k1_rules_tests.py', '*'},
    'review_k1_replay': {'tests/review/k1_replay.flk', 'tests/review_k1_replay_tests.py', '*'},
    'review_k1_freeze': {'tests/review/k1_freeze.flk', 'tests/review_k1_freeze_tests.py', '*'},
    'review_mcp_integer': {'tests/review/mcp_integer.flk', 'tests/review_mcp_integer_tests.py', 'mcp_server.py', 'mcp_claim.py', '*'},
    'review_complex_rank': {'tests/review/complex_rank.flk', 'tests/review_complex_rank_tests.py', '*'},
    'review_complex_vectors': {'tests/review/complex_vectors.flk', 'tests/review_complex_vectors_tests.py', '*'},
    'review_find_scope': {'tests/review/find_scope.flk', 'tests/review_find_scope_tests.py', '*'},
    'review_exact_claims': {'tests/review/exact_claims.flk', 'tests/review_exact_claims_tests.py', '*'},
    'review_eigen_order': {'tests/review/eigen_order.flk', 'tests/review_eigen_order_tests.py', '*'},
    'review_imaginary_cosh': {'tests/review/imaginary_cosh.flk', 'tests/review_imaginary_cosh_tests.py', '*'},
    'review_lexical_names': {'tests/review/lexical_names.flk', 'tests/review_lexical_names_tests.py', '*'},
    'review_oscillation': {'tests/review/oscillation.flk', 'tests/review_oscillation_tests.py', '*'},
    'review_derivative_domain': {'tests/review/derivative_domain.flk', 'tests/review_derivative_domain_tests.py', '*'},
    'review_derivative_order': {'tests/review/derivative_order.flk', 'tests/review_derivative_order_tests.py', '*'},
    'review_peak_domain': {'tests/review/peak_domain.flk', '*'},
    'review_area': {'quod/evaluate.py', 'quod/sections.py', 'quod/recur.py', 'tests/review/area.flk', '*'},
    'examples': {'docs/EXAMPLES.md', '*'},
    'lint': {'run.py', 'quod/program.py'},
    'cli': {'run.py'},
    'cppmode': {'quod/cppcheck.py'},
    'audit_e': {'quod/evaluate.py', 'quod/program.py', 'quod/interval.py', 'quod/attain.py'},
    'audit_m': {'quod/program.py', 'quod/derived.py', 'mcp_server.py', 'mcp_claim.py', 'run.py', 'bench/soundness.py', 'bench/score.py'},
    'checker_x02': {'quod/exactcore/check.py', 'quod/exactcore/cplx.py', 'quod/exactcore/circle.py', 'quod/exactcore/real.py'},
    'resume': {'quod/checkpoint.py', 'quod/solve.py', 'quod/program.py', 'run.py'},
    'prob': {'quod/stdlib.flk', 'quod/final_check.py', '*'},
    'mismatch': {'tools/mismatch.py', 'tools/explain.py', 'mcp_server.py'},
    'translation': {'tools/explain.py', 'mcp_server.py', 'run.py', 'quod/program.py', 'quod/final_check.py', 'quod/evaluate.py'},
    'labels': {'quod/final_check.py', 'run.py', 'mcp_server.py'},
    'levels': {'quod/evaluate.py', 'quod/program.py'},
    'strategy': {'quod/conclude.py', 'quod/strategy.py', 'quod/claims.py', 'quod/program.py'},
    'refine': {'quod/evaluate.py', 'quod/program.py'},
    'loop': {'quod/pool.py', 'quod/isolate.py', 'tools/fingerprint.py', 'tests/check.py', 'tests/faulty_pool.py'},
}
SMOKE = ['smoke', 'conventions', 'guards']
Result = collections.namedtuple('Result', 'rows ran')


def suites_for(changed):
    """The suites that belong to the changed files."""
    engine = any(f.startswith('quod/') for f in changed)
    return [s for s, files in FILES.items() if files & set(changed) or '*' in files and engine]


def keep(d):
    """May this answer be reused? Not if a time limit had a say in it, or was near."""
    return not d.late and d.row['status'] not in ('TIMEOUT', 'CRASHED', 'OUT_OF_MEMORY') and not d.row.get('near_limit')


def limits(q):
    """The time limits an answer was found under; they are part of its key."""
    return ' limits %g %g %g' % (program.TIME_LIMIT, guard.CHECK_LIMIT, isolate.hard_limit(q))


def usable(old, engine):
    """Would the same run happen again, and in time? The computer can be half as fast as it was: a cached answer
    must never hide a time-out."""
    return bool(old and old['code']) and old['row']['time'] < program.TIME_LIMIT / 2 and engine.of(old['used']) == old['code']


def load(store):
    return json.load(open(store, encoding='utf-8')) if os.path.exists(store) else {}


def save(store, data):
    os.makedirs(os.path.dirname(store), exist_ok=True)
    with open(store + '.tmp', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f)
    os.replace(store + '.tmp', store)


def answers(files, store, fresh=False, jobs=1, only=None, seen=None):
    """The result of every question, from the cache where neither the question nor the code that ran for it changed.
    only(name, question): leave out the others. seen(file, row, cached): called for each."""
    cache, engine = load(store), fingerprint.Engine(ROOT)
    tasks, plan, times = [], [], []
    for f in files:
        with open(f, encoding='utf-8') as source:
            text, name = source.read(), os.path.basename(f)
        for k, (q, key) in enumerate(zip(parse_program(text, name)[1], fingerprint.questions(text, name), strict=True)):
            if only and not only(name, q.qid):
                continue
            key += limits(q)
            old = cache.get(key)
            if not fresh and usable(old, engine):
                plan.append((f, key, q.qid, old['row']))
            else:
                plan.append((f, key, q.qid, None))
                tasks.append((f, k, q, isolate.hard_limit(q)))
                times.append(old['row']['time'] if old else 0)
    slow = [k for k in sorted(range(len(tasks)), key=lambda k: -times[k]) if times[k] > 1]  # the longest first
    rows, done = collections.defaultdict(list), pool.run(tasks, jobs, first=slow)
    for f, key, qid, row in plan:
        cached = row is not None
        if not cached:
            d = next(done, None)
            if d is None:
                raise ValueError('missing reply for %s %s' % (f, qid))
            row = d.row
            # without a code it is never used again; only its time is remembered
            cache[key] = {'code': engine.of(d.used) if keep(d) else None, 'used': sorted(d.used), 'row': row}
        if row.get('q') != qid:
            raise ValueError('expected %s %s, got %s' % (f, qid, row.get('q')))
        rows[f].append(row)
        if seen:
            seen(f, row, cached)
    if next(done, None) is not None:
        raise ValueError('unexpected extra worker reply')
    if fingerprint.Engine(ROOT).rest != engine.rest or fingerprint.Engine(ROOT).functions != engine.functions:
        raise SystemExit('the engine was changed during the run: nothing was kept, run it again')
    save(store, cache)
    return Result(dict(rows), len(tasks))


def short(row):
    row = engine_view(row)
    return [row['status'], row['answer'], row['level']]


def confirmed(rows):
    return sorted('%s %s' % (os.path.basename(f), r['q']) for f, rs in rows.items() for r in rs if r.get('confirmed') == 'independent')


def unlabelled(rows):
    """Answered results that do not say how they were confirmed."""
    return ['%s %s: answered without confirmed and final' % (os.path.basename(f), r['q'])
            for f, rs in rows.items() for r in rs if r['status'] == 'ANSWERED' and not (r.get('confirmed') and r.get('final'))]


def compare(rows, accepted):
    """What differs from the accepted answers, one line each."""
    now = {'%s %s' % (os.path.basename(f), r['q']): r for f, rs in rows.items() for r in rs}
    out = []
    for k in list(accepted) + [k for k in now if k not in accepted]:
        a, b = accepted.get(k), now.get(k)
        if a is None or b is None or short(b) != a:
            out.append('%s: %s -> %s %s' % (k, a, b and short(b), (b or {}).get('detail') or ''))
    return out


def judge(name, row):
    """Is this the expected result of a test question?"""
    import run_tests
    suite = name[:-4]
    return run_tests.sound(row) if suite == 'soundness' else run_tests.expected(suite, row)


def test_files():
    import run_tests
    return [os.path.join(ROOT, 'tests', s + '.flk') for s in run_tests.EXPECT] + [os.path.join(ROOT, 'bench', 'soundness.flk')]


def tests(fresh, jobs, suites):
    """The test questions (in workers) and the given other suites (one process each). Returns the names that failed."""
    import run_tests
    bad, t0 = [], time.time()

    def seen(f, row, cached):
        name = os.path.basename(f)
        if not judge(name, row):
            bad.append('%s %s' % (name[:-4], row['q']))
            print('FAIL %s %s' % (bad[-1], json.dumps(row)[:300]), flush=True)
    files = test_files()
    r = answers(files, os.path.join(CACHE, 'tests.json'), fresh, jobs, lambda name, q: name != 'soundness.flk' or q not in run_tests.SLOW_PROBES, seen)
    for path in files:
        suite = os.path.basename(path)[:-4]
        if suite == 'soundness':
            import soundness
            required = set(soundness.keys(path)) - run_tests.SLOW_PROBES
        else:
            required = set(run_tests.EXPECT[suite])
        ids = [row['q'] for row in r.rows.get(path, [])]
        if not required or set(ids) != required or len(ids) != len(required):
            bad.append(suite + ': missing, duplicate or unexpected test question')
    n = sum(map(len, r.rows.values()))
    if not n:
        bad.append('empty regression corpus')
    print('test questions: %d, computed %d, from the cache %d (%.0f s)' % (n, r.ran, n - r.ran, time.time() - t0), flush=True)

    def one(name):
        t1 = time.time()
        return subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'tests', 'run_tests.py'), name], capture_output=True, text=True), t1, time.time()
    own = [s for s in suites if s in ('loop', 'isolation')]  # these start workers themselves: alone
    with ThreadPoolExecutor(jobs if pool.busy() < pool.CPU_LIMIT else 1) as two:
        rest = [s for s in suites if s not in own]
        ended = list(zip(rest, two.map(one, rest)))
    ended += [(s, one(s)) for s in own]
    for name, (p, t1, t2) in ended:
        out = [l for l in p.stdout.splitlines() if not l.startswith('ok')]
        print('suite %s: %s (%.0f s)' % (name, 'ok' if p.returncode == 0 else 'FAILED', t2 - t1), flush=True)
        if p.returncode:
            bad.append(name)
            print('\n'.join(l[:300] for l in out + p.stderr.splitlines()[-3:]), flush=True)
    return bad


def changed_files():
    git = lambda *a: subprocess.run(['git', '-C', ROOT, *a], capture_output=True, text=True, check=True).stdout.splitlines()
    return set(git('diff', '--name-only', 'HEAD')) | set(git('ls-files', '--others', '--exclude-standard'))


def main(argv):
    from run import idle
    idle()
    t0 = time.time()
    jobs = int(argv[argv.index('--jobs') + 1]) if '--jobs' in argv else 1
    what, fresh = argv[0] if argv else '', '--fresh' in argv
    bad = []
    if what == 'quick':
        changed = changed_files()
        bad = tests(False, jobs, suites_for(changed))
        # the smoke set is computed again whatever the cache says
        smoke = answers([os.path.join(ROOT, 'tests', s + '.flk') for s in SMOKE], os.path.join(CACHE, 'smoke.json'), True, jobs)
        bad += ['smoke set: %s %s' % (os.path.basename(f), r['q']) for f, rs in smoke.rows.items() for r in rs if not judge(os.path.basename(f), r)]
        bad += unlabelled(smoke.rows)
    elif what == 'full':
        bad = tests(True, jobs, list(FILES) + ['sums'])
    elif what in ('papers', 'accept'):
        if not PAPERS:
            print('No development papers configured in this checkout')
            return 2
        r = answers(PAPERS, os.path.join(CACHE, 'papers.json'), fresh, jobs)
        n = sum(map(len, r.rows.values()))
        if not n:
            print('No paper questions found')
            return 2
        print('paper answers: %d, computed %d, from the cache %d' % (n, r.ran, n - r.ran))
        if what == 'accept':
            now = {'%s %s' % (os.path.basename(f), row['q']): short(row) for f, rs in r.rows.items() for row in rs}
            with open(ACCEPTED, 'w', encoding='utf-8', newline='\n') as out:  # one answer per line, so that git shows what changed
                out.write('{\n' + ',\n'.join(json.dumps(k) + ': ' + json.dumps(v) for k, v in now.items()) + '\n}\n')
            with open(CONFIRMED, 'w', encoding='utf-8', newline='\n') as out:
                out.write(json.dumps(confirmed(r.rows), indent=0) + '\n')
        else:
            # answers that are new but not matched with the official key: they stay refused in the accepted list and in every score
            open_ones = load(UNCONFIRMED)
            seen = {'%s %s' % (os.path.basename(f), row['q']): short(row) for f, rs in r.rows.items() for row in rs}
            bad = compare(r.rows, load(ACCEPTED))
            for k, v in open_ones.items():
                if seen.get(k) == v:
                    bad = [line for line in bad if not line.startswith(k + ': ')]
                    print('not confirmed by the official key, counted as refused: %s %s' % (k, v))
            bad += unlabelled(r.rows)
            kept = confirmed(r.rows)
            bad += ['%s: no longer confirmed by the final check' % k for k in load(CONFIRMED) or [] if k not in kept]
            all_rows = [x for rs in r.rows.values() for x in rs]
            print('final check: %d independent, %d engine-only, %d refused' % (
                len(kept), sum(x.get('confirmed') == 'engine-only' for x in all_rows), sum(x.get('final') == 'refused' for x in all_rows)))
            # 'independent' means the computation was re-checked, not that the answer is proved: TESTED and elimination are in it
            print('by trust: ' + ' / '.join('%d %s' % (c, t.split(':')[0]) for t, c in collections.Counter(trust(x) for x in all_rows).most_common()))
            for line in bad:
                print('CHANGED', line)
            for f, rs in r.rows.items():
                for row in rs:
                    if row.get('near_limit'):
                        print('near its time limit: %s %s (%.0f s)' % (os.path.basename(f), row['q'], row['time']))
    elif what == 'map':
        count = collections.defaultdict(lambda: [0, []])
        for e in load(os.path.join(CACHE, 'tests.json')).values():
            for f in {u.split(':')[0] for u in e['used']}:
                count['quod/' + f][0] += 1
        for s, files in FILES.items():
            for f in files:
                count[f if f != '*' else 'quod/*'][1].append(s)
        for f in sorted(count):
            print('%-28s %4d test questions  %s' % (f, count[f][0], ' '.join(count[f][1])))
        return 0
    else:
        print(__doc__)
        return 2
    print('%s in %.0f s' % ('FAILED %d: %s' % (len(bad), '; '.join(b[:60] for b in bad)) if bad else 'ALL PASSED', time.time() - t0))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
