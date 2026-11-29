#include "json_writer.hpp"
#include "util.hpp"
namespace sa {std::string json_quote(const std::string&s){return "\""+jesc(s)+"\"";}}
