// Motor de audio del celular: el mismo recorrido que app/engine.py, sin pasar por Python mientras suena.
#include "voz.hpp"
#include "medios.hpp"
#include "limpia.hpp"
#include <atomic>
#include <chrono>
#include <memory>
#include <mutex>
#include <thread>
#ifdef __ANDROID__
#include <oboe/Oboe.h>
#include <oboe/OboeExtensions.h>
#endif
#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif

constexpr int RSZ = 1 << 18, DRY = 253;                  // DRY: lo que demora la voz en pasar por la cadena, medido con una toma de prueba
using reloj = std::chrono::steady_clock;

template <class T, int N> struct Cola {                      // un productor, un consumidor, sin trabas
    std::vector<T> v = std::vector<T>(N);
    std::atomic<uint32_t> w{0}, r{0};
    bool pone(const T &x) { uint32_t a = w.load(); if (a - r.load() >= N) return false; v[a % N] = x; w.store(a + 1); return true; }
    bool saca(T &x) { uint32_t a = r.load(); if (a == w.load()) return false; x = v[a % N]; r.store(a + 1); return true; }
    int hay() const { return (int)(w.load() - r.load()); }
};
struct Cancion { const float *o, *i; int64_t n; };
struct Trama { double d[19]; };                               // instante, nota, claridad, nivel, eco, armónicos y 13 de timbre
struct BloqueViejo { int16_t m[B][2], o[B][2], v[B]; float lat; };       // hasta la 1.5.1: la voz ya venía limpiada en vivo
// pista y tema entero, a la mitad (la suma puede pasar de 1); el micrófono como entró, lo que salió por el parlante y la nota del disco
struct Bloque { int16_t m[B][2], o[B][2], x[B], r[B][2]; float lat, nota; };
struct Prueba { const double *sig; int64_t n; float *rec; std::atomic<int64_t> pos{0}; };

struct Motor {
    Voz v;
    Reverb rev;
    Eco eco;
    Limitador lim;
    double np[NP_];
    std::atomic<bool> hay_p{false}, cero_aec{false};
    std::mutex mp;
    std::atomic<double> song{.8}, master{.9}, vocal{0}, rsize{.5}, rdamp{.35}, dtime{.28}, dfb{.3}, gan{1}, offs{0}, rt{0};
    std::atomic<const Cancion *> can{nullptr};
    std::atomic<const std::vector<double> *> targ{nullptr};
    std::atomic<int64_t> pos{0}, salto{-1};
    std::atomic<bool> play{false}, fin{false}, roto{false}, demo{false};
    double fade = 0;
    // entrada
    std::vector<float> ring = std::vector<float>(RSZ), hist[2] = {std::vector<float>(RSZ), std::vector<float>(RSZ)}, capt = std::vector<float>(RSZ);
    std::atomic<int64_t> iw{0};
    std::atomic<bool> con_mic{false}, rearma{false};
    std::atomic<int64_t> oidos{0}, quieto{0};                // cuadros que llegaron y cuántos hace que el micrófono no se mueve
    std::atomic<float> pico{0};
    float ant = 0;
    std::atomic<int64_t> hw{0};
    double rr = -1, fill = 0, inlat = .01, outlat = .04, back = 0, carga = 0, pk = 0, howl = 1, fph = 0, fuera = 0;
    double bajo = 1e9, ritmo = 1;
    int nbajo = 0;
    int margen = 384, under = 0, xr = 0, hot = 0, dtail = 0;
    float resto[B][2];
    int nresto = 0;
    Cola<Trama, 1024> tramas;
    std::unique_ptr<Cola<Bloque, 1024>> cola{new Cola<Bloque, 1024>};
    std::atomic<bool> graba{false}, anota{false};
    FILE *frec = nullptr;
    std::mutex mrec;
    std::atomic<Prueba *> cal{nullptr};
    std::atomic<bool> vivo{true};
    std::thread aux;
#ifdef __ANDROID__
    std::shared_ptr<oboe::AudioStream> sal, ent;
#endif

    Motor() { aux = std::thread([this] { ayudante(); }); }

    void ayudante() {                                        // lo lento, lejos del audio: guardar y traer del disco
        auto x = std::make_unique<Bloque>();
        volatile float nada = 0;
        while (vivo) {
            {
                std::lock_guard<std::mutex> l(mrec);
                while (cola->saca(*x)) if (frec) fwrite(x.get(), sizeof *x, 1, frec);
            }
            const Cancion *c = can.load();
            if (c && play)
                for (int64_t p = pos.load(), e = std::min(c->n, p + FS * 4); p < e; p += 512) nada = nada + c->o[p * 2] + c->i[p * 2];
            std::this_thread::sleep_for(std::chrono::milliseconds(150));
        }
    }

    double lat() const { return rt != 0 ? rt + (con_mic ? fill : B) : (outlat + inlat) * FS + (con_mic ? fill : B); }

