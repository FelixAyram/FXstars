#include "medios.hpp"
#include "signalsmith-stretch.h"
#include "hilos.hpp"
#include <algorithm>
#include <cstring>
#include <memory>
#ifdef __ANDROID__
#include <fcntl.h>
#include <media/NdkMediaCodec.h>
#include <media/NdkMediaExtractor.h>
#include <media/NdkMediaMuxer.h>
#include <opus.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

// Archivo en memoria: el sistema lo pasa al disco cuando quiere, así una canción larga no agota la memoria
struct Mapa {
    int fd = -1;
    uint8_t *p = nullptr;
    size_t n = 0;
    bool lee(const char *f) {
        struct stat s;
        fd = open(f, O_RDONLY);
        if (fd < 0 || fstat(fd, &s) || !s.st_size) return false;
        n = (size_t)s.st_size;
        return pega(PROT_READ);
    }
    bool crea(const char *f, size_t t) {
        fd = open(f, O_RDWR | O_CREAT | O_TRUNC, 0600);
        n = t;
        return fd >= 0 && t && !posix_fallocate(fd, 0, (off_t)t) && pega(PROT_READ | PROT_WRITE);      // reserva el lugar: escribir en un mapa sin disco mata la app
    }
    bool pega(int m) { void *q = mmap(nullptr, n, m, MAP_SHARED, fd, 0); p = q == MAP_FAILED ? nullptr : (uint8_t *)q; return p; }
    ~Mapa() { if (p) munmap(p, n); if (fd >= 0) close(fd); }
};

// Toda la canción de una frecuencia a otra, repartida entre los núcleos. x(i): cuadro i ya en float estéreo
template <class F> static void remuestrea(F x, int64_t n, int de, int a, float *y, int64_t m) {
    const int FA = 256;
    const double paso = (double)de / a, fc = std::min(1.0, 1 / paso) * .95;
    const int hw = (int)ceil(24 / fc), L = 2 * hw;
    std::vector<float> t((size_t)(FA + 1) * L);
    for (int f = 0; f <= FA; f++) {
        double s = 0;
        float *q = &t[(size_t)f * L];
        for (int j = 0; j < L; j++) {
            double u = j - hw + 1 - (double)f / FA, c = u * 3.14159265358979 * fc, w = cos(3.14159265358979 * u / L);
            q[j] = fabs(u) >= hw ? 0 : (float)((c == 0 ? 1 : sin(c) / c) * w * w);
            s += q[j];
        }
        for (int j = 0; j < L; j++) q[j] = (float)(q[j] / s);
    }
    const int64_t P = 1 << 15;
    reparte((int)((m + P - 1) / P), [&](int b) {
        const int64_t k0 = b * P, k1 = std::min(m, k0 + P), i0 = (int64_t)(k0 * paso) - hw, i1 = (int64_t)(k1 * paso) + hw + 2;
        std::vector<float> z((size_t)(i1 - i0) * 2, 0.f);
        for (int64_t i = std::max<int64_t>(0, i0); i < std::min(n, i1); i++) x(i, &z[(size_t)(i - i0) * 2]);
        for (int64_t k = k0; k < k1; k++) {
            double c = k * paso;
            int64_t i = (int64_t)c;
            double f = (c - i) * FA;
            int g = (int)f;
            float u = (float)(f - g), l = 0, r = 0;
            const float *v = &t[(size_t)g * L], *w = v + L, *q = &z[(size_t)(i - hw + 1 - i0) * 2];
            for (int j = 0; j < L; j++) { float e = v[j] + u * (w[j] - v[j]); l += e * q[2 * j]; r += e * q[2 * j + 1]; }
            y[k * 2] = l; y[k * 2 + 1] = r;
        }
    });
}

