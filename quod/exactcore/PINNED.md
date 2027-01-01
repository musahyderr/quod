# The exact counting core: pinned checksums

The operators behind `countroots`, `unitcircle`, `realroots`, `complexroots`, `mahler`, `cyclotomic`, `series` and the
other exact polynomial tools. Every result carries a certificate that `check.py` replays with its own arithmetic;
`checker_cpp/check.cpp` is a second, independent replay in C++ (GMP), used with `QUOD_CPPCHECK=1`.

These files are pinned: `tests/run_tests.py exactops` fails if any of them differs from the checksums below. A change to
the core must update its checksum here in the same commit, so that every change to it is a deliberate one.

SHA256 of every file:

```
21f2d587e1fa6a10e265e6b57d112f7fb545759dd3b10bd3e1e87e4258515205  __init__.py
ade2776a9b0ea7b05a8cf075f4435631a788bc427da83174b15ffa7af53ae229  adapter.py
caba3e85b3fbdff15a4fd477b496347747f1e45858a21984ea809afe9dc24ff3  ball.py
e8bef6df779792e33b23ac9fa8976c84a32988dfa2d711c8a52e3e3c598d4f78  certfmt.py
9618736ffa72a031b6145335da5a02f58c9cb350497427a7eede1859072e53cf  check.py
790b6736ab1731a9bbff6b08665c0b265864b72f9b5b29d2617639fa380c7d91  checker_cpp/check.cpp
5a1cdd6490b3053cd14d2ac8784df561adc0c2ea3d14e88ff92485898fcf1af7  checker_cpp/run_corpus.sh
7bed0227f65fd638c7184fd7bd4f4f39df82c7f2ca1acb85ef318fce16d57431  circle.py
414268e7dfcb8d956fab12fcec23ef4188c2fa5b8f1ab1b9844d24a1b04037be  core.py
bad4830e2b6489b5512d41486d4ffaa6dde1c03bf12129ef3650e2093de89d60  cplx.py
f463f6725970e0b39cf38d9d3af303d37cef5af203ccfd9af7048de20d7b0f11  cyclo.py
ced5aeb3822289d9e19512fb9b5bb566417d3cf69d0645348b316b50b386fe8c  graeffe.py
1887e08c29cf3cc457ceb9ea69eac7acf4ff07a2d7a0ba72f9ce7f5ae346ead3  krawczyk.py
bfb1415d6d9437f8191d1b6fa1bb0ffd421ca1f0d76631b1936761830bc0d238  real.py
6ad93c255eaa2c46bcb871a53692cf434b1c9f88048b07b6f9e1ed2abbff6dc9  salem.py
342fcbf988509f5b71bc26f028a7d9a3bd4e66156f04711078b064c0e6eb0df7  series/__init__.py
80150bd519fae48034df362a2c4f040c0c6747a923b30e33a7921f30f371e768  series/expr.py
669b6efe615f4a7f5732b8561a1cbc1ab9656704791d97d2d3bd11b1a238a8ee  series/interval.py
5baf701b513367bb42838846a698a2f4ae19cf6c3256f4d4ab5c3105c6c1147a  series/methods.py
```
