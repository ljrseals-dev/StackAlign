#pragma once
#include <string>
#include <vector>
namespace sa {
std::string read_file(const std::string& path);
bool write_file(const std::string& path,const std::string& data);
void ensure_dir(const std::string& path);
std::string sanitize(const std::string& s);
std::string sha256(const std::string& data);
std::string timestamp_local();
std::string jesc(const std::string& s);
std::string run_argv(const std::vector<std::string>& argv,int timeout_seconds=30);
std::string sh(const std::string& command,int timeout_seconds=30);
bool glob_match(const std::string& pattern,const std::string& text);
}