    void leer(float *x) {                                    // micrófono al ritmo de la salida, corrigiendo la deriva
        double tg = B + margen;
        int64_t w = iw.load();
        memset(x, 0, sizeof(float) * B);
        if (rearma.exchange(false)) rr = -1;
        if (rr < 0) {
            if (w < tg + 8) return;
            rr = w - tg;
            fill = tg;
        }
        // el retardo cambia solo de a saltos enteros, y el anti-eco salta junto: así lo que aprendió sigue valiendo
        auto corre = [&](double d) {
            d = nearbyint(d);
            rr += d; fill -= d;
            if (back > 0) back = std::max(1.0, back - d);
            bajo = 1e9; nbajo = 0;
        };
        double f = w - rr;
        if (f < B + 4) {
            if (++under > 1 && margen < 4800) { margen += 192; tg += 192; }
            corre(std::max(4.0, w - tg - B) - rr);
            if (w - rr < B + 4) return;
        } else if (f > tg + 9000) corre(f - tg);
        f = w - rr;
        fill += .01 * (f - fill);
        bajo = std::min(bajo, f);
        const bool aire = v.p[P_FB] > 0;                     // por el parlante no se estira nunca: desarma el anti-eco
        if (++nbajo >= 3 * FS / B) {                         // lo que sobró de colchón en 3 segundos
            const double s = bajo - B - 4 - margen;
            if (s > (aire ? 1200 : 480)) corre(s);
            bajo = 1e9; nbajo = 0;
            ritmo = aire || fabs(s) < 60 ? 1 : 1 + std::max(-.0005, std::min(.0005, s * 4e-6));
        }
        const double rate = aire ? 1 : ritmo;
        for (int i = 0; i < B; i++) { x[i] = (float)cubica(ring.data(), RSZ - 1, rr); rr += rate; }
    }

    void falso(float *x, int64_t p0) {                       // cantante sintético para las pruebas
        double t = (p0 - lat()) / FS, tg = -1;
        const auto *tt = targ.load();
        int k = (int)(t * 100);
        if (tt && k >= 0 && k < (int)tt->size() && play) tg = (*tt)[k];
        if (const Prueba *q = cal.load()) if (q->pos > 8.5 * FS && fmod(q->pos / (double)FS, 1.5) < 1.2) tg = 57 + (int)(q->pos / (1.5 * FS)) % 5 * 2;
        if (tg <= 0) return;                                 // se suma a lo que entra de verdad: así también se prueba el anti-eco
        double m = tg + .25 * sin(2 * PI * 5.5 * t) + (sin(t * .5) > .75 ? 2.6 : 0), f = 440 * pow(2, (m - 69) / 12);
        for (int i = 0; i < B; i++) {
            fph += 2 * PI * f / FS;
            x[i] += (float)(.1 * sin(fph) + .12 * sin(2 * fph) + .07 * sin(3 * fph) + .03 * sin(4 * fph));
        }
        fph = fmod(fph, 2 * PI);
    }

