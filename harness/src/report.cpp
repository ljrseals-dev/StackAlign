#include "report.hpp"
#include "util.hpp"
#include <string>

namespace sa {
void Report::add(std::string l, std::string t, std::string s, std::string k,
                 std::string e, std::string d, std::string f, std::string v) {
    const std::string id = std::string("F-") +
        (findings.size() < 9 ? "0" : "") + std::to_string(findings.size() + 1);
    findings.push_back({id, std::move(l), std::move(t), std::move(s),
                        std::move(k), std::move(e), std::move(d),
                        std::move(f), std::move(v)});
}
void Report::need(std::string l, std::string m, std::string i) {
    insufficient.push_back({std::move(l), std::move(m), std::move(i)});
}
void Report::ok(std::string m) {
    passed.push_back(std::move(m));
}
std::string Report::verdict() const {
    for (const auto& f : findings)
        if (f.severity == "critical") return "Misaligned";
    if (!findings.empty() || !insufficient.empty()) return "Conditionally Aligned";
    return "Aligned";
}
std::string report_json(const Report& r, const std::map<std::string, EvidenceItem>& ev) {
    std::string out = "{\n  \"verdict\": \"" + jesc(r.verdict()) + "\",\n  \"findings\": [";
    for (size_t i = 0; i < r.findings.size(); ++i) {
        const auto& f = r.findings[i];
        if (i) out += ",";
        out += "\n    {\"id\":\"" + jesc(f.id) + "\",\"layer\":\"" + jesc(f.layer) +
               "\",\"type\":\"" + jesc(f.type) + "\",\"severity\":\"" + jesc(f.severity) +
               "\",\"key\":\"" + jesc(f.key) + "\",\"evidence\":\"" + jesc(f.evidence) +
               "\",\"detail\":\"" + jesc(f.detail) + "\",\"remediation\":\"" +
               jesc(f.remediation) + "\",\"validate\":\"" + jesc(f.validate) + "\"}";
    }
    out += "\n  ],\n  \"insufficient_evidence\": [";
    for (size_t i = 0; i < r.insufficient.size(); ++i) {
        const auto& g = r.insufficient[i];
        if (i) out += ",";
        out += "\n    {\"layer\":\"" + jesc(g.layer) + "\",\"missing\":\"" +
               jesc(g.missing) + "\",\"inspect\":\"" + jesc(g.inspect) + "\"}";
    }
    out += "\n  ],\n  \"passed\": [";
    for (size_t i = 0; i < r.passed.size(); ++i) {
        if (i) out += ",";
        out += "\"" + jesc(r.passed[i]) + "\"";
    }
    out += "],\n  \"evidence\": " + manifest_json(ev) + "}\n";
    return out;
}
std::string manifest_json(const std::map<std::string, EvidenceItem>& ev) {
    std::string out = "{\n";
    size_t n = 0;
    for (const auto& item : ev) {
        const auto& label = item.first;
        const auto& value = item.second;
        out += "  \"" + jesc(label) + "\": {\"source\":\"" + jesc(value.source) +
               "\",\"file\":\"" + jesc(value.file) + "\",\"sha256\":\"" +
               jesc(value.sha256) + "\",\"captured\":\"" + jesc(value.captured) + "\"}";
        if (++n < ev.size()) out += ",";
        out += "\n";
    }
    out += "}\n";
    return out;
}
}
