// Independent C++ replayer for quod-exactcore/1 certificates.
// Kinds: squarefree, real_count, real_isolation, real_enclosure, unit_circle (spec: ../CERTIFICATES.md).
// Exact arithmetic only (GMP). Shares no code with the Python solver or checker.
// Exit 0 = ACCEPT, 1 = REJECT, 2 = UNSUPPORTED / internal error.
#ifdef NDEBUG
#error Assertions must remain enabled
#endif
#include <gmpxx.h>
#include <iostream>
#include <map>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using std::string; using std::vector;
using Z = mpz_class; using Q = mpq_class;
struct Reject : std::runtime_error { using std::runtime_error::runtime_error; };
struct Unsupported : std::runtime_error { using std::runtime_error::runtime_error; };
static void need(bool ok, const string &why) { if (!ok) throw Reject(why); }

// ---------- minimal JSON with bignum integers ----------
struct J {
    enum T { NUL, BOOL, INT, STR, ARR, OBJ } t = NUL;
    bool b = false; Z i; string s; vector<J> a; std::map<string, J> o;
    const J &at(const string &k) const { auto f = o.find(k); need(t == OBJ && f != o.end(), "missing field " + k); return f->second; }
    bool has(const string &k) const { return t == OBJ && o.count(k); }
};
struct Parser {
    const string &x; size_t p = 0; int depth = 0;
    static const int MAX_DEPTH = 64;   // hostile nesting is REJECTed, never recursed into
    explicit Parser(const string &s) : x(s) {}
    void ws() { while (p < x.size() && isspace((unsigned char)x[p])) ++p; }
    char peek() { ws(); need(p < x.size(), "json: eof"); return x[p]; }
    void eat(char c) { need(peek() == c, string("json: expected ") + c); ++p; }
    J val() {
        char c = peek(); J v;
        if (c == '{' || c == '[') { need(++depth <= MAX_DEPTH, "json: nesting too deep"); J r = nest(c); --depth; return r; }
        return scalar(c);
    }
    J nest(char c) {
        J v;
        if (c == '{') { ++p; v.t = J::OBJ; if (peek() == '}') { ++p; return v; }
            for (;;) { J k = val(); need(k.t == J::STR, "json: key"); eat(':'); need(!v.o.count(k.s), "json: duplicate key"); v.o[k.s] = val();
                if (peek() == ',') { ++p; continue; } eat('}'); return v; } }
        if (c == '[') { ++p; v.t = J::ARR; if (peek() == ']') { ++p; return v; }
            for (;;) { v.a.push_back(val()); if (peek() == ',') { ++p; continue; } eat(']'); return v; } }
        throw Reject("json: internal");
    }
    J scalar(char c) {
        J v;
        if (c == '"') { ++p; v.t = J::STR; while (p < x.size() && x[p] != '"') { need(x[p] != '\\', "json: escapes unsupported"); v.s += x[p++]; } eat('"'); return v; }
        if (x.compare(p, 4, "true") == 0) { p += 4; v.t = J::BOOL; v.b = true; return v; }
        if (x.compare(p, 5, "false") == 0) { p += 5; v.t = J::BOOL; return v; }
        if (x.compare(p, 4, "null") == 0) { p += 4; return v; }
        size_t q = p; if (x[p] == '-') ++p;
        need(p < x.size() && isdigit((unsigned char)x[p]), "json: value");
        while (p < x.size() && isdigit((unsigned char)x[p])) ++p;
        need(p >= x.size() || (x[p] != '.' && x[p] != 'e' && x[p] != 'E'), "json: non-integer number");
        v.t = J::INT; v.i = Z(x.substr(q, p - q)); return v;
    }
};