    void bloque(float *L, float *R) {
        memset(L, 0, sizeof(float) * B); memset(R, 0, sizeof(float) * B);
        if (hay_p) {
            std::unique_lock<std::mutex> l(mp, std::try_to_lock);
            if (l) { memcpy(v.p, np, sizeof np); hay_p = false; v.coefs(); }
        }
        if (cero_aec.exchange(false)) v.cero_aec();
        int64_t s = salto.exchange(-1);
        if (s >= 0) { pos = s; fade = 0; }
        const Cancion *c = can.load();
        const int64_t p0 = pos.load();
        int64_t p = p0;
        const bool suena = c && (play || fade > 0);
        float TL[B] = {0}, TR[B] = {0}, IL[B] = {0}, IR[B] = {0};      // para la grabación: el tema entero y la pista, sin depender de lo que se escucha
        if (suena) {
            const double g = song * gan, vo = vocal;
            const bool pl = play;
            for (int i = 0; i < B; i++) {
                fade = pl ? std::min(1.0, fade + 1. / 960) : std::max(0.0, fade - 1. / 960);
                if (p >= c->n || fade <= 0) continue;
                double q = g * fade;
                L[i] = (float)(q * (vo * c->o[p * 2] + (1 - vo) * c->i[p * 2]));
                R[i] = (float)(q * (vo * c->o[p * 2 + 1] + (1 - vo) * c->i[p * 2 + 1]));
                const double z = gan * fade;
                TL[i] = (float)(z * c->o[p * 2]); TR[i] = (float)(z * c->o[p * 2 + 1]);
                IL[i] = (float)(z * c->i[p * 2]); IR[i] = (float)(z * c->i[p * 2 + 1]);
                p++;
            }
            if (salto < 0) pos = p;
            if (pl && p >= c->n) { play = false; fin = true; }
        }
        Bloque b;
        const bool an = anota && graba && suena;
        if (an) for (int i = 0; i < B; i++) {
            b.m[i][0] = i16(IL[i] * .5f); b.m[i][1] = i16(IR[i] * .5f);
            b.o[i][0] = i16(TL[i] * .5f); b.o[i][1] = i16(TR[i] * .5f);
        }
        float x[B], dry[B];
        const Prueba *pc = cal.load();
        leer(x);
        if (demo) falso(x, p0);
        const bool mudo = v.p[P_MUTE] > 0, solo = v.p[P_MON] > 0;
        if (an) for (int i = 0; i < B; i++) b.x[i] = mudo ? 0 : i16(x[i]);
        for (int i = 0; i < B; i++) capt[(hw + i) & (RSZ - 1)] = x[i];
        if (pc) { int64_t q = pc->pos; for (int i = 0; i < B && q + i < pc->n; i++) pc->rec[q + i] = x[i]; }
        double la = lat(), ba = v.p[P_AEC] > 0 ? std::max(0.0, la - 700) : 0;
        if (ba <= 0 || back <= 0 || la - back < 250 || la - back > 2500) back = ba;       // si el eco sigue entrando en el filtro, no se toca
        float rl[B], rrr[B];
        int64_t k = hw - (int64_t)back - B;
        for (int i = 0; i < B; i++) { rl[i] = hist[0][(k + i) & (RSZ - 1)]; rrr[i] = hist[1][(k + i) & (RSZ - 1)]; }
        const float *ref[2] = {rl, rrr};
        double sp = p0 - la - offs * FS / 1000 - .029 * FS, tgt = -1;
        const auto *tt = targ.load();
        int ti = (int)((sp + .029 * FS) / 480);
        if (tt && ti >= 0 && ti < (int)tt->size()) tgt = (*tt)[ti];
        if (con_mic || demo) {
            if (v.correr(x, ref, tgt, dry)) {
                Trama t{{sp / FS, v.st[4], v.st[5], v.st[1], 10 * log10(v.eco() + 1e-12), v.verde ? NADA : v.arm}};
                memcpy(t.d + 6, v.tim, sizeof v.tim);
                tramas.pone(t);
            }
        } else memset(dry, 0, sizeof dry);
        b.lat = (float)la; b.nota = (float)tgt;
        const float mg = (float)master.load();
        if (solo) for (int i = 0; i < B; i++) { b.r[i][0] = i16(L[i] * mg); b.r[i][1] = i16(R[i] * mg); }      // si te escuchás por el parlante, solo la música: si no, se borraría tu voz
        float env[B] = {0}, ed[B] = {0};
        bool hayeco = false;
        if (!mudo && v.p[P_MON] > 0) {
            hot = v.st[1] > -9 ? hot + 1 : std::max(0, hot - 3);      // acople: baja sola hasta que corta
            howl = hot > 170 ? std::max(.05, howl * .985) : std::min(1.0, howl * 1.0008);
            const double m = v.p[P_MON] * howl, pan = v.p[P_PAN], a = std::min(1.0, 1 - pan) * m, z = std::min(1.0, 1 + pan) * m;
            hayeco = v.p[P_DEL] > 0;
            for (int i = 0; i < B; i++) {
                L[i] += (float)(dry[i] * a); R[i] += (float)(dry[i] * z);
                env[i] = (float)(dry[i] * v.p[P_REV] * m);
                ed[i] = (float)(dry[i] * v.p[P_DEL] * m);
            }
        }
        rev.correr(env, rsize, rdamp, L, R);
        if (hayeco || dtail > 0) { dtail = hayeco ? FS * 3 / B : dtail - 1; eco.correr(ed, dtime, dfb, L, R); }
        const float ma = (float)master.load();
        for (int i = 0; i < B; i++) { L[i] *= ma; R[i] *= ma; }
        if (Prueba *q = cal.load()) {
            int64_t a = q->pos;
            for (int i = 0; i < B; i++) L[i] = R[i] = a + i < q->n ? (float)q->sig[a + i] : 0;
            q->pos = a + B;
            if (a >= q->n) cal = nullptr;
        }
        pk = std::max(pk * .9, lim.correr(L, R));
        if (an) {
            if (!solo) for (int i = 0; i < B; i++) { b.r[i][0] = i16(L[i]); b.r[i][1] = i16(R[i]); }
            cola->pone(b);
        }
        for (int i = 0; i < B; i++) { hist[0][(hw + i) & (RSZ - 1)] = L[i]; hist[1][(hw + i) & (RSZ - 1)] = R[i]; }
        hw += B;
    }
    static int16_t i16(float x) { return (int16_t)lrintf(std::max(-1.f, std::min(1.f, x)) * 32767); }

    void salida(float *o, int n) {
        auto t0 = reloj::now();
        int k = std::min(n, nresto);
        memcpy(o, resto, sizeof(float) * 2 * k);
        nresto -= k;
        if (nresto) memmove(resto, resto + k, sizeof(float) * 2 * nresto);
        while (k < n) {
            float L[B], R[B];
            bloque(L, R);
            int m = std::min(B, n - k);
            for (int i = 0; i < m; i++) { o[(k + i) * 2] = L[i]; o[(k + i) * 2 + 1] = R[i]; }
            for (int i = m; i < B; i++) { resto[nresto][0] = L[i]; resto[nresto++][1] = R[i]; }
            k += m;
        }
        double d = std::chrono::duration<double>(reloj::now() - t0).count();
        carga += .03 * (d * FS / n - carga);
    }
    void entrada(const float *x, int n) {
        int64_t w = iw.load();
        int64_t q = quieto.load();
        float pk = pico.load() * .97f;
        for (int i = 0; i < n; i++) {
            ring[(w + i) & (RSZ - 1)] = x[i];
            q = fabsf(x[i] - ant) > 1e-7f ? 0 : q + 1;       // un micrófono de verdad siempre tiene algo de ruido: quieto = mudo
            ant = x[i];
            pk = std::max(pk, fabsf(x[i]));
        }
        iw = w + n;
        quieto = q; pico = pk; oidos += n;
    }

