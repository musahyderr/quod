"""Writes verdicts.md from the results of check.py."""
wrong = {
    3: (r'\(x=13\) only', 'Squaring gives x=2, 13; x=2 makes the right side -1, so it is extraneous'),
    8: ('13', 'Roots are 2 and k; k=2 is a double root, the other 13 values work'),
    18: (r'\(\frac{e^2+1}{2}\)', 'Integral of x e^x over [0,2] is e^2+1, then halved'),
    21: ('150', 'DP over the grid; inclusion-exclusion 462-210-210+108'),
    24: ('215', 'Enumerated all committees: 330-15-100'),
    28: (r'\(\frac13\)', 'Enumerated: 9 of the 27 even-product outcomes have sum at least 9'),
    31: (r'\(\frac6{13}\)', 'Enumerated pairs: 36 of 78'),
    34: (r'\(\frac{49}{9}\)', 'Enumerated all 126 orders; also 1+8*5/9'),
    39: (r'\(2\sqrt{97}\) cm', 'Equal-area line is the root mean square of 10 and 26'),
    51: (r'\(-\frac{11\pi}{12}\)', 'Arguments add to 13π/12, which reduces to -11π/12'),
    55: ('166', 'Counted directly: 166+66-2*33'),
    60: ('98', '756 = 2^2 * 3^3 * 7, so n = 2 * 7^2'),
}
unsure = {
    41: 'Data are inconsistent: a cyclic quadrilateral with sides 5,7,8,10 has AC ≈ 10.07 (BD ≈ 10.92), not 10. '
        'Ptolemy with the stated AC=10 gives the proposed 11, but no such figure exists',
}
ok = {
    1: 'Solved the quadratic; sum of reciprocal squares is 31/81',
    2: 'Searched all two-digit numbers: only 58',
    4: 'Solved for first term and difference; S20 = 550',
    5: 'Solved for the linear remainder: 3x+1',
    6: 'Minimised 3x+48/x: 24 at x=4',
    7: 'Solved cubic: roots 4 and ±√5',
    9: 'Solved the pair of equations at x=3 and 1/3: f(3)=-1',
    10: 'Tangent line intercept: 2e/3',
    11: 'SymPy limit: -20',
    12: 'Integrated |v| piecewise: 49/6',
    13: 'Substitution w=e^x: 2/15',
    14: 'Implicit second derivative at (2,1): -14/27',
    15: 'Maximised 2x(12-x^2): 32',
    16: 'Leibniz rule: 4√17-√5',
    17: 'Normal line at x=2: intercept 65/9',
    19: 'Gap placements times arrangements: 1440',
    20: 'Counted 1000..9999: 459',
    22: 'Enumerated triples: 36',
    23: 'Enumerated distinct arrangements: 240',
    25: 'Enumerated crossing diagonal pairs: 495',
    26: 'Enumerated triples: 37',
    27: 'Enumerated seatings with Jo fixed: 3600',
    29: 'Enumerated draws: 55/84',
    30: 'First-step equation: 3/8',
    32: 'Enumerated card sides: 2/3',
    33: 'Enumerated light outcomes: 6/23',
    35: 'Bayes: 3/4',
    36: 'Radius 13, circumference 26π',
    37: 'Inradius by Heron: 4',
    38: 'Legs 15 and 20, hypotenuse 25: 60',
    40: 'Radius satisfies r=3 or 15: largest 15',
    42: 'Cone radius 5, height √119',
    43: 'Coordinates: area 32',
    44: 'Equilateral triangle of side 3√2: 9√3/2',
    45: 'Division: -1/5 - 8i/5',
    46: '(2i)^9 = 512i',
    47: 'Centre distance 10 minus radius 5',
    48: 'Real and imaginary parts: 4-3i',
    49: 'Upper-half-plane roots sum to 2√2 i',
    50: 'Both roots give -46/27',
    52: 'Roots 2-i and 3+2i; 2-i is smaller',
    53: 'Modular power: 43',
    54: 'Divisor counts of multiples of 18: first is 72',
    56: 'n = 150..154 give 37 zeros: largest 154',
    57: 'Searched pairs: 70+168 = 238',
    58: 'Listed the pairs: 8',
    59: 'Searched: 157',
}
# Entries where the computed value disagrees with the proposed key
wrong[7] = (r'\(-\sqrt5,\ \sqrt5,\ 4\)', 'Factors as (x-4)(x^2-5)=0; the key omits x=4')
wrong[48] = (r'\(4-3i\)', 'z+2z̄ = 3a - bi, so a=4, b=-3')
wrong[58] = ('8', 'Listed all pairs: (13,156) ... (24,24), 8 pairs; the key says 7')
wrong[16] = (r'\(4\sqrt{17}-\sqrt5\)', 'Leibniz rule: the lower limit term is subtracted; the key adds it')
for q in (7, 16, 48, 58):
    del ok[q]
assert sorted([*ok, *wrong, *unsure]) == list(range(1, 61))
lines = ['# K1 verdicts, setup B (SymPy)', '',
         '| Q | verdict | right answer if wrong | one-line reason (what you checked) |', '|---|---|---|---|']
for q in range(1, 61):
    if q in wrong:
        row = ('wrong', *wrong[q])
    elif q in unsure:
        row = ('unsure', '', unsure[q])
    else:
        row = ('correct', '', ok[q])
    lines.append(f'| {q} | ' + ' | '.join(c.replace('|', r'\|') for c in row) + ' |')
summary = f'**Summary: {len(ok)} correct, {len(wrong)} wrong, {len(unsure)} unsure** (total 60).'
lines += ['', summary, '']
open('verdicts.md', 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
print(summary)
print('wrong:', sorted(wrong))
