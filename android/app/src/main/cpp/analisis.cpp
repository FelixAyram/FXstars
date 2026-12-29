// Preparación de una canción: lo pesado de app/analysis.py, app/sincro.py y app/calibrar.py, repartido entre los núcleos del celular.
// Tiene que dar lo mismo que la versión en Python: lo verifica android/pruebas/comparar.py.
#include "dsp/fft.h"
#include "hilos.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif

using cf = std::complex<float>;
static const double PI = 3.14159265358979323846;
API void k_saliencia(const double *mag, int nf, int nb, double hz, double *out);

static std::vector<float> hann(int n) {
    std::vector<float> w(n);
    for (int i = 0; i < n; i++) w[i] = (float)(.5 - .5 * cos(2 * PI * i / (n - 1)));
    return w;
}
struct Fft {                                                             // espectro real, con la frecuencia más alta aparte
    signalsmith::fft::RealFFT<float> f;
    int n;
    std::vector<cf> o;
    std::vector<float> t;
    Fft(int n) : f(n), n(n), o(n / 2 + 1), t(n) {}
    void va() { f.fft(t.data(), o.data()); o[n / 2] = {o[0].imag(), 0}; o[0] = {o[0].real(), 0}; }
    void vuelve() { o[0] = {o[0].real(), o[n / 2].real()}; f.ifft(o.data(), t.data()); }      // sin dividir por n
};
static inline float modulo(cf z) { return sqrtf(z.real() * z.real() + z.imag() * z.imag()); }
static inline float centro(cf l, cf r) {
    float x = l.real() - r.real(), y = l.imag() - r.imag();
    return std::max(0.f, std::min(1.f, 1 - 1.6f * (x * x + y * y) / (std::norm(l) + std::norm(r) + 1e-12f)));
}
static inline float medio5(float a, float b, float c, float d, float e) {
    auto p = [](float &x, float &y) { float m = std::min(x, y); y = std::max(x, y); x = m; };
    p(a, b); p(d, e); p(a, d); p(b, e); p(b, c); p(c, d); p(b, c);
    return c;
}

