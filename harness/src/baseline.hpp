#pragma once
#include "report.hpp"
namespace sa {
struct BaselineDiff { bool regressed=false; std::vector<std::string> details; };
BaselineDiff diff_against_baseline(const std::string& baseline_json_path,const Report& current);
}