static bool a16k(const Mapa &m48, const char *d16) {
    if (!d16) return true;
    Mapa o;
    const int64_t n = (int64_t)(m48.n / 8);
    const float *x = (const float *)m48.p;
    if (!o.crea(d16, (size_t)(n / 3) * 8)) return false;
    remuestrea([=](int64_t i, float *z) { z[0] = x[i * 2]; z[1] = x[i * 2 + 1]; }, n, 48000, 16000, (float *)o.p, n / 3);
    return true;
}

// WebM con Opus, lo que da YouTube. Se lee acá mismo: pedirle cada pedacito a Android tarda veinte veces más.
// Devuelve falso si no es eso, y se usa el decodificador del celular
static bool opus(const Mapa &a, const char *d48, const char *d16, std::string &err) {
    struct Paq { const uint8_t *p; int n; int64_t en; };
    std::vector<Paq> P;
    const uint8_t *x = a.p, *cab = nullptr;
    size_t i = 0;
    int pista = -1, actual = -1;
    if (a.n < 64 || x[0] != 0x1A || x[1] != 0x45 || x[2] != 0xDF || x[3] != 0xA3) return false;
    auto numero = [&](size_t &i, bool marca, bool &sin) -> uint64_t {        // entero de largo variable
        if (i >= a.n || !x[i]) { i = a.n; return 0; }
        int l = __builtin_clz((unsigned)x[i]) - 24 + 1;
        if (i + l > a.n) { i = a.n; return 0; }
        uint64_t v = marca ? x[i] : x[i] & (0xFF >> l), lleno = 0xFF >> l;
        for (int k = 1; k < l; k++) { v = v << 8 | x[i + k]; lleno = lleno << 8 | 0xFF; }
        i += l;
        sin = !marca && v == lleno;
        return v;
    };
    while (i < a.n) {
        bool sin = false;
        uint64_t id = numero(i, true, sin), t = numero(i, false, sin);
        if (i >= a.n) break;
        if (id == 0x18538067 || id == 0x1F43B675 || id == 0x1654AE6B || id == 0xAE || id == 0xA0) continue;    // se entra: segmento, grupo, pistas, pista
        if (sin) return false;
        if (t > a.n - i) break;                                              // bajó a medias
        if (id == 0xD7) { actual = 0; for (uint64_t k = 0; k < t; k++) actual = actual << 8 | x[i + k]; }
        else if (id == 0x86 && t >= 6 && !memcmp(x + i, "A_OPUS", 6)) pista = actual;
        else if (id == 0x63A2 && t >= 19 && !memcmp(x + i, "OpusHead", 8)) cab = x + i;
        else if (id == 0xA3 || id == 0xA1) {
            size_t q = i;
            bool s2;
            int p = (int)numero(q, false, s2);
            if (q + 3 > i + t) return false;
            if (x[q + 2] & 6) return false;                                 // varios paquetes juntos: YouTube no lo usa
            q += 3;
            if (p == pista) P.push_back({x + q, (int)(i + t - q), 0});
        }
        i += t;
    }
    if (!cab || P.size() < 50 || cab[9] < 1 || cab[9] > 2 || cab[18]) return false;
    const int pre = cab[10] | cab[11] << 8;
    int64_t n = 0;
    for (auto &p : P) { int k = opus_packet_get_nb_samples(p.p, p.n, 48000); if (k <= 0 || k > 5760) return false; p.en = n; n += k; }
    if (n <= pre) return false;
    Mapa o;
    if (!o.crea(d48, (size_t)(n - pre) * 8)) { err = "no queda lugar en el celular"; return true; }
    float *y = (float *)o.p;
    std::atomic<bool> mal{false};
    const int G = 400, C = 16;                                               // cada tramo arranca un rato antes, para que las uniones no se noten
    reparte((int)((P.size() + G - 1) / G), [&](int b) {
        int e = 0;
        OpusDecoder *d = opus_decoder_create(48000, 2, &e);
        if (!d) { mal = true; return; }
        std::vector<float> z(5760 * 2);
        for (int k = std::max(0, b * G - C); k < std::min((int)P.size(), b * G + G); k++) {
            int m = opus_decode_float(d, P[k].p, P[k].n, z.data(), 5760, 0);
            if (m < 0) { m = opus_decode_float(d, nullptr, 0, z.data(), 960, 0); if (m < 0) continue; }     // un paquete roto no arruina el tema
            if (k < b * G) continue;
            int64_t en = P[k].en - pre, s = std::max<int64_t>(0, -en);
            if (m > s && en + m <= n - pre) memcpy(y + (en + s) * 2, &z[(size_t)s * 2], (size_t)(m - s) * 8);
        }
        opus_decoder_destroy(d);
    });
    if (mal) err = "falta memoria";
    else if (!a16k(o, d16)) err = "no queda lugar en el celular";
    return true;
}