// melody(): espectro, fondo, limpieza y suma de armónicos. S: nf*240, vocal: nf, BA: nf*(neb-1)
API void k_melodia(const float *x, int64_t n, const uint8_t *mask, int pen, const int *EB, int neb, float *S, float *vocal, float *BA) {
    const int N = 2048, HOP = 320, K1 = 640, HT = 4, HF = 8, NX = 228, NPP = 240, BL = 240;
    const int nf = (int)std::max<int64_t>(1, n / HOP);
    const float hz = 16000.f / N;
    std::vector<float> M((size_t)nf * K1), BG((size_t)nf * K1), X((size_t)nf * NX);
    auto win = hann(N);
    std::vector<int> eb;
    for (int i = 0; i < 40; i += 4) eb.push_back(i);
    for (int i = 40; i < 120; i += 8) eb.push_back(i);
    for (int i = 120; i < 320; i += 20) eb.push_back(i);
    for (int i = 320; i < 640; i += 40) eb.push_back(i);
    const int ne = (int)eb.size();
    eb.push_back(K1);
    std::vector<float> P((size_t)nf * 2 * ne);
    const int T = (nf + 99) / 100;
    std::vector<double> mu(T * 2);
    reparte(T, [&](int b) {
        Fft f(N);
        std::vector<cf> L(N / 2 + 1);
        std::vector<float> c(K1), s(K1);
        for (int k = b * 100; k < std::min(nf, b * 100 + 100); k++) {
            for (int q = 0; q < 2; q++) {
                int64_t a = (int64_t)k * HOP - N / 2;
                for (int i = 0; i < N; i++) f.t[i] = a + i >= 0 && a + i < n ? x[(a + i) * 2 + q] * win[i] : 0;
                f.va();
                if (!q) L = f.o;
            }
            float *m = &M[(size_t)k * K1];
            for (int i = 0; i < K1; i++) {
                c[i] = modulo(L[i] + f.o[i]) * .5f;
                m[i] = c[i] * centro(L[i], f.o[i]);
                s[i] = modulo(L[i] - f.o[i]);
                if (i * hz >= 180) c[i] = 0;
            }
            float *p = &P[(size_t)k * 2 * ne];
            for (int q = 0; q < 2; q++) {
                const float *v = q ? c.data() : s.data();
                double t = 0;
                for (int i = 0; i < K1; i++) t += v[i];
                mu[b * 2 + q] += t;
                for (int e = 0; e < ne; e++) {
                    float u = 0;
                    for (int i = eb[e]; i < eb[e + 1]; i++) u += v[i];
                    p[q * ne + e] = u;
                }
            }
        }
    });
    if (nf > 500) {
        float g[2];                                                      // el nivel es el de todo el tema
        for (int q = 0; q < 2; q++) {
            double t = 0;
            for (int b = 0; b < T; b++) t += mu[b * 2 + q];
            g[q] = (float)(20 / (t / ((double)nf * K1) * 8 + 1e-9));
        }
        for (int k = 0; k < nf; k++) {
            float *p = &P[(size_t)k * 2 * ne], s = 0;
            for (int e = 0; e < 2 * ne; e++) s += p[e] = (e < ne ? 1 : 2) * log1pf(p[e] * g[e >= ne]);
            for (int e = 0; e < 2 * ne; e++) p[e] -= s / (2 * ne);
        }
        for (int k = 0; k < nf; k++) {
            float *q = &X[(size_t)k * NX], s = 0;
            const int j[3] = {-6, 0, 6};
            for (int r = 0; r < 3; r++) memcpy(q + r * 2 * ne, &P[(size_t)(((k - j[r]) % nf + nf) % nf) * 2 * ne], 2 * ne * sizeof(float));
            for (int e = 0; e < NX; e++) s += q[e] * q[e];
            s = 1 / (sqrtf(s) + 1e-9f);
            for (int e = 0; e < NX; e++) q[e] *= s;
        }
        reparte((nf + BL - 1) / BL, [&](int b) {
            const int KV = 21, a = b * BL, z = std::min(nf, a + BL);
            std::vector<float> C(nf), v((size_t)KV * K1);
            std::vector<int> ix(nf);
            for (int i = a; i < z; i += 3) {
                const float *u = &X[(size_t)i * NX];
                for (int j = 0; j < nf; j++) {
                    const float *w = &X[(size_t)j * NX];
                    float s = 0;
                    for (int e = 0; e < NX; e++) s += u[e] * w[e];
                    C[j] = s - (pen && mask && mask[j] ? .12f : 0);
                    ix[j] = j;
                }
                for (int j = std::max(0, i - 40); j < std::min(nf, i + 41); j++) C[j] = -1;
                std::nth_element(ix.begin(), ix.begin() + KV, ix.end(), [&](int p, int q) { return C[p] > C[q]; });
                float *o = &BG[(size_t)i * K1];
                for (int r = 0; r < KV; r++) memcpy(&v[(size_t)r * K1], &M[(size_t)ix[r] * K1], K1 * sizeof(float));
                // la mediana de 21 por selección parcial, de a filas enteras: así el compilador la hace de a varias columnas a la vez
                for (int r = 0; r <= KV / 2; r++) {
                    float *p = &v[(size_t)r * K1];
                    for (int w = r + 1; w < KV; w++) {
                        float *q = &v[(size_t)w * K1];
                        for (int e = 0; e < K1; e++) { float m = std::min(p[e], q[e]); q[e] = std::max(p[e], q[e]); p[e] = m; }
                    }
                }
                memcpy(o, &v[(size_t)(KV / 2) * K1], K1 * sizeof(float));
                for (int r = 1; r < 3 && i + r < z; r++) memcpy(o + (size_t)r * K1, o, K1 * sizeof(float));
            }
        });
    }
    reparte(T, [&](int b) {
        int a = b * 100, z = std::min(nf, a + 100);
        std::vector<double> E((size_t)(z - a) * K1), out((size_t)(z - a) * NPP);
        std::vector<float> y(K1);
        for (int k = a; k < z; k++) {
            const float *m = &M[(size_t)k * K1], *g = &BG[(size_t)k * K1], *t[5];
            for (int j = 0; j < 5; j++) t[j] = &M[(size_t)std::max(0, std::min(nf - 1, k + (j - 2) * HT)) * K1];
            double e2 = 0;
            for (int i = 0; i < K1; i++) {
                float r = std::max(0.f, m[i] - g[i]), w = 1.5f * g[i];
                y[i] = m[i] * (.05f + .95f * (r * r / (r * r + w * w + 1e-12f)));
                float u = medio5(t[0][i], t[1][i], t[2][i], t[3][i], t[4][i]);
                auto h = [&](int q) { return m[(i + q + K1) % K1]; };
                float v = 1.2f * medio5(h(-2 * HF), h(-HF), m[i], h(HF), h(2 * HF));
                y[i] *= u * u / (u * u + v * v + 1e-12f);
                if (i * hz > 250 && i * hz < 4000) e2 += (double)y[i] * y[i];
                E[(size_t)(k - a) * K1 + i] = (double)y[i] * std::max(.15, std::min(1.0, i * (double)hz / 300));
            }
            vocal[k] = (float)sqrt(e2);
            for (int e = 0; e + 1 < neb; e++) {
                float u = 0;
                for (int i = EB[e]; i < EB[e + 1]; i++) u += y[i];
                BA[(size_t)k * (neb - 1) + e] = u;
            }
        }
        k_saliencia(E.data(), z - a, K1, hz, out.data());
        for (size_t i = 0; i < out.size(); i++) S[(size_t)a * NPP + i] = (float)out[i];
    });
}

