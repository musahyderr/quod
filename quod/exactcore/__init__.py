"""Quod exact counting core: certified root counting, isolation and Mahler bounds.

Pure Python, exact integer / Fraction arithmetic.  Every public function returns a Result
(status EXACT | BOUNDED | REFUSED, value, certificate, reason); check_certificate replays
a certificate independently.
"""
from .core import Result
from .real import squarefree_part, count_real_roots, isolate_real_roots, refine_real_root
from .circle import count_unit_circle
from .cplx import count_roots_in_box, isolate_roots_in_box, isolate_complex_roots, mahler_measure
from .graeffe import mahler_graeffe
from .krawczyk import refine_complex_root
from .cyclo import cyclotomic_part
from .salem import classify, power_sums, trace_poly
from .check import check_certificate

__all__ = ['Result', 'squarefree_part', 'count_real_roots', 'isolate_real_roots', 'refine_real_root',
           'count_unit_circle', 'count_roots_in_box', 'isolate_roots_in_box', 'isolate_complex_roots',
           'mahler_measure', 'mahler_graeffe', 'refine_complex_root', 'cyclotomic_part',
           'trace_poly', 'classify', 'power_sums',
           'check_certificate']