// ---------- polynomials over Q (lowest degree first, always trimmed) ----------
using P = vector<Q>;
static P trim(P a) { while (!a.empty() && a.back() == 0) a.pop_back(); return a; }
static int deg(const P &a) { return (int)a.size() - 1; }
static P poly(const J &j) { need(j.t == J::ARR, "polynomial expected"); P r; for (auto &e : j.a) { need(e.t == J::INT, "integer coefficient"); r.push_back(Q(e.i)); } return trim(r); }
static Z integer(const J &j) { need(j.t == J::INT, "integer expected"); return j.i; }
static P add(const P &a, const P &b) { P r(std::max(a.size(), b.size())); for (size_t i = 0; i < a.size(); ++i) r[i] += a[i]; for (size_t i = 0; i < b.size(); ++i) r[i] += b[i]; return trim(r); }
static P scale(const P &a, const Q &c) { P r(a); for (auto &x : r) x *= c; return trim(r); }
static P mul(const P &a, const P &b) { if (a.empty() || b.empty()) return {}; P r(a.size() + b.size() - 1); for (size_t i = 0; i < a.size(); ++i) for (size_t j = 0; j < b.size(); ++j) r[i + j] += a[i] * b[j]; return trim(r); }
static P deriv(const P &a) { P r; for (size_t i = 1; i < a.size(); ++i) r.push_back(a[i] * (int)i); return trim(r); }
static P rev(const P &a) { return trim(P(a.rbegin(), a.rend())); }
static bool eq(const P &a, const P &b) { return trim(a) == trim(b); }
static void divmod(const P &a, const P &b, P &q, P &r) {
    need(!b.empty(), "division by zero polynomial"); r = a; q.assign(a.size() >= b.size() ? a.size() - b.size() + 1 : 0, Q(0));
    while (!r.empty() && r.size() >= b.size()) { Q c = r.back() / b.back(); size_t s = r.size() - b.size(); q[s] = c;
        for (size_t i = 0; i < b.size(); ++i) r[s + i] -= c * b[i]; r = trim(r); }
    q = trim(q);
}
// prop(a,b): both nonzero, same degree, a*lc(b) == b*lc(a).
static bool prop(const P &a, const P &b) { return !a.empty() && !b.empty() && a.size() == b.size() && eq(scale(a, b.back()), scale(b, a.back())); }

// A point is a rational or +-infinity.
struct Pt { int inf = 0; Q v; };
static Pt point(const J &j) {
    Pt x; if (j.t == J::STR) { need(j.s == "inf" || j.s == "-inf", "bad infinity"); x.inf = j.s == "inf" ? 1 : -1; return x; }
    if (j.t == J::INT) { x.v = Q(j.i); return x; }
    const J &q = j.at("q"); need(q.t == J::ARR && q.a.size() == 2, "rational"); Z n = integer(q.a[0]), d = integer(q.a[1]);
    need(d > 0, "rational denominator"); Z g; mpz_gcd(g.get_mpz_t(), n.get_mpz_t(), d.get_mpz_t()); need(g == 1, "rational not reduced");
    x.v = Q(n, d); return x;
}
static int qs(const Q &v) { return mpq_sgn(v.get_mpq_t()); }
static int sign(const P &p, const Pt &x) {
    if (p.empty()) return 0;
    if (x.inf == 1) return qs(p.back());
    if (x.inf == -1) return qs(p.back()) * ((deg(p) % 2) ? -1 : 1);
    Q s = 0; for (size_t i = p.size(); i-- > 0;) s = s * x.v + p[i]; return qs(s);
}
static bool le(const Pt &a, const Pt &b) {
    if (a.inf == -1 || b.inf == 1) return true;
    if (a.inf == 1 || b.inf == -1) return false;
    return a.v <= b.v;
}
static int V(const vector<P> &T, const Pt &x) { int ch = 0, last = 0; for (auto &t : T) { int s = sign(t, x); if (!s) continue; if (last && s != last) ++ch; last = s; } return ch; }