// eses(): soplidos agudos de la voz, cada 10 ms. c: n valores, antes de sacarle el nivel de la zona; m: ese nivel, uno cada 10
API void k_eses(const float *x, int64_t largo, int n, double *c, double *m) {
    const int N = 1024, H = 480;
    auto win = hann(N);
    std::vector<double> E((size_t)n * 2);
    reparte((n + 499) / 500, [&](int b) {
        Fft f(N);
        for (int k = b * 500; k < std::min(n, b * 500 + 500); k++)
            for (int q = 0; q < 2; q++) {
                for (int i = 0; i < N; i++) {
                    int64_t j = (int64_t)k * H + i;
                    f.t[i] = j < largo ? (q ? x[2 * j] - x[2 * j + 1] : x[2 * j] + x[2 * j + 1]) * .5f * win[i] : 0;
                }
                f.va();
                double s = 0;
                for (int i = 97; i < 235; i++) s += std::norm(f.o[i]);     // de 4500 a 11000 Hz
                E[(size_t)k * 2 + q] = s;
            }
    });
    double mx = 0;
    for (int k = 0; k < n; k++) mx = std::max(mx, E[(size_t)k * 2]);
    for (int k = 0; k < n; k++) c[k] = log(std::max(E[(size_t)k * 2] - E[(size_t)k * 2 + 1], .03 * E[(size_t)k * 2]) + 1e-7 * mx + 1e-12);
    std::vector<double> v;
    for (int i = 0, q = 0; i < n; i += 10, q++) {
        v.assign(c + std::max(0, i - 60), c + std::min(n, i + 61));
        size_t h = v.size() / 2;
        std::nth_element(v.begin(), v.begin() + h, v.end());
        m[q] = v.size() & 1 ? v[h] : (v[h] + *std::max_element(v.begin(), v.begin() + h)) / 2;
    }
}

