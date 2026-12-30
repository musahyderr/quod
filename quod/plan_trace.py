"""CLI diagnostics, generated after the worker exits. Never used as evidence."""
METHOD = {
    'newton':'polynomial degree and forward differences',
    'shift':'nonzero denominators and shifted cancellation',
    'residues':'integer polynomial and complete periods',
    'split':'linearity on the same finite interval',
    'grid':'affine slope, positive modulus and Euclidean floor sum',
    'orbit':'finite transition, prefix and complete cycles',
    'jet':'coefficient of the requested derivative order times factorial',
}


def describe(r):
    out = {'q':r['q'],'status':r['status'],'reading':r.get('restated',[]),
           'interpretation_verified':False,'trust':r.get('trust')}
    if 'bound_receipt' in r:
        proof = r['bound_receipt']
        return dict(out, route=r['plan']['rules'], scope=r['confirmation_scope'],
                    target=proof['target'], steps=proof['steps'],
                    budget_upper=proof['budget_upper'], relation=proof['relation'],
                    obligations=['defined and nonnegative', 'necessary bounds', 'no feasible point'],
                    external_replay='unsupported')
    if 'block_receipt' in r:
        return dict(out,route=['block'],scope=r['confirmation_scope'],
                    target=r['block_receipt']['target'],original_terms=r['plan']['terms'],
                    obligations=['distinct members','consecutive positions','unique option if present'],
                    external_replay='pending')
    if 'finite_receipt' not in r:
        return dict(out, route='ordinary evaluation', reason='no accepted plan',
                    detail=r.get('detail',''), external_replay='not evaluated')
    proof = r['finite_receipt']
    names = []
    def visit(t):
        names.append(t[0])
        if t[0]=='split':
            visit(t[1])
            visit(t[2])
    for step in proof['steps']:
        visit(step)
    return dict(out,route=names,obligations=[METHOD[x] for x in dict.fromkeys(names)],
                target=proof['target'],scope=r['confirmation_scope'],
                original_terms=r['plan']['terms'],estimated_work_units=r['plan']['work_units'],
                external_replay='pending, pass original file and JSONL to k2.py')