// CHAIN: generalised Sturm / gcd chain with exact step identities.
static vector<P> chain(const J &ch, const P &A, const P &B) {
    const J &S = ch.at("S"), &steps = ch.at("steps"); need(S.t == J::ARR && steps.t == J::ARR, "chain arrays");
    vector<P> s; for (auto &e : S.a) s.push_back(poly(e));
    need(s.size() >= 2 && steps.a.size() == s.size() - 1, "chain length");
    need(eq(s[0], A) && eq(s[1], B), "chain start");
    for (size_t i = 1; i < s.size(); ++i) {
        const J &st = steps.a[i - 1]; need(st.t == J::ARR && st.a.size() == 3, "step shape");
        Z m = integer(st.a[0]), k = integer(st.a[2]); P Qp = poly(st.a[1]); need(m > 0, "step m");
        if (i + 1 < s.size()) {
            need(k > 0 && !s[i + 1].empty() && deg(s[i + 1]) < deg(s[i]), "step degrees");
            need(eq(scale(s[i - 1], Q(m)), add(mul(Qp, s[i]), scale(s[i + 1], Q(-k)))), "step identity");
        } else {
            need(k == 0, "last step kappa"); need(eq(scale(s[i - 1], Q(m)), mul(Qp, s[i])), "last step identity");
        }
    }
    need(!s.back().empty(), "chain gcd is zero");
    return s;
}
static vector<P> divG(const vector<P> &S) { vector<P> T; for (auto &x : S) { P q, r; divmod(x, S.back(), q, r); need(r.empty(), "DIV remainder"); T.push_back(q); } return T; }
static vector<P> sturm(const J &ch, const P &p) { return divG(chain(ch, p, deriv(p))); }
static int closed(const vector<P> &T, const Pt &a, const Pt &b) {
    need(le(a, b), "interval order"); int c = V(T, a) - V(T, b) + ((a.inf == 0 && sign(T[0], a) == 0) ? 1 : 0); need(c >= 0, "negative count"); return c;
}
static vector<vector<P>> tower(const J &chains, const P &p, bool full) {
    need(chains.t == J::ARR && !chains.a.empty(), "tower"); need(prop(poly(chains.a[0].at("A")), p), "tower base");
    vector<vector<P>> out;
    for (size_t j = 0; j < chains.a.size(); ++j) {
        P Pj = poly(chains.a[j].at("A")); vector<P> S = chain(chains.a[j], Pj, deriv(Pj)); out.push_back(divG(S));
        if (j + 1 < chains.a.size()) need(prop(poly(chains.a[j + 1].at("A")), S.back()), "tower link");
        else if (full) need(deg(S.back()) == 0, "tower not full");
    }
    return out;
}

