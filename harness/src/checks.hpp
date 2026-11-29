#pragma once
#include "report.hpp"
#include "evidence.hpp"
namespace sa {
void check_nginx(Report&,Evidence&,const std::string&web_root,const std::string&ftp_root);
void check_vsftpd(Report&,Evidence&,const std::string&config_path);
void check_fail2ban(Report&,Evidence&);
void check_firewall(Report&,Evidence&);
void check_filesystem(Report&,Evidence&,const std::string&web_root,const std::string&ftp_root);
void check_observability(Report&,Evidence&);
}