// Decodifica con el celular entre dos instantes (µs). f(cuadro, muestras, cuántas): va recibiendo el sonido. Vacío = bien
struct Formato { int32_t sr = 0, ch = 0; int64_t dur = 0; };
template <class F> static std::string tramo(const char *src, int64_t a, int64_t z, Formato &fo, F f, bool medir = false) {
    int fd = open(src, O_RDONLY);
    if (fd < 0) return "no se pudo abrir el audio";
    struct stat s;
    fstat(fd, &s);
    AMediaExtractor *ex = AMediaExtractor_new();
    AMediaCodec *co = nullptr;
    auto fin = [&](const char *e) {
        if (co) { AMediaCodec_stop(co); AMediaCodec_delete(co); }
        AMediaExtractor_delete(ex);
        close(fd);
        return std::string(e);
    };
    if (AMediaExtractor_setDataSourceFd(ex, fd, 0, s.st_size) != AMEDIA_OK) return fin("el archivo de audio no se reconoce");
    int32_t sr = 0, ch = 0, enc = 2;
    for (size_t i = 0; i < AMediaExtractor_getTrackCount(ex) && !co; i++) {
        AMediaFormat *g = AMediaExtractor_getTrackFormat(ex, i);
        const char *mime = nullptr;
        if (AMediaFormat_getString(g, AMEDIAFORMAT_KEY_MIME, &mime) && !strncmp(mime, "audio/", 6)) {
            AMediaFormat_getInt32(g, AMEDIAFORMAT_KEY_SAMPLE_RATE, &sr);
            AMediaFormat_getInt32(g, AMEDIAFORMAT_KEY_CHANNEL_COUNT, &ch);
            if (medir) AMediaFormat_getInt64(g, AMEDIAFORMAT_KEY_DURATION, &fo.dur);
            AMediaExtractor_selectTrack(ex, i);
            co = AMediaCodec_createDecoderByType(mime);
            if (co && (AMediaCodec_configure(co, g, nullptr, nullptr, 0) != AMEDIA_OK || AMediaCodec_start(co) != AMEDIA_OK)) {
                AMediaCodec_delete(co);
                co = nullptr;
            }
        }
        AMediaFormat_delete(g);
    }
    if (!co) return fin("este celular no puede leer el formato de audio");
    if (a > 0) AMediaExtractor_seekTo(ex, a, AMEDIAEXTRACTOR_SEEK_PREVIOUS_SYNC);
    bool ent = false;
    std::vector<float> x;
    for (int quieto = 0; quieto < 1000; quieto++) {
        while (!ent) {
            ssize_t i = AMediaCodec_dequeueInputBuffer(co, 0);
            if (i < 0) break;
            quieto = 0;
            size_t cap;
            uint8_t *b = AMediaCodec_getInputBuffer(co, i, &cap);
            ssize_t n = AMediaExtractor_readSampleData(ex, b, cap);
            int64_t t = AMediaExtractor_getSampleTime(ex);
            if (n < 0 || t >= z) { ent = true; AMediaCodec_queueInputBuffer(co, i, 0, 0, 0, AMEDIACODEC_BUFFER_FLAG_END_OF_STREAM); }
            else { AMediaCodec_queueInputBuffer(co, i, 0, n, t, 0); AMediaExtractor_advance(ex); }
        }
        AMediaCodecBufferInfo inf;
        ssize_t j = AMediaCodec_dequeueOutputBuffer(co, &inf, 10000);
        if (j == AMEDIACODEC_INFO_OUTPUT_FORMAT_CHANGED) {
            AMediaFormat *g = AMediaCodec_getOutputFormat(co);
            AMediaFormat_getInt32(g, AMEDIAFORMAT_KEY_SAMPLE_RATE, &sr);
            AMediaFormat_getInt32(g, AMEDIAFORMAT_KEY_CHANNEL_COUNT, &ch);
            enc = 2;
            AMediaFormat_getInt32(g, "pcm-encoding", &enc);
            AMediaFormat_delete(g);
        } else if (j >= 0) {
            quieto = 0;
            size_t cap;
            uint8_t *b = AMediaCodec_getOutputBuffer(co, j, &cap);
            fo.sr = sr; fo.ch = ch;
            if (inf.size > 0 && ch > 0 && sr > 0) {
                b += inf.offset;
                size_t n = inf.size / (enc == 4 ? 4 : 2) / ch;
                x.resize(n * 2);
                for (size_t k = 0; k < n; k++)
                    for (int c = 0; c < 2; c++) {
                        size_t q = k * ch + (ch > 1 ? c : 0);
                        x[2 * k + c] = enc == 4 ? ((float *)b)[q] : ((int16_t *)b)[q] / 32768.f;
                    }
                if (!f(llround(inf.presentationTimeUs * (double)sr / 1e6), x.data(), n)) return fin("no queda lugar en el celular");
            }
            AMediaCodec_releaseOutputBuffer(co, j, false);
            if (medir) return fin("");
            if (inf.flags & AMEDIACODEC_BUFFER_FLAG_END_OF_STREAM) return fin("");
        }
    }
    return fin("el audio se cortó al leerlo");
}

