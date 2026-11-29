#include "evidence.hpp"
#include "util.hpp"
#include <fstream>
namespace sa {
Evidence::Evidence(std::string d):dir_(std::move(d)){ ensure_dir(dir_); }
std::string Evidence::add(const std::string& label,const std::string& content,const std::string& source){
 std::string fn=sanitize(label)+".txt"; write_file(dir_+"/"+fn,content);
 items_[label]={source,fn,sha256(content),timestamp_local()}; return content;
}
}
