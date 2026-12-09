// magziro-sysstat — лёгкий демон статистики для Quickshell.
// Раз в N мс печатает одну JSON-строку: {"cpu":12,"ram":43,"temp":51}
//   cpu  — загрузка процессора, %
//   ram  — занятая память, %
//   temp — температура, °C (-1, если датчика нет)
// Использование: magziro-sysstat [интервал_мс]   (по умолчанию 2000)
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <thread>

namespace fs = std::filesystem;

struct CpuTimes {
    std::uint64_t idle = 0, total = 0;
};

static bool read_cpu(CpuTimes &out) {
    std::ifstream f("/proc/stat");
    std::string tag;
    if (!(f >> tag) || tag != "cpu") return false;
    std::uint64_t v[8] = {0};
    for (auto &x : v) f >> x;  // user nice system idle iowait irq softirq steal
    out.idle = v[3] + v[4];
    for (auto x : v) out.total += x;
    return true;
}

static int ram_percent() {
    std::ifstream f("/proc/meminfo");
    std::string key;
    std::uint64_t val, total = 0, avail = 0;
    std::string unit;
    while (f >> key >> val >> unit) {
        if (key == "MemTotal:") total = val;
        else if (key == "MemAvailable:") avail = val;
        if (total && avail) break;
    }
    if (!total) return 0;
    return static_cast<int>((total - avail) * 100 / total);
}

static int temp_celsius() {
    std::error_code ec;
    int best = -1;
    for (const auto &e : fs::directory_iterator("/sys/class/thermal", ec)) {
        if (e.path().filename().string().rfind("thermal_zone", 0) != 0) continue;
        std::ifstream f(e.path() / "temp");
        long milli = 0;
        if (f >> milli && milli / 1000 > best) best = static_cast<int>(milli / 1000);
    }
    return best;
}

int main(int argc, char **argv) {
    int interval = 2000;
    if (argc > 1) interval = std::max(200, std::atoi(argv[1]));
    CpuTimes prev;
    read_cpu(prev);
    for (;;) {
        std::this_thread::sleep_for(std::chrono::milliseconds(interval));
        CpuTimes cur;
        if (!read_cpu(cur)) return 1;
        std::uint64_t dt = cur.total - prev.total, di = cur.idle - prev.idle;
        int cpu = dt ? static_cast<int>((dt - di) * 100 / dt) : 0;
        prev = cur;
        std::printf("{\"cpu\":%d,\"ram\":%d,\"temp\":%d}\n", cpu, ram_percent(), temp_celsius());
        std::fflush(stdout);  // Quickshell читает построчно
    }
}
