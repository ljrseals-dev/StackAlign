#include "checks.hpp"
#include "util.hpp"
#include <regex>
#include <string>
#include <vector>

namespace sa {
namespace {
std::string trim_copy(const std::string& value) {
    const auto first = value.find_first_not_of(" \t\r\n");
    if (first == std::string::npos) return {};
    const auto last = value.find_last_not_of(" \t\r\n");
    return value.substr(first, last - first + 1);
}
} // namespace

void check_fail2ban(Report& report, Evidence& evidence) {
    // Query only fixed commands and allowlisted jail names. Never interpolate
    // untrusted daemon output into the shell-based command helper.
    const std::string status = sh("fail2ban-client status", 10);
    if (status.empty() || status.find("Jail list") == std::string::npos) {
        report.need("fail2ban",
                    "fail2ban-client status failed (not running / not root)",
                    "systemctl status fail2ban");
        return;
    }
    evidence.add("fail2ban-status", status, "fail2ban-client status");

    const std::regex list_re("Jail list:[ \t]*([^\r\n]*)");
    std::smatch match;
    if (!std::regex_search(status, match, list_re)) {
        report.need("fail2ban", "could not parse running jail list",
                    "fail2ban-client status");
        return;
    }
    std::vector<std::string> jails;
    const std::string list = match[1].str();
    size_t start = 0;
    while (start <= list.size()) {
        const size_t comma = list.find(',', start);
        const std::string name = trim_copy(list.substr(
            start, comma == std::string::npos ? std::string::npos : comma - start));
        if (!name.empty()) jails.push_back(name);
        if (comma == std::string::npos) break;
        start = comma + 1;
    }

    const struct RequiredJail { const char* name; const char* severity; } required[] = {
        {"sshd", "high"},
        {"nginx-http-auth", "medium"},
        {"nginx-limit-req", "medium"},
        {"vsftpd", "high"}
    };
    for (const auto& item : required) {
        bool found = false;
        for (const auto& jail : jails) found = found || jail == item.name;
        if (!found) {
            report.add("fail2ban", "misalignment", item.severity,
                       std::string("jail [") + item.name + "]", "fail2ban-status",
                       std::string("Jail ") + item.name + " is not running.",
                       "enabled = true in jail.local, then restart",
                       std::string("fail2ban-client status ") + item.name);
        }
    }

    // Record settings only for the fixed allowlist; this avoids shell
    // injection through a jail name supplied by command output.
    for (const auto& item : required) {
        bool found = false;
        for (const auto& jail : jails) found = found || jail == item.name;
        if (!found) continue;
        const std::string jail = item.name;
        const std::string prefix = "fail2ban-jail-" + sanitize(jail);
        std::string settings = "{\n";
        const char* keys[] = {"logpath", "maxretry", "findtime", "bantime", "actions"};
        for (size_t i = 0; i < sizeof(keys) / sizeof(keys[0]); ++i) {
            const std::string command = std::string("fail2ban-client get ") +
                                        jail + " " + keys[i];
            const std::string value = sh(command, 10);
            settings += "  \"" + std::string(keys[i]) + "\": \"" +
                        jesc(trim_copy(value)) + "\"";
            settings += (i + 1 == sizeof(keys) / sizeof(keys[0])) ? "\n" : ",\n";
        }
        settings += "}";
        evidence.add(prefix, settings, "fail2ban-client get " + jail + " ...");
    }

    report.need("fail2ban",
                "nginx-limit-req filter/logpath and rate-threshold correlation is not ported",
                "compare nginx error_log and limit_req_log_level with fail2ban-client get nginx-limit-req logpath/maxretry/findtime");
    report.need("fail2ban",
                "jail action/backend and live ban enforcement are not verified",
                "inspect fail2ban-client get <jail> actions and verify the matching iptables/nftables chain");
}
} // namespace sa
