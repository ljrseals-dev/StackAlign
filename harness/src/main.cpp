#include "checks.hpp"
#include "baseline.hpp"
#include "report.hpp"
#include "util.hpp"
#include <iostream>
#include <cstdlib>
namespace {
int verdict_code(const std::string&v){return v=="Aligned"?0:v=="Conditionally Aligned"?1:2;}
}
int main(int argc,char**argv){
 std::string out="stackalign-evidence",web="/var/www/ljrseals-dev",ftp="/srv/ljrseals-dev-ftp",vsftpd="/etc/vsftpd.conf",baseline;
 for(int i=1;i<argc;++i){std::string a=argv[i];auto val=[&](){if(i+1>=argc){std::cerr<<"missing value for "<<a<<"\n";std::exit(2);}return std::string(argv[++i]);};
 if(a=="--out")out=val();else if(a=="--web-root")web=val();else if(a=="--ftp-root")ftp=val();else if(a=="--vsftpd-conf")vsftpd=val();else if(a=="--assert-baseline")baseline=val();else if(a=="--help"){std::cout<<"StackAlign Harness C++ foundation (not parity complete)\n";return 0;}else{std::cerr<<"unknown option: "<<a<<"\n";return 2;}}
 sa::Report R;sa::Evidence E(out);
 sa::check_nginx(R,E,web,ftp);sa::check_fail2ban(R,E);sa::check_vsftpd(R,E,vsftpd);sa::check_firewall(R,E);sa::check_filesystem(R,E,web,ftp);sa::check_observability(R,E);
 sa::write_file(out+"/manifest.json",sa::manifest_json(E.items()));
 sa::write_file(out+"/report.json",sa::report_json(R,E.items()));
 std::cout<<"VERDICT: "<<R.verdict()<<"\nC++ check modules: foundation only; no parity claim.\n";
 if(!baseline.empty()){auto d=sa::diff_against_baseline(baseline,R);if(d.regressed){std::cerr<<"REGRESSION against baseline "<<baseline<<":\n";for(auto&s:d.details)std::cerr<<"  - "<<s<<"\n";return 3;}std::cerr<<"No regression against baseline "<<baseline<<".\n";}
 return verdict_code(R.verdict());
}