    int abrir(int mg, int ide, int ids, int plan, char *msg);
    bool abre_ent(int ide, int plan, std::string &e);
    void cerrar();
};

#ifdef __ANDROID__
struct Vuelta : oboe::AudioStreamDataCallback, oboe::AudioStreamErrorCallback {
    Motor *m;
    int n = 0;
    explicit Vuelta(Motor *x) : m(x) {}
    oboe::DataCallbackResult onAudioReady(oboe::AudioStream *s, void *d, int32_t k) override {
        if (s->getDirection() == oboe::Direction::Input) { m->entrada((const float *)d, k); return oboe::DataCallbackResult::Continue; }
        m->salida((float *)d, k);
        if (++n % 32 == 0) {
            auto l = s->calculateLatencyMillis();
            if (l && l.value() > 0 && l.value() < 600) m->outlat += .05 * (l.value() / 1000 - m->outlat);
            auto x = s->getXRunCount();
            if (x) {                                         // si hubo cortes, un poco más de colchón
                if (x.value() > m->xr && s->getBufferSizeInFrames() < s->getFramesPerBurst() * 8) s->setBufferSizeInFrames(s->getBufferSizeInFrames() + s->getFramesPerBurst());
                m->xr = x.value();
            }
        }
        return oboe::DataCallbackResult::Continue;
    }
    void onErrorAfterClose(oboe::AudioStream *, oboe::Result) override { m->roto = true; }
};
static Vuelta *vuelta;

void Motor::cerrar() {
    for (auto *s : {&ent, &sal}) if (*s) { (*s)->stop(); (*s)->close(); s->reset(); }
    con_mic = false;
}
// Formas de abrir el micrófono. En algunos celulares una da silencio total aunque haya permiso; el motor prueba la siguiente
static const struct { oboe::AudioApi api; oboe::PerformanceMode modo; oboe::InputPreset tipo; } PLANES[] = {
    {oboe::AudioApi::Unspecified, oboe::PerformanceMode::LowLatency, oboe::InputPreset::VoiceRecognition},
    {oboe::AudioApi::Unspecified, oboe::PerformanceMode::None, oboe::InputPreset::Generic},
    {oboe::AudioApi::OpenSLES, oboe::PerformanceMode::LowLatency, oboe::InputPreset::Generic},
    {oboe::AudioApi::Unspecified, oboe::PerformanceMode::None, oboe::InputPreset::Camcorder},
    {oboe::AudioApi::Unspecified, oboe::PerformanceMode::None, oboe::InputPreset::VoiceCommunication},
    {oboe::AudioApi::OpenSLES, oboe::PerformanceMode::None, oboe::InputPreset::VoiceCommunication}};
static const int NPLANES = sizeof PLANES / sizeof *PLANES;

bool Motor::abre_ent(int ide, int plan, std::string &e) {
    con_mic = false;
    if (ent) { ent->stop(); ent->close(); ent.reset(); }
    const auto &q = PLANES[((plan % NPLANES) + NPLANES) % NPLANES];
    oboe::AudioStreamBuilder a;
    a.setDirection(oboe::Direction::Input)->setAudioApi(q.api)->setPerformanceMode(q.modo)->setSharingMode(oboe::SharingMode::Shared)
        ->setFormat(oboe::AudioFormat::Float)->setFormatConversionAllowed(true)->setChannelCount(1)->setChannelConversionAllowed(true)
        ->setSampleRate(FS)->setSampleRateConversionQuality(oboe::SampleRateConversionQuality::Medium)
        ->setInputPreset(q.tipo)->setDeviceId(ide)->setDataCallback(vuelta)->setErrorCallback(vuelta);
    quieto = 0; oidos = 0; pico = 0;
    oboe::Result r = a.openStream(ent);
    if (r == oboe::Result::OK) r = ent->requestStart();
    if (r != oboe::Result::OK) { e += std::string("mic:") + oboe::convertToText(r) + " "; ent.reset(); return false; }
    inlat = (double)ent->getFramesPerBurst() * 2 / FS;
    rearma = true;
    return con_mic = true;
}
int Motor::abrir(int mg, int ide, int ids, int plan, char *msg) {
    cerrar();
    if (!vuelta) vuelta = new Vuelta(this);
    oboe::OboeExtensions::setMMapEnabled(false);             // el camino directo a la placa da silencio o suena bajito en varios celulares
    roto = false;
    margen = mg; under = 0; rr = -1; iw = 0; nresto = 0; fill = B + mg; xr = 0;
    cero_aec = true;
    std::string e;
    abre_ent(ide, plan, e);
    oboe::AudioStreamBuilder b;
    b.setDirection(oboe::Direction::Output)->setPerformanceMode(oboe::PerformanceMode::LowLatency)->setSharingMode(oboe::SharingMode::Shared)
        ->setFormat(oboe::AudioFormat::Float)->setFormatConversionAllowed(true)->setChannelCount(2)->setChannelConversionAllowed(true)
        ->setSampleRate(FS)->setSampleRateConversionQuality(oboe::SampleRateConversionQuality::Medium)->setDeviceId(ids)
        ->setUsage(oboe::Usage::Media)->setContentType(oboe::ContentType::Music)->setDataCallback(vuelta)->setErrorCallback(vuelta);
    oboe::Result r = b.openStream(sal);
    if (r == oboe::Result::OK) {
        sal->setBufferSizeInFrames(std::max(sal->getFramesPerBurst() * 2, 2 * B));
        outlat = (double)sal->getBufferSizeInFrames() / FS + .02;
        r = sal->requestStart();
    }
    if (r != oboe::Result::OK) { e += std::string("salida:") + oboe::convertToText(r); sal.reset(); }
    snprintf(msg, 200, "%s", e.c_str());
    return (con_mic ? 1 : 0) | (sal ? 2 : 0);
}
#else                                                        // en la PC, para probar: un reloj hace de placa de sonido
static std::thread hilo;
static std::atomic<bool> corre{false};
void Motor::cerrar() { corre = false; if (hilo.joinable()) hilo.join(); con_mic = false; }
bool Motor::abre_ent(int, int, std::string &) { quieto = 0; oidos = 0; rearma = true; return con_mic = true; }
int Motor::abrir(int mg, int, int, int, char *msg) {
    cerrar();
    margen = mg; rr = -1; iw = 0; nresto = 0; msg[0] = 0; cero_aec = true;
    con_mic = corre = true;
    hilo = std::thread([this] {
        std::vector<float> o(960), z(480);
        auto t = reloj::now();
        while (corre) {
            entrada(z.data(), 480);
            salida(o.data(), 480);
            std::this_thread::sleep_until(t += std::chrono::milliseconds(10));
        }
    });
    return 3;
}
#endif

