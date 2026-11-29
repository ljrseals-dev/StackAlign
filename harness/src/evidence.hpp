#pragma once
#include <map>
#include <string>
namespace sa {
struct EvidenceItem { std::string source, file, sha256, captured; };
class Evidence {
 public:
  explicit Evidence(std::string directory);
  std::string add(const std::string& label,const std::string& content,const std::string& source);
  const std::map<std::string,EvidenceItem>& items() const { return items_; }
 private: std::string dir_; std::map<std::string,EvidenceItem> items_;
};
}
