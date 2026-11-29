#include "util.hpp"
#include <fstream>
#include <sstream>
#include <ctime>
#include <iomanip>
#include <filesystem>
#include <openssl/sha.h>
#include <cstdio>
#include <array>
#include <fnmatch.h>

namespace sa {
std::string read_file(const std::string& p) {
    std::ifstream f(p);
    if (!f) return {};
    std::ostringstream s;
    s << f.rdbuf();
    return s.str();
}
bool write_file(const std::string& p, const std::string& d) {
    std::ofstream f(p);
    if (!f) return false;
    f << d;
    return static_cast<bool>(f);
}
void ensure_dir(const std::string& p) {
    std::filesystem::create_directories(p);
}
std::string sanitize(const std::string& s) {
    std::string o;
    for (char c : s) {
        const bool safe = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
                          (c >= '0' && c <= '9') || c == '.' || c == '_' || c == '-';
        o += safe ? c : '_';
    }
    return o;
}
std::string sha256(const std::string& d) {
    unsigned char h[SHA256_DIGEST_LENGTH];
    SHA256(reinterpret_cast<const unsigned char*>(d.data()), d.size(), h);
    std::ostringstream o;
    for (unsigned char c : h)
        o << std::hex << std::setw(2) << std::setfill('0') << static_cast<int>(c);
    return o.str();
}
std::string timestamp_local() {
    const auto t = std::time(nullptr);
    std::tm tm{};
    localtime_r(&t, &tm);
    char b[32];
    std::strftime(b, sizeof(b), "%Y-%m-%dT%H:%M:%S%z", &tm);
    return b;
}
std::string jesc(const std::string& s) {
    std::string o;
    for (unsigned char c : s) {
        switch (c) {
            case '"': o += "\\\""; break;
            case '\\': o += "\\\\"; break;
            case '\b': o += "\\b"; break;
            case '\f': o += "\\f"; break;
            case '\n': o += "\\n"; break;
            case '\r': o += "\\r"; break;
            case '\t': o += "\\t"; break;
            default:
                if (c < 0x20) {
                    char b[7];
                    std::snprintf(b, sizeof(b), "\\u%04x", static_cast<unsigned int>(c));
                    o += b;
                } else {
                    o += static_cast<char>(c);
                }
        }
    }
    return o;
}
std::string sh(const std::string& cmd, int timeout) {
    (void)timeout;
    std::array<char, 256> b{};
    std::string out;
    FILE* p = popen(cmd.c_str(), "r");
    if (!p) return {};
    while (fgets(b.data(), static_cast<int>(b.size()), p)) out += b.data();
    pclose(p);
    return out;
}
bool glob_match(const std::string& p, const std::string& t) {
    return fnmatch(p.c_str(), t.c_str(), 0) == 0;
}
}