static Motor &M() { static Motor *m = new Motor; return *m; }

API int k_abrir(int margen, int ide, int ids, int plan, char *msg) { return M().abrir(margen, ide, ids, plan, msg); }
API int k_entrada(int ide, int plan, char *msg) {            // otro intento con el micrófono, sin cortar la música
    std::string e;
    bool ok = M().abre_ent(ide, plan, e);
    snprintf(msg, 200, "%s", e.c_str());
    return ok;
}
API void k_mic(double *o) {                                  // cuadros recibidos, cuadros mudos, pico, aparato, Hz del aparato, AAudio
    auto &m = M();
    o[0] = (double)m.oidos; o[1] = (double)m.quieto; o[2] = m.pico; o[3] = o[4] = o[5] = 0;
#ifdef __ANDROID__
    if (auto s = m.ent) { o[3] = s->getDeviceId(); o[4] = s->getSampleRate(); o[5] = s->getAudioApi() == oboe::AudioApi::AAudio; }
#endif
}
API void k_cerrar() { M().cerrar(); }
API void k_voz(const double *p) { auto &m = M(); std::lock_guard<std::mutex> l(m.mp); memcpy(m.np, p, sizeof m.np); m.hay_p = true; }
API void k_mezcla(const double *g) { auto &m = M(); m.song = g[0]; m.master = g[1]; m.vocal = g[2]; m.rsize = g[3]; m.rdamp = g[4]; m.dtime = g[5]; m.dfb = g[6]; }
API void k_retardos(double offs_ms, double rt) { M().offs = offs_ms; M().rt = rt; }
API void k_cancion(const float *o, const float *i, int64_t n, double gan, int sigue) {
    auto &m = M();
    if (!sigue) { m.play = false; m.salto = 0; m.fin = false; }
    m.gan = gan;
    m.can = n ? new Cancion{o, i, n} : nullptr;              // la anterior queda: el audio puede estar leyéndola
}
API void k_notas(const double *t, int64_t n) { M().targ = new std::vector<double>(t, t + n); }
API void k_play(int si) { M().play = si != 0; }
API void k_ir(double t) { auto &m = M(); const Cancion *c = m.can; if (c) m.salto = std::max<int64_t>(0, std::min<int64_t>((int64_t)(t * FS), c->n - 1)); }
API void k_demo(int si) { M().demo = si != 0; }
API void k_aec0() { M().cero_aec = true; }

// Grabación en crudo a un archivo temporal; on=0 la cierra
API int k_grabar(const char *ruta) {
    auto &m = M();
    m.anota = m.graba = false;
    std::this_thread::sleep_for(std::chrono::milliseconds(20));
    std::lock_guard<std::mutex> l(m.mrec);
    auto x = std::make_unique<Bloque>();
    while (m.cola->saca(*x)) if (m.frec) fwrite(x.get(), sizeof *x, 1, m.frec);
    if (m.frec) { fclose(m.frec); m.frec = nullptr; }
    if (!ruta) return 1;
    m.frec = fopen(ruta, "wb");
    if (m.frec) m.anota = m.graba = true;
    return m.frec != nullptr;
}

