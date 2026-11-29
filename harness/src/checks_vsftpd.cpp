#include "checks.hpp"
#include "util.hpp"
#include <fstream>
#include <map>
#include <sstream>
#include <string>

namespace sa {
namespace {
std::string trim(const std::string& value) {
    const auto first = value.find_first_not_of(" \t\r\n");
    if (first == std::string::npos) return {};
    const auto last = value.find_last_not_of(" \t\r\n");
    return value.substr(first, last - first + 1);
}

std::map<std::string, std::string> parse_config(const std::string& text) {
    std::map<std::string, std::string> values;
    std::istringstream input(text);
    std::string line;
    while (std::getline(input, line)) {
        line = trim(line);
        if (line.empty() || line[0] == '#') continue;
        const auto split = line.find('=');
        if (split == std::string::npos) continue;
        values[trim(line.substr(0, split))] = trim(line.substr(split + 1));
    }
    return values;
}

bool enabled(const std::map<std::string, std::string>& values,
             const std::string& key, bool default_value = false) {
    const auto found = values.find(key);
    if (found == values.end()) return default_value;
    std::string value = found->second;
    for (char& c : value) {
        if (c >= 'a' && c <= 'z') c = static_cast<char>(c - 'a' + 'A');
    }
    return value == "YES" || value == "TRUE" || value == "1" || value == "ON";
}
} // namespace

void check_vsftpd(Report& report, Evidence& evidence, const std::string& config_path) {
    std::ifstream input(config_path);
    if (!input) {
        report.need("vsftpd",
                    "vsftpd.conf not readable (is vsftpd installed? run as root)",
                    config_path);
        return;
    }
    std::ostringstream contents;
    contents << input.rdbuf();
    const std::string raw = contents.str();
    evidence.add("vsftpd.conf", raw, config_path);
    const auto values = parse_config(raw);

    if (enabled(values, "anonymous_enable", true)) {
        report.add("vsftpd", "misalignment", "high", "anonymous_enable", "vsftpd.conf",
                   "Anonymous FTP is not disabled (vsftpd default is YES).",
                   "anonymous_enable=NO", "grep -E '^anonymous_enable' /etc/vsftpd.conf");
    }
    if (!enabled(values, "ssl_enable")) {
        report.add("vsftpd", "misalignment", "high", "ssl_enable", "vsftpd.conf",
                   "TLS is not enabled; credentials travel in clear.",
                   "ssl_enable=YES with a real cert",
                   "openssl s_client -starttls ftp -connect HOST:21");
    } else {
        for (const auto& key : {"force_local_logins_ssl", "force_local_data_ssl"}) {
            if (!enabled(values, key, true)) {
                report.add("vsftpd", "misalignment", "high", key, "vsftpd.conf",
                           std::string(key) + " is not YES; plaintext fallback allowed.",
                           std::string(key) + "=YES",
                           "attempt a plain ftp login from the admin host; it must be refused");
            }
        }
        const struct { const char* key; bool default_value; } legacy_tls[] = {
            {"ssl_sslv2", false}, {"ssl_sslv3", false},
            {"ssl_tlsv1", true}, {"ssl_tlsv1_1", false}
        };
        for (const auto& item : legacy_tls) {
            if (enabled(values, item.key, item.default_value)) {
                report.add("vsftpd", "misalignment", "medium", item.key, "vsftpd.conf",
                           std::string(item.key) + " not disabled; TLS floor is not 1.2.",
                           std::string(item.key) + "=NO and ssl_tlsv1_2=YES",
                           "openssl s_client -tls1 -starttls ftp -connect HOST:21 (must fail)");
            }
        }
        if (values.find("rsa_cert_file") == values.end()) {
            report.add("vsftpd", "unvalidated_assumption", "medium", "rsa_cert_file",
                       "vsftpd.conf",
                       "No rsa_cert_file set; the distro self-signed default cert is in use.",
                       "point rsa_cert_file/rsa_private_key_file at a real certificate",
                       "openssl s_client -starttls ftp -connect HOST:21 | openssl x509 -noout -issuer");
        }
    }
    if (!enabled(values, "chroot_local_user")) {
        report.add("vsftpd", "misalignment", "high", "chroot_local_user", "vsftpd.conf",
                   "Local users are not chrooted.", "chroot_local_user=YES",
                   "log in and pwd/cd / must stay inside the jail");
    }
    if (enabled(values, "allow_writeable_chroot")) {
        report.add("vsftpd", "safety_risk", "medium", "allow_writeable_chroot", "vsftpd.conf",
                   "Writable chroot root weakens the jail.",
                   "allow_writeable_chroot=NO; use a writable subdirectory",
                   "ls -ld <user chroot root>");
    }

    // The Python oracle correlates log format and logpath with the live
    // Fail2Ban jail. That dependency is not available in this C++ function
    // signature yet, so explicitly preserve the evidence gap.
    report.need("fail2ban",
                "C++ vsftpd-to-Fail2Ban log/jail contract is not implemented",
                "fail2ban-client status vsftpd; compare jail logpath with vsftpd_log_file");
}
} // namespace sa