std::string decodificar(const char *src, const char *d48, const char *d16) {
    std::string err;
    {
        Mapa a;
        if (a.lee(src) && opus(a, d48, d16, err)) return err;
    }
    Formato fo;
    err = tramo(src, 0, INT64_MAX, fo, [](int64_t, float *, size_t) { return true; }, true);
    if (!err.empty()) return err;
    const std::string tmp = std::string(d48) + ".pcm";
    if (fo.dur < 1000000 || fo.sr < 8000) return "el audio está vacío";
    std::atomic<int64_t> largo{0};
    {
        Mapa p;
        const int64_t n = (int64_t)((fo.dur / 1e6 + 1) * fo.sr);
        if (!p.crea(tmp.c_str(), (size_t)n * 4)) { unlink(tmp.c_str()); return "no queda lugar en el celular"; }
        int16_t *y = (int16_t *)p.p;
        const int h = 8;
        std::vector<std::string> e(h);
        reparte(h, [&](int i) {                                              // ocho decodificadores a la vez, cada uno con su parte
            const int64_t a = fo.dur * i / h, z = i + 1 < h ? fo.dur * (i + 1) / h : INT64_MAX;
            const int64_t c0 = llround(a * (double)fo.sr / 1e6);
            Formato g;
            e[i] = tramo(src, std::max<int64_t>(0, a - 120000), z == INT64_MAX ? z : z + 60000, g, [&](int64_t c, float *x, size_t k) {
                const int64_t c1 = z == INT64_MAX ? n : llround(z * (double)fo.sr / 1e6);
                for (int64_t q = std::max(c, c0); q < std::min(c + (int64_t)k, c1); q++)
                    for (int l = 0; l < 2; l++) y[q * 2 + l] = (int16_t)lrintf(std::max(-1.f, std::min(1.f, x[(q - c) * 2 + l])) * 32767);
                int64_t v = std::min(n, c + (int64_t)k), u = largo;
                while (v > u && !largo.compare_exchange_weak(u, v)) {}
                return true;
            });
        });
        for (auto &q : e) if (err.empty()) err = q;
        const int64_t t = largo, m = (int64_t)(t * 48000. / fo.sr);
        Mapa o;
        if (err.empty() && (!m || !o.crea(d48, (size_t)m * 8))) err = "no queda lugar en el celular";
        if (err.empty()) {
            remuestrea([=](int64_t i, float *z) { z[0] = y[i * 2] / 32767.f; z[1] = y[i * 2 + 1] / 32767.f; }, t, fo.sr, 48000, (float *)o.p, m);
            if (!a16k(o, d16)) err = "no queda lugar en el celular";
        }
    }
    unlink(tmp.c_str());
    return err;
}

