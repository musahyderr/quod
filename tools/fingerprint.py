"""What does an answer depend on? A fingerprint of the question and of the engine code that ran for it.

A run is decided by its input, by the functions that ran, and by what stands outside of functions (constants, default
values, the names of all functions, the library stdlib.flk). If none of these changed, the same run would happen
again. Only the clock is left out: an answer in which a time limit had a say must not be reused (see tests/check.py).
Comments, blank lines and docstrings do not count."""
import ast
import hashlib
import os
import sys


def digest(*parts):
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode('utf-8') + b'\0')
    return h.hexdigest()


class Engine:
    """The functions of an engine folder, and everything outside of them."""

    def __init__(self, root):
        self.functions, rest = {}, [sys.version]
        folder = os.path.join(root, 'quod')
        for path in sorted(os.path.join(d, n) for d, _, names in os.walk(folder) for n in names):
            name = os.path.relpath(path, folder).replace(os.sep, '/')
            if name.endswith('.py'):
                tree = ast.parse(open(path, encoding='utf-8').read())
                if name not in ('pool.py', 'isolate.py'):  # they run every question: all of them counts
                    self.cut(name, tree, '')
                rest.append(name + ast.dump(tree))
            elif name.endswith(('.quod', '.flk')):
                rest.append(name + open(path, encoding='utf-8').read())
        self.rest = digest(*rest)

    def cut(self, name, node, prefix):
        """Take the bodies of functions and methods out of the tree; what is left counts for every question."""
        for d in node.body:
            if isinstance(d, ast.ClassDef):
                self.cut(name, d, prefix + d.name + '.')
            elif isinstance(d, ast.FunctionDef):
                if ast.get_docstring(d) is not None:
                    d.body = d.body[1:] or [ast.Pass()]
                key = name + ':' + prefix + d.name
                self.functions[key] = digest(self.functions.get(key, ''), *map(ast.dump, d.body))
                d.body = [ast.Pass()]

    def of(self, used):
        """The fingerprint for a run in which the functions `used` ran. A name that is no function (module level code) is in rest."""
        return digest(self.rest, *[u + self.functions.get(u, '') for u in sorted(used)])


def questions(text, name):
    """One key per question: its own lines and everything outside of the questions, comments left out."""
    blocks, outside, cur = [], [], None
    for raw in text.splitlines():
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        if line.startswith('question'):
            blocks.append([])
            cur = blocks[-1]
        if cur is None:
            outside.append('%d %s' % (len(blocks), line))  # a line after 'end' belongs to the question before it
        else:
            cur.append(line)
            if line == 'end':
                cur = None
    return [digest(name, '\n'.join(outside), '\n'.join(b)) for b in blocks]


