"""Certificate interchange: version tag and a lossless JSON encoding (see CERTIFICATES.md).

JSON numbers are integers of any size; a rational is {"q": [num, den]} with den > 0 and
gcd(num, den) = 1; tuples become arrays.  Strings ("inf", "-inf", kinds), booleans and null stay as they are.
"""
import json
from fractions import Fraction

from .core import FORMAT  # noqa: F401  (re-exported)


def _enc(x):
    if isinstance(x, Fraction):
        return {'q': [x.numerator, x.denominator]}
    if isinstance(x, dict):
        return {k: _enc(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_enc(v) for v in x]
    return x


def _dec(x):
    if isinstance(x, dict):
        if set(x) == {'q'}:
            n, d = x['q']
            if not (isinstance(n, int) and isinstance(d, int) and d > 0):
                raise ValueError('bad rational')
            return Fraction(n, d)
        return {k: _dec(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_dec(v) for v in x]
    return x


def dumps(cert):
    return json.dumps(_enc(cert), separators=(',', ':'))


def loads(text):
    return _dec(json.loads(text))