std::string codificar(const char *dst, const std::function<int(float *, int)> &pide) {
    AMediaFormat *f = AMediaFormat_new();
    AMediaFormat_setString(f, AMEDIAFORMAT_KEY_MIME, "audio/mp4a-latm");
    AMediaFormat_setInt32(f, AMEDIAFORMAT_KEY_SAMPLE_RATE, 48000);
    AMediaFormat_setInt32(f, AMEDIAFORMAT_KEY_CHANNEL_COUNT, 2);
    AMediaFormat_setInt32(f, AMEDIAFORMAT_KEY_BIT_RATE, 192000);
    AMediaFormat_setInt32(f, AMEDIAFORMAT_KEY_AAC_PROFILE, 2);
    AMediaFormat_setInt32(f, AMEDIAFORMAT_KEY_MAX_INPUT_SIZE, 16384);
    AMediaCodec *co = AMediaCodec_createEncoderByType("audio/mp4a-latm");
    bool ok = co && AMediaCodec_configure(co, f, nullptr, nullptr, AMEDIACODEC_CONFIGURE_FLAG_ENCODE) == AMEDIA_OK && AMediaCodec_start(co) == AMEDIA_OK;
    AMediaFormat_delete(f);
    int fd = ok ? open(dst, O_RDWR | O_CREAT | O_TRUNC, 0600) : -1;
    if (fd < 0) { if (co) AMediaCodec_delete(co); return "no se pudo crear la grabación"; }
    AMediaMuxer *mu = AMediaMuxer_new(fd, AMEDIAMUXER_OUTPUT_FORMAT_MPEG_4);
    ssize_t pista = -1;
    bool ent = false, sal = false;
    int64_t n = 0;
    int quieto = 0;
    std::vector<float> x;
    std::string err;
    while (!sal && quieto < 2000) {
        quieto++;
        if (!ent) {
            ssize_t i = AMediaCodec_dequeueInputBuffer(co, 0);
            if (i >= 0) {
                quieto = 0;
                size_t cap;
                int16_t *b = (int16_t *)AMediaCodec_getInputBuffer(co, i, &cap);
                int c = (int)std::min<size_t>(cap / 4, 4096);
                x.resize((size_t)c * 2);
                int m = pide(x.data(), c);
                for (int k = 0; k < m * 2; k++) b[k] = (int16_t)lrintf(std::max(-1.f, std::min(1.f, x[k])) * 32767);
                ent = m == 0;
                AMediaCodec_queueInputBuffer(co, i, 0, (size_t)m * 4, n * 1000000 / 48000, ent ? AMEDIACODEC_BUFFER_FLAG_END_OF_STREAM : 0);
                n += m;
            }
        }
        AMediaCodecBufferInfo inf;
        ssize_t j = AMediaCodec_dequeueOutputBuffer(co, &inf, quieto ? 5000 : 0);
        if (j == AMEDIACODEC_INFO_OUTPUT_FORMAT_CHANGED) {
            AMediaFormat *g = AMediaCodec_getOutputFormat(co);
            pista = AMediaMuxer_addTrack(mu, g);
            AMediaMuxer_start(mu);
            AMediaFormat_delete(g);
        } else if (j >= 0) {
            quieto = 0;
            size_t cap;
            uint8_t *b = AMediaCodec_getOutputBuffer(co, j, &cap);
            if (inf.size > 0 && pista >= 0 && !(inf.flags & 2) && AMediaMuxer_writeSampleData(mu, pista, b, &inf) != AMEDIA_OK) err = "no queda lugar en el celular";
            if (inf.flags & AMEDIACODEC_BUFFER_FLAG_END_OF_STREAM) sal = true;
            AMediaCodec_releaseOutputBuffer(co, j, false);
        }
    }
    if (pista < 0 || !sal || AMediaMuxer_stop(mu) != AMEDIA_OK) err = "no se pudo terminar la grabación";
    AMediaMuxer_delete(mu);
    AMediaCodec_stop(co);
    AMediaCodec_delete(co);
    close(fd);
    return err;
}
#else
std::string decodificar(const char *, const char *, const char *) { return "solo en Android"; }
std::string codificar(const char *dst, const std::function<int(float *, int)> &pide) {
    FILE *f = fopen(dst, "wb");
    if (!f) return "no se pudo crear la grabación";
    uint32_t h[11] = {0x46464952, 0, 0x45564157, 0x20746d66, 16, 0x00020001, 48000, 192000, 0x00100004, 0x61746164, 0}, n = 0;
    fwrite(h, 4, 11, f);
    std::vector<float> x(8192);
    std::vector<int16_t> y(8192);
    for (int m; (m = pide(x.data(), 4096)) > 0; n += m * 4) {
        for (int k = 0; k < m * 2; k++) y[k] = (int16_t)lrintf(std::max(-1.f, std::min(1.f, x[k])) * 32767);
        fwrite(y.data(), 4, m, f);
    }
    h[1] = n + 36; h[10] = n;
    rewind(f);
    fwrite(h, 4, 11, f);
    fclose(f);
    return "";
}
#endif