// Al terminar de cantar: separa las partes en un archivo (pista, tema entero y tu voz con efectos, estéreo de 16 bits), para
// mezclarlas o escucharlas con cualquier volumen. La voz se limpia de nuevo con calma, se adelanta su retardo y se iguala con la música.
constexpr double CALLA = .004;                              // -24 dB: por debajo de esto, contra la música del parlante, no hay nadie cantando
constexpr float VZ = .25f;                                   // la voz se guarda a un cuarto: igualada puede pasar de 1
API int k_armar(const char *crudo, const char *partes, const double *g, const double *pv, int viejo, int hilos, char *msg) {
    msg[0] = 0;
    auto mal = [&](const char *t) { snprintf(msg, 200, "%s", t); return 0; };
    std::unique_ptr<FILE, int (*)(FILE *)> f(fopen(crudo, "rb"), fclose);
    if (!f) return mal("no está la toma");
    auto b = std::make_unique<Bloque>();
    auto bv = std::make_unique<BloqueViejo>();
    auto lee = [&] {
        if (!viejo) return fread(b.get(), sizeof *b, 1, f.get()) == 1;
        if (fread(bv.get(), sizeof *bv, 1, f.get()) != 1) return false;
        memcpy(b->m, bv->m, sizeof b->m); memcpy(b->o, bv->o, sizeof b->o);
        return true;
    };
    std::vector<int16_t> X;
    std::vector<double> rm;
    std::vector<float> la, nota, V;
    while (lee()) {
        if (viejo) for (int16_t q : bv->v) V.push_back(q / 32767.f);
        else { for (int i = 0; i < B; i++) { X.push_back(b->x[i]); X.push_back(b->r[i][0]); X.push_back(b->r[i][1]); } nota.push_back(b->nota); }
        double s = 0;
        for (auto &q : b->m) for (int16_t z : q) s += (double)z * z;
        rm.push_back(s / (2 * B) * 4 / 32767. / 32767.);
        la.push_back(viejo ? bv->lat : b->lat);
    }
    const size_t n = rm.size();
    if (!n) return mal("la toma está vacía");
    std::nth_element(la.begin(), la.begin() + n / 2, la.end());
    const double lat = la[n / 2];
    if (!viejo) {
        limpia::Toma t;
        t.n = (int64_t)n * B;
        auto canal = [&X, nt = t.n](int c) { return [&X, nt, c](int64_t a, int m, double *o) {
            for (int64_t i = std::max<int64_t>(0, -a), z = std::min<int64_t>(m, nt - a); i < z; i++) o[i] = X[(size_t)(a + i) * 3 + c] / 32767.; }; };
        t.mic = canal(0); t.ref[0] = canal(1); t.ref[1] = canal(2);
        V = limpia::voz(t, (int64_t)lat, hilos);
        limpia::repasa(V, t, 1, hilos);
        {                                                    // lo que queda muy por debajo de la música no es voz: que la ganancia automática no lo levante
            std::vector<int> hay(n + 1);
            for (size_t j = 0; j < n; j++) {
                double sv = 0, se = 0;
                for (size_t i = j * B; i < (j + 1) * B; i++) { double e = X[i * 3] / 32767. - V[i]; sv += (double)V[i] * V[i]; se += e * e; }
                hay[j + 1] = hay[j] + (sv > se * CALLA + B * 1e-5);
            }
            double g0 = 0;
            for (size_t j = 0; j < n; j++) {                 // abre unos 0,2 s antes y cierra 0,2 s después
                const double q = hay[std::min(n, j + 38)] - hay[j < 37 ? 0 : j - 37] > 3, g1 = g0 + (q - g0) * .12;
                for (int i = 0; i < B; i++) V[j * B + i] *= (float)(g0 + (g1 - g0) * i / B);
                g0 = g1;
            }
        }
        X = {};
        auto h = std::make_unique<Voz>();                    // y ahora la cadena de siempre: ganancia, puerta, tonos, compresor, afinación
        memcpy(h->p, pv, sizeof h->p);
        h->p[P_AEC] = h->p[P_SUPP] = h->p[P_MUTE] = 0;
        h->p[P_DEN] = std::max(.02, h->p[P_DEN]);            // que pase siempre por el mismo camino: el retardo no cambia
        h->coefs();
        const float nada[B] = {0}, *ref[2] = {nada, nada};
        for (size_t j = 0; j < n; j++) { float x[B], y[B]; memcpy(x, &V[j * B], sizeof x); h->correr(x, ref, nota[j], y); memcpy(&V[j * B], y, sizeof y); }
    }
    const size_t k = (size_t)std::max(0.0, lat + DRY);
    auto voz = [&](size_t i) { return i + k < V.size() ? (double)V[i + k] : 0.0; };
    std::vector<double> rv(n), ab(n);
    double mx = 0;
    for (size_t j = 0; j < n; j++) {
        double s = 0;
        for (int i = 0; i < B; i++) { double z = voz(j * B + i); s += z * z; }
        rv[j] = s / B;
        mx = std::max(mx, sqrt(rv[j]));
    }
    const double c = std::max(pow(10, -46 / 20.), mx * .06);
    double sm = 0, sv = 0;
    int on = 0;
    std::vector<int> cuenta(n + 1);
    for (size_t j = 0; j < n; j++) { bool q = sqrt(rv[j]) > c; cuenta[j + 1] = cuenta[j] + q; if (q) { on++; sm += rm[j]; sv += rv[j]; } }
    const double gv = on ? std::min(6.0, std::max(.2, 1.15 * std::max(sqrt(sm / on), .03) / sqrt(sv / on))) : 0;
    auto cerca = [&](long j, int r) { return cuenta[std::min((long)n, std::max(0L, j + r + 1))] - cuenta[std::min((long)n, std::max(0L, j - r))]; };
    std::vector<double> ac(n + 1);                           // entre frase y frase baja sola: ahí no hay voz
    for (size_t j = 0; j < n; j++) ac[j + 1] = ac[j] + (cerca((long)j, 37) > 0);
    for (size_t j = 0; j < n; j++) { size_t p = j < 18 ? 0 : j - 18, q = std::min(n, j + 19); ab[j] = .1 + .9 * (ac[q] - ac[p]) / (q - p); }
    const double pan = g[4], prev = g[5], pdel = g[6], gl = gv * std::min(1.0, 1 - pan), gr = gv * std::min(1.0, 1 + pan);
    std::unique_ptr<FILE, int (*)(FILE *)> o(fopen(partes, "wb"), fclose);
    if (!o) return mal("no se pudieron guardar las partes");
    auto rev = std::make_unique<Reverb>();
    Eco eco;
    rewind(f.get());
    bool ok = true;
    for (size_t j = 0; ok && j < n && lee(); j++) {
        float L[B], R[B], es[B], ed[B];
        int16_t y[B][6];
        const double a0 = j ? ab[j - 1] : ab[0];
        for (int i = 0; i < B; i++) {
            const double z = voz(j * B + i) * (a0 + (ab[j] - a0) * i / B);
            L[i] = (float)(z * gl); R[i] = (float)(z * gr);
            es[i] = (float)(z * gv * prev); ed[i] = (float)(z * gv * pdel);
        }
        rev->correr(es, g[0], g[1], L, R);
        if (pdel > 0) eco.correr(ed, g[2], g[3], L, R);
        for (int i = 0; i < B; i++) {
            y[i][0] = b->m[i][0]; y[i][1] = b->m[i][1]; y[i][2] = b->o[i][0]; y[i][3] = b->o[i][1];
            y[i][4] = Motor::i16(L[i] * VZ); y[i][5] = Motor::i16(R[i] * VZ);
        }
        ok = fwrite(y, sizeof y, 1, o.get()) == 1;
    }
    ok = fflush(o.get()) == 0 && ok;
    return ok ? 1 : mal("no queda lugar en el celular");
}