// ---------- kinds ----------
static string k_squarefree(const J &c) {
    P p = poly(c.at("p")), q = poly(c.at("q"));
    if (deg(p) <= 0) { need(!c.has("chain") || c.at("chain").t == J::NUL, "constant with chain"); need(eq(q, P{Q(1)}), "constant q"); return "squarefree deg=" + std::to_string(deg(q)); }
    vector<P> T = sturm(c.at("chain"), p); need(prop(q, T[0]), "q not squarefree part"); return "squarefree deg=" + std::to_string(deg(q));
}
static string k_real_count(const J &c) {
    P p = poly(c.at("p")); Pt a = point(c.at("a")), b = point(c.at("b")); bool mult = c.at("multiplicity").b;
    need(!p.empty(), "zero polynomial");
    const J &counts = c.at("counts"); Z count = integer(c.at("count"));
    if (deg(p) == 0) { need(count == 0, "constant count"); return "real_count 0"; }
    auto L = tower(c.at("tower"), p, mult); if (!mult) need(L.size() == 1, "single level expected");
    need(counts.t == J::ARR && counts.a.size() == L.size(), "counts length"); Z sum = 0;
    for (size_t j = 0; j < L.size(); ++j) { int cj = closed(L[j], a, b); need(integer(counts.a[j]) == cj, "level count"); sum += cj; }
    need(sum == count, "count total"); return "real_count " + count.get_str();
}
static Q finite(const J &j) { Pt x = point(j); need(x.inf == 0, "finite rational expected"); return x.v; }
static Pt at(const Q &v) { Pt x; x.v = v; return x; }
static string k_real_isolation(const J &c) {
    P p = poly(c.at("p")); need(!p.empty(), "zero polynomial"); const J &roots = c.at("roots"); need(roots.t == J::ARR, "roots");
    if (deg(p) == 0) { need(roots.a.empty(), "constant has roots"); return "real_isolation 0"; }
    vector<P> T = sturm(c.at("chain"), p); Q B = finite(c.at("bound")); need(B > 0, "bound must be positive");
    int n = deg(p); Q lhs = abs(p[n]), rhs = 0, pw = 1;
    for (int i = 0; i < n; ++i) { rhs += abs(p[i]) * pw; pw *= B; } lhs *= pw; need(lhs > rhs, "root bound");
    need(V(T, at(-B)) - V(T, at(B)) == (int)roots.a.size(), "root total");
    bool first = true; Q plo, phi;
    for (auto &r : roots.a) {
        need(r.t == J::ARR && r.a.size() == 2, "root pair"); Q lo = finite(r.a[0]), hi = finite(r.a[1]);
        need(-B <= lo && lo <= hi && hi <= B && (lo < hi || (-B < lo && lo < B)), "range");
        if (lo == hi) need(sign(T[0], at(lo)) == 0, "exact root"); else need(sign(T[0], at(lo)) * sign(T[0], at(hi)) < 0, "sign change");
        if (!first) need(phi < lo || (phi == lo && (plo < phi || lo < hi)), "disjoint");
        first = false; plo = lo; phi = hi;
    }
    return "real_isolation " + std::to_string(roots.a.size());
}
static string k_real_enclosure(const J &c) {
    P p = poly(c.at("p")); need(deg(p) >= 1, "nonconstant polynomial"); vector<P> T = sturm(c.at("chain"), p);
    const J &g = c.at("given"), &e = c.at("enclosure"); need(g.t == J::ARR && g.a.size() == 2 && e.t == J::ARR && e.a.size() == 2, "intervals");
    Q g0 = finite(g.a[0]), g1 = finite(g.a[1]), lo = finite(e.a[0]), hi = finite(e.a[1]);
    need(g0 <= g1 && closed(T, at(g0), at(g1)) == 1, "given interval"); need(g0 <= lo && lo <= hi && hi <= g1, "enclosure inside given");
    if (lo == hi) need(sign(T[0], at(lo)) == 0, "exact root"); else need(sign(T[0], at(lo)) * sign(T[0], at(hi)) < 0, "sign change");
    return "real_enclosure";
}
static string k_unit_circle(const J &c) {
    P p = poly(c.at("p")); need(!p.empty(), "zero polynomial"); int n = deg(p);
    long k = integer(c.at("k")).get_si(); need(k >= 0 && k <= n, "k range");
    for (long i = 0; i < k; ++i) need(p[i] == 0, "low zeros"); need(p[k] != 0, "p_k nonzero");
    P p1(p.begin() + k, p.end());
    Z inside = k, on = 0;
    if (deg(p1) >= 1) {
        vector<P> S = chain(c.at("gcd_chain"), p1, rev(p1));
        P g = poly(c.at("g")), r = poly(c.at("r"));
        need(prop(g, S.back()) && prop(mul(g, r), p1), "gcd split");
        P cur = g; const J &peeled = c.at("peeled"); need(peeled.t == J::ARR, "peeled");
        for (auto &z : peeled.a) { Z zz = integer(z); need(zz == 1 || zz == -1, "peel value"); P qq, rr; divmod(cur, P{Q(-zz), Q(1)}, qq, rr); need(rr.empty(), "peel remainder"); cur = qq; }
        P gp = poly(c.at("gp")); need(prop(cur, gp) && eq(gp, rev(gp)) && deg(gp) % 2 == 0, "gp palindromic");
        on += (long)peeled.a.size(); int m = deg(gp) / 2;
        if (m >= 1) {
            vector<P> D = {P{Q(2)}, P{Q(0), Q(1)}};
            for (int j = 1; j < m; ++j) D.push_back(add(mul(P{Q(0), Q(1)}, D[j]), scale(D[j - 1], Q(-1))));
            P h = P{gp[m]}; h = trim(h); for (int j = 1; j <= m; ++j) h = add(h, scale(D[j], gp[m + j]));
            need(prop(h, poly(c.at("h"))), "trace polynomial");
            Pt lo, hi; lo.v = -2; hi.v = 2; int cc = 0;
            for (auto &T : tower(c.at("h_tower"), h, true)) cc += closed(T, lo, hi);
            on += 2 * cc; inside += m - cc;
        }
        if (deg(r) >= 1) {
            int dr = deg(r); P R;
            for (int kk = 0; kk <= dr; ++kk) { P t{Q(1)}; for (int i = 0; i < kk; ++i) t = mul(t, P{Q(1), Q(1)}); for (int i = 0; i < dr - kk; ++i) t = mul(t, P{Q(1), Q(-1)}); R = add(R, scale(t, r[kk])); }
            need(deg(R) == dr, "cayley degree");
            const J &cay = c.at("cayley"); long pad = cay.at("pad").t == J::BOOL ? cay.at("pad").b : integer(cay.at("pad")).get_si();
            need(pad == dr % 2, "cayley pad"); if (pad) R = mul(R, P{Q(1), Q(1)});
            P A(R.size()), B(R.size());
            for (size_t j = 0; j < R.size(); ++j) { if (j % 2 == 0) A[j] = (j % 4 == 0) ? R[j] : Q(-R[j]); else B[j] = (j % 4 == 1) ? R[j] : Q(-R[j]); }
            vector<P> S2 = chain(cay.at("chain"), trim(A), trim(B)); need(deg(S2.back()) == 0, "cayley chain end");
            Pt ninf, pinf; ninf.inf = -1; pinf.inf = 1; int ind = V(S2, ninf) - V(S2, pinf); int dR = deg(R);
            need((dR - ind) % 2 == 0, "cayley parity"); inside += (dR - ind) / 2 - pad;
        }
    }
    Z outside = Z(n) - inside - on; need(outside >= 0, "negative outside");
    const J &cn = c.at("counts");
    need(integer(cn.at("inside")) == inside && integer(cn.at("on")) == on && integer(cn.at("outside")) == outside, "counts");
    return "unit_circle inside=" + inside.get_str() + " on=" + on.get_str() + " outside=" + outside.get_str();
}

#ifndef CHECK_NO_MAIN
int main() {
    std::stringstream buf; buf << std::cin.rdbuf(); string text = buf.str();
    try {
        Parser ps(text); J c = ps.val(); ps.ws(); need(ps.p == text.size(), "trailing data");
        need(c.at("format").t == J::STR && c.at("format").s == "quod-exactcore/1", "format");
        need(c.at("kind").t == J::STR, "kind"); const string kind = c.at("kind").s; string out;
        if (kind == "squarefree") out = k_squarefree(c);
        else if (kind == "real_count") out = k_real_count(c);
        else if (kind == "unit_circle") out = k_unit_circle(c);
        else if (kind == "real_isolation") out = k_real_isolation(c);
        else if (kind == "real_enclosure") out = k_real_enclosure(c);
        else throw Unsupported(kind);
        std::cout << "ACCEPT " << out << "\n"; return 0;
    } catch (const Reject &e) { std::cout << "REJECT " << e.what() << "\n"; return 1; }
    catch (const Unsupported &e) { std::cout << "UNSUPPORTED " << e.what() << "\n"; return 2; }
    catch (const std::exception &e) { std::cout << "INCONCLUSIVE " << e.what() << "\n"; return 2; }
}
#endif