#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif

// Cambia el tono de un trozo sin cambiar la velocidad. Entrada y salida estéreo intercaladas de 48 kHz
API void k_tono(const float *x, int64_t n, double semis, float *y) {
    signalsmith::stretch::SignalsmithStretch<float> s;
    s.presetDefault(2, 48000);
    s.setTransposeSemitones((float)semis, 8000.f / 48000);
    const int64_t lat = s.inputLatency() + s.outputLatency();
    const int M = 2048;
    std::vector<float> a[2] = {std::vector<float>(M), std::vector<float>(M)}, b[2] = {std::vector<float>(M), std::vector<float>(M)};
    for (int64_t i = 0; i < n + lat; i += M) {
        for (int k = 0; k < M; k++)
            for (int c = 0; c < 2; c++) a[c][k] = i + k < n ? x[(i + k) * 2 + c] : 0;
        s.process(a, M, b, M);
        for (int k = 0; k < M; k++) {
            int64_t q = i + k - lat;
            if (q >= 0 && q < n) { y[q * 2] = b[0][k]; y[q * 2 + 1] = b[1][k]; }
        }
    }
}

API void k_remuestrear(const float *x, int64_t n, int de, int a, float *y, int64_t *m) {   // para las pruebas
    Remuestreo r(de, a);
    std::vector<float> o;
    int64_t c = 0;
    auto va = [&]() { for (float v : o) if (c < *m * 2) y[c++] = v; };
    for (int64_t i = 0; i < n; i += 1024) { r.pasar(x + i * 2, (size_t)std::min<int64_t>(1024, n - i), o); va(); }
    r.fin(o); va();
    *m = c / 2;
}

API int k_decodificar(const char *src, const char *d48, const char *d16, char *msg) {
    std::string e = decodificar(src, d48, d16);
    snprintf(msg, 200, "%s", e.c_str());
    return e.empty();
}