// Mezcla las partes con esos volúmenes: música, instrumental, cantante y voz
API int k_mezclar(const char *partes, const char *dst, const double *g, char *msg) {
    msg[0] = 0;
    std::unique_ptr<FILE, int (*)(FILE *)> f(fopen(partes, "rb"), fclose);
    if (!f) return 0;
    const float ins = (float)(g[0] * g[1] * 2 / 32767), can = (float)(g[0] * g[2] * 2 / 32767), vo = (float)(g[3] / VZ / 32767);
    Limitador lim;
    int16_t y[B][6];
    float L[B], R[B];
    int q = B;
    std::string e = codificar(dst, [&](float *o, int m) {
        int h = 0;
        while (h < m) {
            if (q == B) {
                if (fread(y, sizeof y, 1, f.get()) != 1) break;
                for (int i = 0; i < B; i++) {
                    L[i] = ins * y[i][0] + can * (y[i][2] - y[i][0]) + vo * y[i][4];
                    R[i] = ins * y[i][1] + can * (y[i][3] - y[i][1]) + vo * y[i][5];
                }
                lim.correr(L, R);
                q = 0;
            }
            for (; q < B && h < m; q++, h++) { o[h * 2] = L[q]; o[h * 2 + 1] = R[q]; }
        }
        return h;
    });
    snprintf(msg, 200, "%s", e.c_str());
    return e.empty();
}

static Prueba prueba;
API void k_prueba(const double *sig, int64_t n, float *rec) {
    auto &m = M();
    m.cal = nullptr;
    if (!sig) return;
    m.play = false;
    prueba.sig = sig; prueba.n = n; prueba.rec = rec; prueba.pos = 0;
    m.cal = &prueba;
}
// Lo último que salió por el parlante y lo que entró por el micrófono, para medir cuánto tarda en volver
API int k_tramo(float *sale, float *entra, int n) {
    auto &m = M();
    const int64_t a = m.hw - B - n;
    if (a <= 0 || n > RSZ - 48000) return 0;
    for (int i = 0; i < n; i++) {
        const int64_t q = (a + i) & (RSZ - 1);
        sale[i] = m.hist[0][q] + m.hist[1][q]; entra[i] = m.capt[q];
    }
    return (int)std::min<int64_t>(a, INT32_MAX);
}
API int k_canal(float *der, int64_t a, int n) {              // solo en pruebas: el canal derecho del mismo tramo
    auto &m = M();
    for (int i = 0; i < n; i++) der[i] = m.hist[1][(a + i) & (RSZ - 1)];
    return n;
}
API int k_probando() { return M().cal.load() != nullptr; }

