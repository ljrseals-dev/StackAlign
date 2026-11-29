#include "checks.hpp"
namespace sa {void check_nginx(Report&r,Evidence&,const std::string&,const std::string&){r.need("nginx","C++ nginx checks are not ported yet; no parity claim","nginx -T and config inspection");}}