// instrumental(): atenúa la voz del centro. Va escribiendo la salida en orden, así se puede ir escuchando
API void k_instrumental(const float *x, int64_t n, float *out, int hilos) {
    const int NF = 4096, H = 1024, CH = 96, NB = NF / 2 + 1, LA = CH * H + NF;
    std::vector<float> win(NF), amt(NB);
    for (int i = 0; i < NF; i++) win[i] = (float)sqrt(.5 - .5 * cos(2 * PI * i / NF));
    for (int i = 0; i < NB; i++) {
        double f = i * 48000. / NF;
        amt[i] = (float)(std::max(0., std::min(1., (f - 110) / 90)) * std::max(0., std::min(1., (13000 - f) / 3000)));
    }
    const int nk = (int)(((n + NF) / H + 2 + CH - 1) / CH);
    std::vector<std::vector<float>> o(hilos);
    std::vector<float> cola((size_t)NF * 2);
    for (int k0 = 0; k0 < nk; k0 += hilos) {
        int c = std::min(hilos, nk - k0);
        reparte(c, [&](int r) {
            const int64_t st = (int64_t)(k0 + r) * CH * H - NF;
            auto &y = o[r];
            y.assign((size_t)LA * 2, 0);
            if (st >= n) return;
            Fft f(NF);
            std::vector<cf> L((size_t)CH * NB), R((size_t)CH * NB);
            std::vector<float> m((size_t)CH * NB), e((size_t)CH * NB);
            for (int k = 0; k < CH; k++)
                for (int q = 0; q < 2; q++) {
                    int64_t a = st + (int64_t)k * H;
                    for (int i = 0; i < NF; i++) f.t[i] = a + i >= 0 && a + i < n ? x[(a + i) * 2 + q] * win[i] : 0;
                    f.va();
                    std::copy(f.o.begin(), f.o.end(), (q ? R : L).begin() + (size_t)k * NB);
                }
            for (size_t i = 0; i < m.size(); i++) { m[i] = centro(L[i], R[i]); e[i] = logf(modulo(L[i] + R[i]) + 1e-3f); }
            for (int k = 0; k < CH; k++) {
                const cf *l = &L[(size_t)k * NB], *d = &R[(size_t)k * NB];
                const float *u = &m[(size_t)k * NB];
                float g = 0;
                if (k) {                                                 // los golpes no son voz: se conservan
                    const float *p = &e[(size_t)k * NB], *q = p - NB;
                    for (int i = 200; i < NB; i++) g += std::max(0.f, p[i] - q[i]);
                    g = std::max(0.f, std::min(.6f, (g / (NB - 200) - .55f) / .6f));
                }
                const bool orilla = k == 0 || k == CH - 1;
                for (int q = 0; q < 2; q++) {
                    for (int i = 0; i < NB; i++) {
                        float w = orilla ? u[i] : (u[i - NB] + 2 * u[i] + u[i + NB]) / 4;
                        f.o[i] = (q ? d[i] : l[i]) - (l[i] + d[i]) * (.5f * .97f * w * amt[i] * (1 - g));
                    }
                    f.vuelve();
                    float *z = &y[(size_t)k * H * 2 + q];
                    for (int i = 0; i < NF; i++) z[2 * i] += f.t[i] * win[i] * (.5f / NF);
                }
            }
        }, hilos);
        for (int r = 0; r < c; r++) {
            const int64_t st = (int64_t)(k0 + r) * CH * H - NF;
            if (st >= n) break;
            auto &y = o[r];
            for (int i = 0; i < NF * 2; i++) y[i] += cola[i];
            memcpy(cola.data(), &y[(size_t)CH * H * 2], NF * 2 * sizeof(float));
            int64_t a = std::max<int64_t>(0, st), z = std::min<int64_t>(n, st + CH * H);
            if (z > a) memcpy(out + a * 2, &y[(size_t)(a - st) * 2], (size_t)(z - a) * 2 * sizeof(float));
        }
    }
}

// sincro._alinea(): empareja palabras en orden. r: pares (i, j); devuelve cuántos
API int k_alinea(const int64_t *a, const int64_t *b, const double *ta, const double *tb, int n, int m, int64_t *r) {
    const size_t W = m + 1;
    std::vector<double> M((n + 1) * W, -1e9), F((n + 1) * W, 0);
    for (int i = 1; i <= n; i++)
        for (int j = 1; j <= m; j++) {
            size_t q = i * W + j;
            if (a[i - 1] == b[j - 1]) M[q] = std::max(F[q - W - 1], M[q - W - 1] + .6) + .5 - .004 * std::min(100.0, fabs(ta[i - 1] - tb[j - 1]));
            F[q] = std::max(std::max(F[q - W], F[q - 1]), M[q]);
        }
    int i = n, j = m, c = 0;
    bool en = false;
    while (i > 0 && j > 0) {
        size_t q = i * W + j;
        if (en || (F[q] == M[q] && M[q] > 0)) {
            r[2 * c] = i - 1; r[2 * c + 1] = j - 1; c++;
            en = M[q - W - 1] + .6 > F[q - W - 1];
            i--; j--;
        } else if (F[q] == F[q - W]) i--;
        else j--;
    }
    std::reverse(r, r + 2 * c);
    for (int k = 0; k < c; k++) std::swap(r[2 * k], r[2 * k + 1]);
    return c;
}

