"""Tokenizer and recursive-descent parser for Quod expressions.

AST nodes are tuples:
  ('num', Fraction) ('name', s) ('str', s)
  ('bin', op, a, b)   op in + - * / ^
  ('neg', a)
  ('call', name, [args])
  ('cmp', [ops], [operands])  chained comparison, ops in = != < <= > >= in
  ('and', a, b) ('or', a, b) ('not', a)
  ('list', [items])
  ('index', a, i)
  ('range', a, b)            inclusive integer range a..b
  ('comp', agg, body, [(var, iter)], cond)
"""
import re
from fractions import Fraction


class FlkSyntaxError(Exception):
    def __init__(self, msg, pos=None, src=None):
        self.msg, self.pos, self.src = msg, pos, src
        super().__init__(self.render())

    def render(self):
        if self.src is None or self.pos is None:
            return self.msg
        return '%s at column %d: %s<<HERE>>%s' % (self.msg, self.pos + 1, self.src[:self.pos], self.src[self.pos:])


TOK = re.compile(r'''
 (?P<ws>\s+)
|(?P<num>\d+\.\d+|\d+|\.\d+)
|(?P<str>"[^"]*")
|(?P<name>[A-Za-z_][A-Za-z_0-9]*'*)
|(?P<op>[\u2212\u2264\u2265\u2260]|\.\.|==|!=|<=|>=|\*\*|[-+*/^()\[\],<>=|:])
''', re.X)

PASTED = {'\u2212': '-', '\u2264': '<=', '\u2265': '>=', '\u2260': '!='}  # signs copied from a printed text
KEYWORDS = {'and', 'or', 'not', 'for', 'in', 'if'}
AGGS = {'sum', 'prod', 'count', 'list', 'set', 'all', 'any', 'max', 'min'}


def tokenize(src):
    out, i = [], 0
    while i < len(src):
        m = TOK.match(src, i)
        if not m:
            raise FlkSyntaxError('unexpected character %r' % src[i], i, src)
        k = m.lastgroup
        v = m.group(k)
        if k != 'ws':
            v = PASTED.get(v, v) if k == 'op' else v
            if k == 'op' and v == '**':
                v = '^'
            if k == 'op' and v == '==':
                v = '='
            if k == 'name' and v in KEYWORDS:
                k = 'kw'
            out.append((k, v, i))
        i = m.end()
    out.append(('end', '', len(src)))
    # implicit multiplication between ADJACENT tokens: 2x, 3pi, 2(x+1), (a+b)(c+d), 2sqrt(3)
    res = []
    for k, tok in enumerate(out):
        if res:
            pk, pv, pp = res[-1]
            kk, kv, kp = tok
            adjacent = pp + len(pv) == kp
            if adjacent and ((pk == 'num' and (kk == 'name' or kv in ('(', '['))) or
                             (pv == ')' and pk == 'op' and (kk == 'name' or (kv == '(' and kk == 'op')))):
                res.append(('op', '*', kp))
        res.append(tok)
    return res


class Parser:
    def __init__(self, src):
        self.src = src
        self.t = tokenize(src)
        self.i = 0

    def peek(self, k=0):
        return self.t[self.i + k]

    def take(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def accept(self, v):
        if self.peek()[1] == v and self.peek()[0] in ('op', 'kw'):
            return self.take()
        return None

    def expect(self, v):
        tok = self.accept(v)
        if not tok:
            got = self.peek()
            raise FlkSyntaxError('expected %r, found %r' % (v, got[1] or 'end of line'), got[2], self.src)
        return tok

    def done(self):
        if self.peek()[0] != 'end':
            tok = self.peek()
            raise FlkSyntaxError('unexpected %r' % tok[1], tok[2], self.src)

    # grammar -----------------------------------------------------------
    def expr(self):
        return self.or_()

    def or_(self):
        a = self.and_()
        while self.accept('or'):
            a = ('or', a, self.and_())
        return a

    def and_(self):
        a = self.not_()
        while self.accept('and'):
            a = ('and', a, self.not_())
        return a

    def not_(self):
        if self.accept('not'):
            return ('not', self.not_())
        return self.cmp()

    CMPS = ('=', '!=', '<', '<=', '>', '>=', 'in')

    def cmp(self, allow_in=True):
        a = self.rng()
        ops, xs = [], [a]
        while self.peek()[1] in self.CMPS and self.peek()[0] in ('op', 'kw'):
            if self.peek()[1] == 'in' and not allow_in:
                break
            ops.append(self.take()[1])
            xs.append(self.rng())
        if not ops:
            return a
        return ('cmp', ops, xs)

    def rng(self):
        a = self.add()
        if self.accept('..'):
            return ('range', a, self.add())
        return a

    def add(self):
        a = self.mul()
        while self.peek()[1] in ('+', '-') and self.peek()[0] == 'op':
            op = self.take()[1]
            a = ('bin', op, a, self.mul())
        return a

    def mul(self):
        a = self.unary()
        while self.peek()[1] in ('*', '/') and self.peek()[0] == 'op':
            op = self.take()[1]
            a = ('bin', op, a, self.unary())
        return a

    def unary(self):
        if self.accept('-'):
            return ('neg', self.unary())
        if self.accept('+'):
            return self.unary()
        return self.power()

    def power(self):
        a = self.postfix()
        if self.accept('^'):
            return ('bin', '^', a, self.unary())
        return a

    def postfix(self):
        a = self.atom()
        while True:
            if self.peek()[1] == '(' and a[0] == 'name':
                self.take()
                a = self.call(a[1])
            elif self.peek()[1] == '[' and self.peek()[0] == 'op':
                self.take()
                idx = self.expr()
                self.expect(']')
                a = ('index', a, idx)
            else:
                return a

    def call(self, name):
        args = []
        if self.accept(')'):
            return ('call', name, args)
        first = self.expr()
        if self.peek()[1] == 'for':
            if name not in AGGS:
                raise FlkSyntaxError('comprehension needs one of %s, not %r' % (sorted(AGGS), name),
                                     self.peek()[2], self.src)
            node = self.comprehension(name, first)
            self.expect(')')
            return node
        args.append(first)
        while self.accept(','):
            args.append(self.expr())
        self.expect(')')
        return ('call', name, args)

    def comprehension(self, agg, body):
        gens = []
        while self.accept('for'):
            names = [self.name()]
            while self.accept(','):
                names.append(self.name())
            self.expect('in')
            it = self.cmp(allow_in=False)
            gens.append((names if len(names) > 1 else names[0], it))
        cond = None
        if self.accept('if'):
            cond = self.expr()
        return ('comp', agg, body, gens, cond)

    def name(self):
        tok = self.take()
        if tok[0] != 'name':
            raise FlkSyntaxError('expected a name, found %r' % tok[1], tok[2], self.src)
        return tok[1]

    def atom(self):
        tok = self.take()
        k, v, pos = tok
        if k == 'num':
            return ('num', Fraction(v))
        if k == 'str':
            return ('str', v[1:-1])
        if k == 'name':
            return ('name', v)
        if v == '(':
            e = self.expr()
            self.expect(')')
            return e
        if v == '[':
            if self.accept(']'):
                return ('list', [])
            first = self.expr()
            if self.peek()[1] == 'for':
                node = self.comprehension('list', first)
                self.expect(']')
                return node
            items = [first]
            while self.accept(','):
                items.append(self.expr())
            self.expect(']')
            return ('list', items)
        raise FlkSyntaxError('unexpected %r' % (v or 'end of line'), pos, self.src)


def parse_expr(src):
    p = Parser(src)
    e = p.expr()
    p.done()
    return e
