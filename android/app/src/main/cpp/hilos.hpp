// Reparte un trabajo entre los núcleos.
#pragma once
#include <algorithm>
#include <atomic>
#include <thread>
#include <vector>
#ifdef __ANDROID__
#include <sys/resource.h>
#endif

template <class F> static void reparte(int n, F f, int hilos = 0) {      // f(i) para i en 0..n-1, en paralelo
    int h = hilos ? hilos : std::min(8, std::max(1, (int)std::thread::hardware_concurrency()));
    h = std::min(h, n);
    std::atomic<int> k{0};
    auto va = [&](bool propio) {
#ifdef __ANDROID__
        if (propio) setpriority(PRIO_PROCESS, 0, hilos ? 10 : 0);         // con la canción sonando, que no moleste al audio
#endif
        (void)propio;
        for (int i; (i = k++) < n;) f(i);
    };
    std::vector<std::thread> t;
    for (int i = 1; i < h; i++) t.emplace_back(va, true);
    if (hilos) { t.emplace_back(va, true); } else va(false);
    for (auto &x : t) x.join();
}
