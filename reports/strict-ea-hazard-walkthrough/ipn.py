"""Exact large-sample limit of the dummy-logit beta for groups of n rows (n1 EA, n0 non-EA), via the expected profile score."""
import numpy as np
from scipy.optimize import brentq
from scipy.stats import binom
L = lambda x: 1/(1+np.exp(-x))
def ghat(b, n1, n0, a, c):
    m = a + c
    f = lambda g: n1*L(g+b) + n0*L(g) - m
    return brentq(f, -60, 60)
def plim(beta0, n1, n0, gam, w):
    def es(b):
        s = 0.0
        for g, wg in zip(gam, w):
            for a in range(n1+1):
                for c in range(n0+1):
                    m = a + c
                    if m == 0 or m == n1+n0: continue
                    p = binom.pmf(a, n1, L(g+beta0)) * binom.pmf(c, n0, L(g))
                    s += wg * p * (a - n1*L(ghat(b, n1, n0, a, c)+b))
        return s
    return brentq(es, -0.01, 6*beta0+3)
x, wq = np.polynomial.hermite_e.hermegauss(30); wq = wq/wq.sum()
beta0 = np.log(2.5)
for mu, sd in [(-1.0, 1.5), (-2.0, 0.5), (0.0, 0.0)]:
    gam = mu + sd*x if sd else np.array([mu]); w = wq if sd else np.array([1.0])
    print(f"gamma ~ N({mu},{sd})")
    for n1, n0 in [(1,1),(1,2),(2,2),(1,3),(2,4),(3,3),(4,4),(1,7),(5,5),(10,10)]:
        b = plim(beta0, n1, n0, gam, w)
        print(f"  n={n1+n0:2d} (EA {n1}, non {n0}): plim beta/beta0 = {b/beta0:.3f}  OR {np.exp(b):.2f}   n/(n-1)={ (n1+n0)/(n1+n0-1):.3f}")
