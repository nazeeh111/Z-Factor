# How much rate variation does thermal reversal require?

A five-level chain can relax faster from the hotter preparation even when every three-level test rules against it. The [earlier family](../thermal-limits/README.md) extends this observation to any number of levels, at the cost of rates growing like powers of two. Is exponential variation intrinsic to the problem?

**Yes, if each triplet must clear a fixed positive margin. The base two is avoidable.** For a margin of 0.001 the sharp exponential base is $1500/1499$, about 1.000667. The bound concerns the ratio of the largest to the smallest nonzero transition rate. Multiplying all rates by one constant cannot change it.

This is a follow-up mathematical result. It concerns a reversible Markov model with **all** rates positive between distinct levels, a specified rate test and a late-time amplitude. It makes no assertion about measured materials, finite-time crossings or priority.

## Statement

Use the [original-rate convention](../thermal-limits/question.md) for every $i<j<k$ on $n\ge3$ distinct levels. Write $1=q_1>\dots>q_n>0$ for the bath weights. The rates into level $i$ are $a_{ij}=q_i d_{ij}$ for $i\ne j$, with $d_{ij}=d_{ji}>0$. Define

$$
D=\frac{\max_{i\ne j} a_{ij}}{\min_{i\ne j} a_{ij}},\qquad
B=\frac{1}{1-2m/3}.
$$

1. If the applicable residual of every triplet, divided by the maximum of its three downward rates, is at least $0<m\le1/2$, then **$D>B^{n-2}/(1+2m)$**. Reversal is unnecessary for this lower bound.
2. Fix $0<m\le0.00119$. For **every** $n\ge5$ there are examples satisfying the margin with gain $G>0.014$ at inverse-temperature ratios $h=0.10$ and $c=0.15$, and $D=O_m(n^{20/3} B^n)$. Thus for the infimum $D_n$ over those reversing examples, $\lim_{n\to\infty}D_n^{1/n}=B$. We make no claim that the polynomial factor is necessary or that the finite-size minimum is attained.

Strict signs alone are a different regime. The argument does not give a uniform exponential cost when the allowed margin tends to zero.

## Lower bound by comparing adjacent rates

Fix the top level $k=n$ and any $i<j<k$. Put $a=a_{ij}$, $b=a_{ik}$, $d=a_{jk}$, $z=q_j/q_i$, $t=q_k/q_j$ and $r=d_{jk}/d_{ik}=d/(zb)$. The low residual is $d-zb$. On the high branch $a\le(b+d)/(1+z)$, so the high residual satisfies

$$
(1-z)a-b(1+zt/2)+d(1+t/2)
\le (d-zb) C,\qquad C=\frac{2}{1+z}+\frac t2.
$$

This upper bound also covers the low branch when its residual is positive, as $C>1$. It covers the switch, where the smaller residual applies. Hence $r>1$. Dividing by $\max(a,b,d)\ge\max(b,d)$ gives

$$
m\le (1-1/r)\min(1,zr)C. \tag{1}
$$

One might try to replace $C$ by $3/2$ everywhere. It can be larger. The correction below prevents a small local error from accumulating exponentially.

**Claim.** $r\ge B(1+2mzt)/(1+2mt)$.

It suffices to consider $r<B\le3/2$. By (1), $\min(1,zr)C>3/2$. At fixed $r,t$ that product increases up to $z=1/r$ and decreases afterwards. Its maximum is $2r/(1+r)+t/2\le6/5+t/2$, so $t>3/5$. In particular $C>3/2$ and $C-3/2\le1-z$. From (1), $r\ge C/(C-m)$. Therefore

$$
1-\frac rB
\le \frac{m(C-3/2)}{(3/2)(C-m)}
\le \frac{2m}3(1-z)
\le \frac{2mt}{1+2mt}(1-z).
$$

The last inequality uses $t>1/2$ and $m\le1/2$. This proves the claim.

Multiply it for $j=i+1$ and $i=1,\ldots,n-2$. The factors telescope since $zt=q_n/q_i$. The two rates $a_{n-1,n}$ and $a_{n,1}$ alone now give

$$
D\ge\frac{q_{n-1}}{q_n}\frac{d_{n-1,n}}{d_{1n}}
\ge \frac{q_{n-1}}{q_n}B^{n-2}
\frac{1+2m q_n/q_1}{1+2m q_n/q_{n-1}}
>\frac{B^{n-2}}{1+2m}.
$$

## Matching exponential rate with reversal

