// Limpiar la voz después de cantar. En vivo el anti-eco va adivinando y con alguien cantando encima le queda música;
// acá se ve la canción entera: se busca el filtro que mejor explica lo que el parlante metió en el micrófono, con más
// peso donde nadie canta, primero para todo el tema y después ventana por ventana (el celular se mueve).
#pragma once
#include "hilos.hpp"
#include "dsp/fft.h"
#include <cmath>
#include <complex>
#include <cstdint>
#include <functional>
#include <memory>
#include <vector>

namespace limpia {
constexpr int FS = 48000, L = 8192, M = 2 * L, N = 9 << 16, W = FS * 12, H = W / 2, PASO = FS / 100;
using cd = std::complex<double>;
using Vd = std::vector<double>;
using Vc = std::vector<cd>;

struct Fft {                                                 // real, con el medio espectro completo (n/2+1)
    int n;
    signalsmith::fft::RealFFT<double> f;
    explicit Fft(int n) : n(n), f(n) {}
    void va(const double *x, cd *o) { f.fft(x, o); o[n / 2] = o[0].imag(); o[0] = o[0].real(); }
    void vuelve(cd *x, double *o) { x[0] = {x[0].real(), x[n / 2].real()}; f.ifft(x, o); for (int i = 0; i < n; i++) o[i] /= n; }
};
struct Corr {                                                // todo lo que hace falta saber de una ventana
    std::vector<float> a[2][2], p[2];                        // parecido entre canales (retardos -L..L, circular) y con el micrófono
    double e = 0;
    bool hay = false;
};
struct Filtro { Vd h[2]; };

struct Toma {
    int64_t n;
    std::function<void(int64_t, int, double *)> mic, ref[2]; // (desde, cuántas, destino); fuera de rango, cero
};

inline Corr mide(Fft &f, const Toma &t, int64_t a, const std::vector<float> &peso, const std::vector<float> &blanco, int64_t D) {
    Corr c;
    Vd w(W), x(N);
    double sw = 0;
    for (int i = 0; i < W; i++) {
        const int64_t q = a + i;
        double s = sin(M_PI * (i + .5) / W), z = 1;
        if (q < 0 || q >= t.n) { w[i] = 0; continue; }
        if (!peso.empty()) { double u = (double)q / PASO; size_t k = std::min((size_t)u, peso.size() - 2); u = std::min(1.0, u - k); z = peso[k] * (1 - u) + peso[k + 1] * u; }
        w[i] = (s + .05) * z; sw += w[i];
    }
    if (sw <= 0) return c;
    Vc X(N / 2 + 1), R[2] = {Vc(N / 2 + 1), Vc(N / 2 + 1)}, S(N / 2 + 1);
    auto trae = [&](const std::function<void(int64_t, int, double *)> &q, int64_t d, Vc &o) {
        std::fill(x.begin(), x.end(), 0); q(a - d, W, x.data());
        double e = 0;
        for (int i = 0; i < W; i++) { x[i] *= w[i]; e += x[i] * x[i]; }
        f.va(x.data(), o.data());
        return e;
    };
    c.e = trae(t.mic, 0, X);
    if (trae(t.ref[0], D, R[0]) + trae(t.ref[1], D, R[1]) < 1e-3 || c.e < 1e-6) return c;
    c.hay = true;
    auto cruza = [&](const Vc &p, const Vc &q) {
        const float *b = blanco.empty() ? nullptr : blanco.data();
        const double u = b ? (double)(blanco.size() - 1) / (N / 2) : 0;
        for (int k = 0; k <= N / 2; k++) S[k] = p[k] * std::conj(q[k]) * (b ? (double)b[(int)(k * u + .5)] : 1.0);
        f.vuelve(S.data(), x.data());
    };
    for (int i = 0; i < 2; i++) for (int j = 0; j <= i; j++) {   // retardo k: suma de rj(t+k) ri(t)
        cruza(R[j], R[i]);
        auto &q = c.a[i][j]; q.resize(M);
        for (int k = 0; k < L; k++) q[k] = (float)x[k];
        q[L] = 0;
        for (int k = 1; k < L; k++) q[M - k] = (float)x[N - k];
        if (i != j) { auto &z = c.a[j][i]; z.resize(M); for (int k = 0; k < M; k++) z[k] = q[(M - k) % M]; }
    }
    for (int i = 0; i < 2; i++) { cruza(X, R[i]); c.p[i].assign(x.begin(), x.begin() + L); }
    return c;
}

// Gradiente conjugado; con «de», busca cerca de ese filtro. Devuelve cuánta energía explica
inline Filtro resuelve(const Corr &c, double atadura, int vueltas, const Filtro *de = nullptr) {
    Fft f(M);
    Vc A[2][2], Z[2] = {Vc(L + 1), Vc(L + 1)}, P[2] = {Vc(L + 1), Vc(L + 1)};
    Vd t(M);
    for (int i = 0; i < 2; i++) for (int j = 0; j < 2; j++) { A[i][j].resize(L + 1); t.assign(c.a[i][j].begin(), c.a[i][j].end()); f.va(t.data(), A[i][j].data()); }
    const double lam = atadura * .5 * (c.a[0][0][0] + c.a[1][1][0]) + 1e-12;
    auto pasa = [&](const Vd *h, Vd *o, double l) {
        for (int i = 0; i < 2; i++) { std::fill(t.begin(), t.end(), 0); std::copy(h[i].begin(), h[i].end(), t.begin()); f.va(t.data(), Z[i].data()); }
        for (int i = 0; i < 2; i++) {
            for (int k = 0; k <= L; k++) P[i][k] = A[i][0][k] * Z[0][k] + A[i][1][k] * Z[1][k];
            f.vuelve(P[i].data(), t.data());
            for (int k = 0; k < L; k++) o[i][k] = t[k] + l * h[i][k];
        }
    };
    auto pre = [&](const Vd *g, Vd *o) {
        for (int i = 0; i < 2; i++) {
            std::fill(t.begin(), t.end(), 0); std::copy(g[i].begin(), g[i].end(), t.begin()); f.va(t.data(), Z[i].data());
            for (int k = 0; k <= L; k++) Z[i][k] /= std::abs(A[i][i][k]) + lam;
            f.vuelve(Z[i].data(), t.data());
            std::copy(t.begin(), t.begin() + L, o[i].begin());
        }
    };
    auto por = [](const Vd *a, const Vd *b) { double s = 0; for (int i = 0; i < 2; i++) for (int k = 0; k < L; k++) s += a[i][k] * b[i][k]; return s; };
    Vd h[2] = {Vd(L), Vd(L)}, g[2] = {Vd(L), Vd(L)}, z[2] = {Vd(L), Vd(L)}, d[2], q[2] = {Vd(L), Vd(L)};
    if (de) pasa(de->h, q, 0);
    for (int i = 0; i < 2; i++) for (int k = 0; k < L; k++) g[i][k] = c.p[i][k] - q[i][k];
    pre(g, z);
    d[0] = z[0]; d[1] = z[1];
    double gz = por(g, z);
    const double g0 = gz;
    for (int v = 0; v < vueltas && gz > g0 * 1e-9 && gz > 0; v++) {
        pasa(d, q, lam);
        const double dq = por(d, q);
        if (dq <= 0) break;
        const double a = gz / dq;
        for (int i = 0; i < 2; i++) for (int k = 0; k < L; k++) { h[i][k] += a * d[i][k]; g[i][k] -= a * q[i][k]; }
        pre(g, z);
        const double y = por(g, z), b = y / gz;
        gz = y;
        for (int i = 0; i < 2; i++) for (int k = 0; k < L; k++) d[i][k] = z[i][k] + b * d[i][k];
    }
    Filtro o;
    for (int i = 0; i < 2; i++) { o.h[i] = h[i]; if (de) for (int k = 0; k < L; k++) o.h[i][k] += de->h[i][k]; }
    return o;
}
inline double explica(const Corr &c, const Filtro &h) {      // energía que queda, sin la constante
    Fft f(M);
    Vd t(M);
    Vc Z[2] = {Vc(L + 1), Vc(L + 1)}, A(L + 1), S(L + 1);
    double s = 0;
    for (int i = 0; i < 2; i++) { std::fill(t.begin(), t.end(), 0); std::copy(h.h[i].begin(), h.h[i].end(), t.begin()); f.va(t.data(), Z[i].data()); }
    for (int i = 0; i < 2; i++) {
        std::fill(S.begin(), S.end(), 0);
        for (int j = 0; j < 2; j++) { t.assign(c.a[i][j].begin(), c.a[i][j].end()); f.va(t.data(), A.data()); for (int k = 0; k <= L; k++) S[k] += A[k] * Z[j][k]; }
        f.vuelve(S.data(), t.data());
        for (int k = 0; k < L; k++) s += h.h[i][k] * (t[k] - 2 * c.p[i][k]);
    }
    return s;
}

// lo que el parlante metió en el micrófono según el filtro, en [a, a+m)
inline void predice(Fft &f, const Toma &t, const Filtro &h, int64_t D, int64_t a, int m, double *o) {
    Vd x(N);
    Vc X(N / 2 + 1), Hf(N / 2 + 1), S(N / 2 + 1);
    for (int i = 0; i < 2; i++) {
        std::fill(x.begin(), x.end(), 0);
        t.ref[i](a - L - D, m + L, x.data());
        f.va(x.data(), X.data());
        std::fill(x.begin(), x.end(), 0);
        std::copy(h.h[i].begin(), h.h[i].end(), x.begin());
        f.va(x.data(), Hf.data());
        for (int k = 0; k <= N / 2; k++) S[k] += X[k] * Hf[k];
    }
    f.vuelve(S.data(), x.data());
    std::copy(x.begin() + L, x.begin() + L + m, o);
}

inline int64_t retardo(const Toma &t, int64_t cerca, int hilos) {      // dónde aparece la música en el micrófono
    const int V = 8;
    std::vector<Vc> S(V);
    reparte(V, [&](int v) {
        Fft f(N);
        Vd x(N), w(W);
        const int64_t a = std::max<int64_t>(0, (t.n - W) * v / (V - 1));
        Vc X(N / 2 + 1), R(N / 2 + 1);
        for (int i = 0; i < W; i++) w[i] = .5 - .5 * cos(2 * M_PI * i / W);
        t.ref[0](a, W, x.data());
        Vd y(W); t.ref[1](a, W, y.data());
        for (int i = 0; i < W; i++) x[i] = (x[i] + y[i]) * w[i];
        f.va(x.data(), R.data());
        std::fill(x.begin(), x.end(), 0);
        t.mic(a, W, x.data());
        for (int i = 0; i < W; i++) x[i] *= w[i];
        f.va(x.data(), X.data());
        S[v].resize(N / 2 + 1);
        for (int k = 0; k <= N / 2; k++) { double hz = (double)k * FS / N; cd z = X[k] * std::conj(R[k]); S[v][k] = hz < 200 || hz > 10000 ? 0 : z / (std::abs(z) + 1e-12); }
    }, hilos);
    for (int v = 1; v < V; v++) for (int k = 0; k <= N / 2; k++) S[0][k] += S[v][k];
    Fft f(N);
    Vd x(N);
    f.vuelve(S[0].data(), x.data());
    int b = 0;
    double m = 0, s = 0;
    for (int i = 0; i < FS; i++) { s += x[i] * x[i]; if (fabs(x[i]) > m) { m = fabs(x[i]); b = i; } }
    return m > 8 * sqrt(s / FS) ? b : cerca;
}

// Devuelve la voz sola
inline std::vector<float> voz(const Toma &t, int64_t cerca, int hilos) {
    const int64_t n = t.n, D = std::max<int64_t>(0, retardo(t, cerca, hilos) - 600);
    const int nv = (int)((n + H - 1) / H) + 1;               // ventanas que empiezan en -H, 0, H...
    std::vector<float> e(n), peso, blanco;
    std::vector<Corr> c(nv);
    auto suma = [&] {
        Corr g;
        for (auto &q : c) if (q.hay) {
            if (!g.hay) { g = q; continue; }
            for (int i = 0; i < 2; i++) { for (int j = 0; j < 2; j++) for (int k = 0; k < M; k++) g.a[i][j][k] += q.a[i][j][k]; for (int k = 0; k < L; k++) g.p[i][k] += q.p[i][k]; }
        }
        return g;
    };
    auto medir = [&](int salto) {
        reparte(nv, [&](int v) { c[v] = Corr(); if (v % salto) return; Fft f(N); c[v] = mide(f, t, (int64_t)(v - 1) * H, peso, blanco, D); }, hilos);
    };
    medir(2);
    Corr g = suma();
    if (!g.hay) { Vd z(FS); for (int64_t a = 0; a < n; a += FS) { int m = (int)std::min<int64_t>(FS, n - a); t.mic(a, m, z.data()); for (int i = 0; i < m; i++) e[a + i] = (float)z[i]; } return e; }
    Filtro todo = resuelve(g, 1e-4, 30);
    // con la primera limpieza se sabe cuándo hay voz y de qué color es
    std::vector<double> po((size_t)(n / PASO) + 2);
    std::vector<Vd> esp(nv);
    reparte(nv, [&](int v) {
        const int64_t a = (int64_t)v * H;
        const int m = (int)std::min<int64_t>(H, n - a);
        if (m <= 0) return;
        Fft f(N), q(2048);
        Vd y(m), x(m), s(2048);
        Vc S(1025);
        predice(f, t, todo, D, a, m, y.data());
        t.mic(a, m, x.data());
        for (int i = 0; i < m; i++) { e[a + i] = (float)(x[i] - y[i]); po[(a + i) / PASO] += e[a + i] * e[a + i]; }
        esp[v].assign(1025, 0);
        for (int i = 0; i + 2048 <= m; i += 2048) {
            for (int k = 0; k < 2048; k++) s[k] = e[a + i + k] * (.5 - .5 * cos(2 * M_PI * k / 2048));
            q.va(s.data(), S.data());
            double z = 0;
            for (auto &u : S) z += std::norm(u);
            for (int k = 0; k <= 1024; k++) esp[v][k] += std::norm(S[k]) / (z + 1e-3);
        }
    }, hilos);
    {
        const int np = (int)po.size(), r = 15;               // 300 ms
        std::vector<double> s(np), o;
        double z = 0;
        for (int i = 0; i < std::min(r, np); i++) z += po[i];
        for (int i = 0; i < np; i++) { if (i + r < np) z += po[i + r]; if (i - r - 1 >= 0) z -= po[i - r - 1]; s[i] = std::max(0.0, z); }
        o = s;
        std::nth_element(o.begin(), o.begin() + np / 2, o.end());
        const double p = o[np / 2] * 1e-3 + 1e-9;
        double mx = 0;
        peso.resize(np);
        for (int i = 0; i < np; i++) mx = std::max(mx, (double)(peso[i] = (float)(1 / sqrt(s[i] + p))));
        for (auto &q : peso) q /= (float)mx;
        Vd b(1025);
        for (auto &v : esp) for (size_t k = 0; k < v.size(); k++) b[k] += v[k];
        const double m = *std::max_element(b.begin(), b.end());
        blanco.resize(1025);
        for (int k = 0; k <= 1024; k++) { double u = 0; for (int d = -4; d <= 4; d++) u += b[std::min(1024, std::max(0, k + d))]; blanco[k] = (float)(m / (u / 9 + m * 1e-6)); }
        const float bm = *std::max_element(blanco.begin(), blanco.end());
        for (auto &q : blanco) q /= bm;
    }
    medir(1);
    g = suma();
    todo = resuelve(g, 1e-4, 40);
    // cada ventana corrige el filtro general; si ahí es otra cosa (cambió el retardo), se busca de nuevo
    // (las pares no se pisan entre sí: primero unas y después las otras, así alcanza con una sola copia del tema)
    std::fill(e.begin(), e.end(), 0.f);
    for (int par = 0; par < 2; par++) reparte((nv + 1 - par) / 2, [&](int u) {
        const int v = 2 * u + par;
        const int64_t a = (int64_t)(v - 1) * H, i0 = std::max<int64_t>(0, a), i1 = std::min(n, a + W);
        if (i1 <= i0) return;
        Filtro h = todo;
        if (c[v].hay && i1 - i0 >= FS * 3) {
            h = resuelve(c[v], 1e-2, 30, &todo);
            Filtro s = resuelve(c[v], 1e-3, 30);
            // cuánto sube lo explicado
            if (-explica(c[v], s) > -explica(c[v], h) * 1.5) h = s;
        }
        c[v] = Corr();
        Fft f(N);
        const int m = (int)(i1 - i0);
        Vd y(m), x(m);
        predice(f, t, h, D, i0, m, y.data());
        t.mic(i0, m, x.data());
        for (int i = 0; i < m; i++) { double s = sin(M_PI * (i0 + i - a + .5) / W); e[i0 + i] += (float)((x[i] - y[i]) * s * s); }
    }, hilos);
    return e;
}

// Lo que el filtro no puede explicar (el parlante distorsiona) y el ruido: se baja donde no asoma la voz
inline void repasa(std::vector<float> &x, const Toma &t, double fuerza, int hilos) {
    constexpr int F = 2048, S = 512, K = F / 2 + 1, T = 32, C = 4;
    const int64_t n = (int64_t)x.size();
    const int nt = (int)((n + F) / S);
    if (nt < 40 * C) return;
    float ven[F];
    for (int i = 0; i < F; i++) ven[i] = (float)sqrt(.5 - .5 * cos(2 * M_PI * i / F));
    struct Tramo {                                           // espectro de la voz y potencia de lo que se restó, trama por trama
        Fft f{F}; Vd a = Vd(F), b = Vd(F); Vc A = Vc(K), B = Vc(K); std::vector<float> y = std::vector<float>(K); float tot = 0;
    };
    auto lee = [&](Tramo &z, int j) {                        // el eco sigue un poco: máximo con caída
        const int64_t q0 = (int64_t)j * S - F + S;
        std::fill(z.b.begin(), z.b.end(), 0);
        t.mic(q0, F, z.b.data());
        for (int i = 0; i < F; i++) { int64_t q = q0 + i; double v = q >= 0 && q < n ? x[q] : 0; z.a[i] = v * ven[i]; z.b[i] = (z.b[i] - v) * ven[i]; }
        z.f.va(z.a.data(), z.A.data()); z.f.va(z.b.data(), z.B.data());
        double s = 0;
        for (int k = 0; k < K; k++) { z.y[k] = std::max((float)std::norm(z.B[k]), .7f * z.y[k]); s += z.y[k]; }
        z.tot = (float)s;
    };
    const int nm = nt / C;
    std::vector<float> E((size_t)nm * K), Y((size_t)nm * K), tot(nm), q1(K), q2(K), q3(K);
    auto corte = [&](int h, int m) { return (int)((int64_t)m * h / T); };
    reparte(T, [&](int h) {
        Tramo z;
        for (int g = corte(h, nm); g < corte(h + 1, nm); g++) {
            for (int j = std::max(0, g * C - 3); j <= g * C; j++) lee(z, j);
            for (int k = 0; k < K; k++) { E[(size_t)g * K + k] = (float)std::norm(z.A[k]); Y[(size_t)g * K + k] = z.y[k]; }
            tot[g] = z.tot;
        }
    }, hilos);
    reparte(K, [&](int k) {                                  // proporción que queda, medida donde solo hay música (los valores bajos)
        std::vector<float> a, b, c;
        for (int j = 0; j < nm; j++) {
            float e = 0, y = 0; int m = 0;
            for (int d = -1; d <= 1; d++) if (k + d >= 0 && k + d < K) { e += E[(size_t)j * K + k + d]; y += Y[(size_t)j * K + k + d]; m++; }
            c.push_back(e / m);
            if (tot[j] > 1e-4) { a.push_back(e / (y + 1e-9f)); b.push_back(e / tot[j]); }
        }
        auto bajo = [](std::vector<float> &v, double p) { if (v.size() < 20) return 0.f; auto i = v.begin() + (size_t)(v.size() * p); std::nth_element(v.begin(), i, v.end()); return *i; };
        q1[k] = std::min(.05f, 1.2f * bajo(a, .2)); q2[k] = std::min(1e-3f, .7f * bajo(b, .2)); q3[k] = 2 * bajo(c, .08);
    }, hilos);
    E = {}; Y = {};
    std::vector<std::vector<float>> p(T);
    const float piso = (float)pow(10, -24 * fuerza / 20);
    reparte(T, [&](int h) {
        const int j0 = corte(h, nt), j1 = corte(h + 1, nt);
        if (j1 <= j0) return;
        p[h].assign((size_t)(j1 - j0) * S + F, 0);
        Tramo r;
        std::vector<float> an(K), z(K);
        for (int j = std::max(0, j0 - 8); j < j1; j++) {
            lee(r, j);
            for (int k = 0; k < K; k++) {
                const float po = (float)std::norm(r.A[k]) / (std::max(q1[k] * r.y[k], q2[k] * r.tot) + q3[k] + 1e-9f);
                const float pr = .92f * an[k] + .08f * std::max(0.f, po - 1), w = pr / (1 + pr);   // lo que ya venía sonando pesa: sin tonitos sueltos
                z[k] = std::max(piso, w); an[k] = z[k] * z[k] * po;
            }
            if (j < j0) continue;
            for (int k = 0; k < K; k++) { float s = 0; int m = 0; for (int d = -1; d <= 1; d++) if (k + d >= 0 && k + d < K) { s += z[k + d]; m++; } r.B[k] = r.A[k] * (double)(s / m); }
            r.f.vuelve(r.B.data(), r.a.data());
            for (int i = 0; i < F; i++) p[h][(size_t)(j - j0) * S + i] += (float)(r.a[i] * ven[i] * .5);
        }
    }, hilos);
    std::fill(x.begin(), x.end(), 0.f);
    for (int h = 0; h < T; h++) {
        const int64_t b = (int64_t)corte(h, nt) * S - F + S;
        for (size_t i = 0; i < p[h].size(); i++) { int64_t q = b + (int64_t)i; if (q >= 0 && q < n) x[q] += p[h][i]; }
        p[h] = {};
    }
}
}