// 0 posición, 1 suena, 2..5 niveles, 6 pico, 7 cortes, 8 carga, 9 retardo (muestras), 10 faltantes, 11 fin, 12 roto, 13 micrófono, 14 colchón
API int k_estado(double *o, double *fr, int max) {
    auto &m = M();
    o[0] = std::max(0.0, m.pos.load() / (double)FS - m.outlat); o[1] = m.play;
    o[2] = m.v.st[0]; o[3] = m.v.st[1]; o[4] = m.v.st[4]; o[5] = m.v.st[10];
    o[6] = m.pk; o[7] = m.xr; o[8] = m.carga; o[9] = m.lat(); o[10] = m.under;
    o[11] = m.fin.exchange(false); o[12] = m.roto; o[13] = m.con_mic; o[14] = m.fill;
    int n = 0;
    Trama t;
    while (n < max && m.tramas.saca(t)) memcpy(fr + 19 * n++, t.d, sizeof t.d);
    return n;
}

// --- piezas sueltas: análisis de la canción, calibración y pruebas -------------
API void k_yin(const double *h, double thr, double *f, double *c) { yin(h, thr, f, c); }

API void k_saliencia(const double *mag, int nf, int nb, double hz, double *out) {
    static const double wt[11] = {0, 1, .85, .72, .61, .52, .44, .37, .32, .27, .23};
    const int NPP = 240;
    for (int f = 0; f < nf; f++) {
        const double *m = mag + (size_t)f * nb;
        double *o = out + (size_t)f * NPP, mx = 0;
        for (int k = 8; k < nb - 1; k++) mx = std::max(mx, m[k]);
        if (mx < 1e-4) continue;
        for (int k = 8; k < nb - 1; k++) {
            double v = m[k];
            if (!(v > m[k - 1] && v >= m[k + 1] && v > mx * .012)) continue;
            double a = log(m[k - 1] + 1e-9), b = log(v + 1e-9), c = log(m[k + 1] + 1e-9), d = a - 2 * b + c;
            double s = d < -1e-9 ? .5 * (a - c) / d : 0, fr = (k + s) * hz, amp = pow(v, .55);
            for (int h = 1; h < 11; h++) {
                double p = 60 * log2(fr / h / 73.4162);
                if (p < 0) break;
                if (p > NPP + 3) continue;
                int i0 = (int)nearbyint(p);
                for (int i = std::max(0, i0 - 3); i < std::min(NPP, i0 + 4); i++) {
                    double x = (i - p) / 3.5;
                    if (fabs(x) < 1) { double w = cos(x * PI / 2); o[i] += wt[h] * amp * w * w; }
                }
            }
        }
    }
}

API void k_viterbi(const double *S, int nf, int n, double jump, int64_t *path) {
    std::vector<int16_t> back((size_t)nf * n);
    std::vector<double> cur(S, S + n), nxt(n);
    for (int f = 1; f < nf; f++) {
        int bi = (int)(std::max_element(cur.begin(), cur.end()) - cur.begin());
        double far = cur[bi] - jump, mx = -1e300;
        for (int i = 0; i < n; i++) {
            double b = far;
            int bj = bi;
            for (int j = std::max(0, i - 9); j < std::min(n, i + 10); j++) {
                double v = cur[j] - .035 * abs(i - j);
                if (v > b) { b = v; bj = j; }
            }
            nxt[i] = b + S[(size_t)f * n + i];
            back[(size_t)f * n + i] = (int16_t)bj;
            mx = std::max(mx, nxt[i]);
        }
        for (int i = 0; i < n; i++) nxt[i] -= mx;
        cur.swap(nxt);
    }
    path[nf - 1] = std::max_element(cur.begin(), cur.end()) - cur.begin();
    for (int f = nf - 1; f > 0; f--) path[f - 1] = back[(size_t)f * n + path[f]];
}

// Repite una grabación por la cadena del juego, para calibrar. o: por bloque, si midió y los valores 1, 4 y 5 del estado
API void k_repetir(const double *p, const double *x, int64_t n, double *o) {
    auto h = std::make_unique<Voz>();
    Voz &v = *h;
    memcpy(v.p, p, sizeof v.p);
    v.coefs();
    float a[B], b[B] = {0}, d[B];
    const float *q[2] = {b, b};
    for (int64_t k = 0; k < n; k++, o += 4) {
        for (int i = 0; i < B; i++) a[i] = (float)x[k * B + i];
        o[0] = v.correr(a, q, -1, d);
        o[1] = v.st[1]; o[2] = v.st[4]; o[3] = v.st[5];
    }
}

API void *kt_voz() { return new Voz; }                        // solo para comparar con la versión de Windows
API void kt_pistas(void *h, double *o) { Voz &v = *(Voz *)h; o[0] = v.arm; memcpy(o + 1, v.tim, sizeof v.tim); o[14] = v.st[19]; }
API double kt_eco(void *h) { return ((Voz *)h)->eco(); }
API int kt_verde(void *h) { return ((Voz *)h)->verde; }
API int kt_correr(void *h, const double *p, const double *x, const double *r, double tg, double *y, double *st) {
    Voz &v = *(Voz *)h;
    memcpy(v.p, p, sizeof v.p);
    v.coefs();
    float a[B], b[2][B], d[B];
    for (int i = 0; i < B; i++) { a[i] = (float)x[i]; b[0][i] = (float)r[i]; b[1][i] = (float)r[B + i]; }
    const float *q[2] = {b[0], b[1]};
    int f = v.correr(a, q, tg, d);
    for (int i = 0; i < B; i++) y[i] = d[i];
    memcpy(st, v.st, sizeof v.st);
    return f;
}
