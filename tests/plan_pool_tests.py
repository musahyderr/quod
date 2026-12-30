"""Same id and same file basename, different contents, one worker."""
from pathlib import Path
import os,sys,tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import plan, pool, program, isolate, sum_replay
with tempfile.TemporaryDirectory() as tmp:
    tasks, original = [], []
    for i, exp in enumerate(['sum(1/(k*(k+1)) for k in 1..50000)', '1/0',
                             'sum(k for k in 1..200)', 'sum(1/(k*(k+1)) for k in 1..50000)']):
        p=Path(tmp)/str(i)/'same.flk'
        p.parent.mkdir()
        src=f'question z\nanswer {exp}\nend\n'
        p.write_text(src,encoding='utf8')
        s,qs=program.parse_program(src)
        original.append((qs[0],s))
        tasks.append((str(p),0,qs[0],isolate.hard_limit(qs[0])))
    done=list(pool.run(tasks,script=os.path.abspath(plan.__file__),memory_mb=isolate.MEMORY_MB))
    assert len({d.pid for d in done}) == 1
    assert [d.row.get('answer') for d in done] == ['50000/50001',None,'20100','50000/50001']
    assert done[1].row['status']=='ERROR' and 'finite_receipt' not in done[1].row
    for i in [0,2,3]:
        r=done[i].row
        assert sum_replay.verify(*original[i], r['finite_receipt'], r['answer'])
    assert not sum_replay.verify(*original[2],done[0].row['finite_receipt'],'50000/50001')
    print('PASS one worker, four files, one id, failure recovery and receipt pinning')