The [inverse construction](../thermal-limits/construction.md) has an important freedom. The slow observable is constant on all levels from four onwards. An edge joining two of those levels contributes zero to its eigenvector equation. We may change those conductances, provided the mode stays slow and all rate tests still pass.

Write $p=n-3\ge2$. Keep the first three twentieth roots $(1,0.999995,0.988)$ and the four parameters $(0.3767,0.00161,1.0013,1.006)$ of that construction. Narrow the upper cluster to

$$
q_{3+j}^{1/20}=(2/p)^{1/3}
\left(0.650-0.001\frac{j-1}{(p-1)^2}\right),\qquad 1\le j\le p.
$$

These roots remain distinct and in the original enclosing interval. Use the same formulas for $v$, the eigenvalue and the first three rows of conductances, evaluated with the new total $U=\sum_{i\ge4}q_i$. The [endpoint bounds](../thermal-limits/construction.md#uniform-margins) use only that interval, so all triples with middle index at most three still have margin above 0.00119, and $G>0.014$. In particular those bounds use $U<0.0004$, $\sum_{i\ge4}q_i^{2/20}\ge 2(0.649)^2$ and $\sum_{i\ge4}q_i^{3/20}\le 2(0.650)^3$.

Put

$$
u_p=\left(1-\frac1{650(p-1)}\right)^{20},
\qquad B_p=\left(1-\frac{m}{1+u_p/2}\right)^{-1},
\qquad d_{jk}=16 B_p^{j-4}/q_j \quad(4\le j<k).
$$

Every triple with $j\ge4$ has $a=b$. If $i\le3$, then $a\le1.006$ and $d\ge16$. Otherwise $a/d=B_p^{i-j}\le1/B_p$. In both cases $d>a$, so the high branch applies. The normalized high residual is

$$
(1+t/2)(1-za/d),\qquad t=q_k/q_j\ge u_p.
$$

For $i\le3$ it exceeds $1-1.006/16$. For $i\ge4$ it exceeds $(1+u_p/2)(1-1/B_p)=m$. The centered eigenvector is unchanged by the tail-edge modification. It is simple and slow by the [contrast argument](../thermal-limits/construction.md#the-model-and-the-sign-of-the-slow-mode) or the [variational separation](../thermal-limits/referee/REVIEW.md#independent-spectral-check), since every excited-state conductance remains at least one.

All rates are at least $0.01 q_n$, and none exceeds $16 B_p^{n-5}$. As $q_n\ge (2/p)^{20/3}(0.649)^{20}$ and $\log B_p=\log B+O_m(1/p)$, this proves the upper estimate. There is no fixed bound on the energy span in this construction.

## Scope and antecedents

[Avitan, Factor and Gelbwaser-Klimovsky](https://arxiv.org/html/2603.04567v1) introduced the rate conditions. [Gelbwaser-Klimovsky](https://arxiv.org/html/2609.09988v1) discusses physical limits on rates. Earlier four-level counterexamples include [Omega](https://the-omega-institute.github.io/trureturing-mdbook/Blueprint/D5/S3/StatisticalMechanics/MarkovMpembaTripletRefutation.html) and [Petkov](https://hexagonmath.org/pdf/2611.00660v1). The [five-level example and its extension](../thermal-limits/README.md) already give the gain and a positive uniform margin. The contribution here is the telescoping rate bound and a matching exponential rate within that family. The search for precedent was limited. This argument has not been peer reviewed.

## Reproduce the calculations

From a full checkout, use Python 3.11+ and its standard library.

```sh
python3 -IBS evaluation/frontiers/rate-range/verify.py
```

The [replay](verify.py) reconstructs the known and modified chains using a separate elimination of the generator equations. It checks the new family at five and nineteen levels, where the cube roots are rational. It tests the eigenvector equation at every level, separation from all competing modes and the applicable residual on each of 10 and 969 triples. The general statement rests on the argument above.

A fresh model review found a useful counterexample to the uncorrected local inequality. At $m=0.001$ take $a=d=1$, $z=0.9996666$, $t=0.99999$, $r=1.00066709$ and $b=1/(zr)$. The high branch applies and its normalized residual exceeds 0.001, but $r<B$. The replay checks both the failure and the corrected inequality exactly. The review shared the written premises. It was neither a formal proof nor external peer review.

For the different, finite question of how much lower the five-level ratio can be made, [replay the design search](../../../examples/thermal/README.md). That search tests **both** residuals on every triple. The asymptotic construction above only requires the applicable one.