// sincro._silabas(): mejor comienzo de cada sílaba. D y B: N*(T+1)
API void k_silabas(double *D, int32_t *B, const double *gan, const double *cv, const double *dur, const uint8_t *ispal, int N, int T, int nd, double h, double d0, double w_gap, double w_voz, double w_pal) {
    for (int i = 1; i < N; i++) {
        double *o = D + (size_t)i * (T + 1);
        const double *p = o - (T + 1);
        int32_t *b = B + (size_t)i * (T + 1);
        std::fill(o, o + T + 1, -1e9);
        for (int j = 0; j < nd && j < T; j++) {
            const int q = j + 1;
            const bool pausa = ispal[i] && q * h > 2 * d0;
            const double k = q * h < 3 * d0 ? 1 : .6;
            for (int s = 0; s < T + 1 - q; s++) {
                double voz = (cv[s + q] - cv[s]) / q, u = dur[j];
                if (pausa) u = std::max(u, -w_gap - 1.2 * std::max(0., voz - .35) * q * h);
                double c = p[s] + u + w_voz * std::min(voz, 1.) * k;
                if (c > o[s + q]) { o[s + q] = c; b[s + q] = q; }
            }
        }
        for (int x = 0; x <= T; x++) o[x] += gan[x] * (1 + (ispal[i] ? w_pal : 0));
    }
}

// sincro._estira(): sigue la voz palabra por palabra, estirando o apretando la letra. Devuelve el puntaje
API double k_estira(const double *g, const double *sung, const int8_t *nl, const float *on, const double *cv, int N, int T, double H, double esc, double sig, double wo, double wv, double wh, double J, double hueco, int32_t *r) {
    std::vector<float> D((size_t)N * T, -1e9f), G(T, -1e9f);
    std::vector<int32_t> B((size_t)N * T, -1), C((size_t)N * T, -1), Gi(T, -1), Gt(T, -1);
    for (int i = 0; i < N; i++) {
        float *d = &D[(size_t)i * T];
        int32_t *b = &B[(size_t)i * T], *cc = &C[(size_t)i * T];
        if (nl[i])
            for (int t = 0; t < T; t++) {
                double pre = cv[t] - cv[std::max(0, t - 20)], ini = -hueco * cv[t] * H + wo * on[t] - wh * pre / 20;
                if (i == 0 || ini - J > d[t]) { d[t] = (float)(ini - (i ? J : 0)); b[t] = cc[t] = -1; }
                double v = G[t] - J + wo * on[t] - wh * pre / 20 - hueco * cv[t] * H;
                if (i && v > d[t]) { d[t] = (float)v; b[t] = Gt[t]; cc[t] = Gi[t]; }
            }
        if (i) {
            const float *p = d - T;
            double e = std::max(2., g[i] * esc);
            int lo = std::max(2, (int)(e * .5)), hi = (int)(e * 2) + 2;
            for (int q = lo; q <= hi; q++) {
                double pe = log(q / e) / sig;
                pe *= -.5 * pe;
                int k = std::max(1, (int)nearbyint(q * sung[i]));
                double lar = std::min(1.5, .5 + k / 40.), z = q - k > 8 ? wh * std::min(3., (q - k) / 25.) / (q - k) : 0;
                for (int t = q; t < T; t++) {
                    int s = t - q;
                    if (p[s] < -1e8f) continue;
                    double c = p[s] + pe + wo * on[t] + wv * ((cv[s + k] - cv[s]) / k - .5) * lar - z * (cv[t] - cv[s + k]);
                    if (c > d[t]) { d[t] = (float)c; b[t] = s; cc[t] = i - 1; }
                }
            }
        }
        if (i + 1 == N || nl[i + 1]) {
            double m = -1e9;
            int mt = -1;
            for (int t = 10; t < T; t++) {
                double x = d[t - 10] + hueco * cv[t] * H;
                if (x > m) { m = x; mt = t - 10; }
                if (m > G[t]) { G[t] = (float)m; Gt[t] = mt; Gi[t] = i; }
            }
        }
    }
    double be = -1e9;
    int i = 0, t = 0;
    for (int a = 0; a < N; a++)
        if (a + 1 == N || nl[a + 1])
            for (int u = 0; u < T; u++) {
                double x = D[(size_t)a * T + u] - hueco * std::max(0., cv[T] - cv[std::min(T, u + 60)]) * H - (a + 1 < N ? J : 0);
                if (x > be) { be = x; i = a; t = u; }
            }
    std::fill(r, r + N, -1);
    while (i >= 0 && t >= 0) {
        r[i] = t;
        size_t q = (size_t)i * T + t;
        t = B[q]; i = C[q];
    }
    return be;
}
