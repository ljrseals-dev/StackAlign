#include "util.hpp"
#include <fstream>
#include <sstream>
#include <ctime>
#include <iomanip>
#include <filesystem>
#include <cstdint>
#include <vector>
#include <unistd.h>
#include <poll.h>
#include <signal.h>
#include <sys/wait.h>
#include <chrono>
#include <cstdio>
#include <cerrno>
#include <fnmatch.h>
namespace sa {
std::string read_file(const std::string& p){std::ifstream f(p);if(!f)return{};std::ostringstream s;s<<f.rdbuf();return s.str();}
bool write_file(const std::string&p,const std::string&d){std::ofstream f(p);if(!f)return false;f<<d;return bool(f);}
void ensure_dir(const std::string&p){std::filesystem::create_directories(p);}
std::string sanitize(const std::string&s){std::string o;for(char c:s){bool q=(c>='A'&&c<='Z')||(c>='a'&&c<='z')||(c>='0'&&c<='9')||c=='.'||c=='_'||c=='-';o+=q?c:'_';}return o;}
namespace { uint32_t rr(uint32_t x,unsigned n){return(x>>n)|(x<<(32-n));} }
std::string sha256(const std::string&d){
static const uint32_t K[64]={0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
uint32_t h[8]={0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};std::string m=d;uint64_t bits=uint64_t(d.size())*8;m.push_back(char(0x80));while(m.size()%64!=56)m.push_back('\0');for(int i=7;i>=0;--i)m.push_back(char((bits>>(i*8))&255));
for(size_t o=0;o<m.size();o+=64){uint32_t w[64];for(int i=0;i<16;++i){auto*q=reinterpret_cast<const unsigned char*>(m.data())+o+i*4;w[i]=(uint32_t(q[0])<<24)|(uint32_t(q[1])<<16)|(uint32_t(q[2])<<8)|q[3];}for(int i=16;i<64;++i){uint32_t a=rr(w[i-15],7)^rr(w[i-15],18)^(w[i-15]>>3),b=rr(w[i-2],17)^rr(w[i-2],19)^(w[i-2]>>10);w[i]=w[i-16]+a+w[i-7]+b;}uint32_t a=h[0],b=h[1],c=h[2],e=h[4],f=h[5],g=h[6],z=h[7],dd=h[3];for(int i=0;i<64;++i){uint32_t s1=rr(e,6)^rr(e,11)^rr(e,25),ch=(e&f)^(~e&g),t1=z+s1+ch+K[i]+w[i],s0=rr(a,2)^rr(a,13)^rr(a,22),maj=(a&b)^(a&c)^(b&c),t2=s0+maj;z=g;g=f;f=e;e=dd+t1;dd=c;c=b;b=a;a=t1+t2;}h[0]+=a;h[1]+=b;h[2]+=c;h[3]+=dd;h[4]+=e;h[5]+=f;h[6]+=g;h[7]+=z;}
std::ostringstream o;for(uint32_t x:h)o<<std::hex<<std::setw(8)<<std::setfill('0')<<x;return o.str();}
std::string timestamp_local(){auto t=std::time(nullptr);std::tm tm{};localtime_r(&t,&tm);char b[32];std::strftime(b,sizeof(b),"%Y-%m-%dT%H:%M:%S%z",&tm);return b;}
std::string jesc(const std::string&s){std::string o;for(unsigned char c:s){switch(c){case '"':o+="\\\"";break;case '\\':o+="\\\\";
break;case '\b':o+="\\b";break;case '\f':o+="\\f";break;case '\n':o+="\\n";break;case '\r':o+="\\r";break;case '\t':o+="\\t";break;default:if(c<32){char b[7];std::snprintf(b,sizeof(b),"\\u%04x",unsigned(c));o+=b;}else o+=char(c);}}return o;}
std::string run_argv(const std::vector<std::string>&v,int sec){if(v.empty()||sec<1)return{};int p[2];if(pipe(p))return{};pid_t pid=fork();if(pid<0){close(p[0]);close(p[1]);return{};}if(pid==0){setpgid(0,0);dup2(p[1],1);close(p[0]);close(p[1]);if(!freopen("/dev/null","r",stdin))_exit(127);if(!freopen("/dev/null","w",stderr))_exit(127);std::vector<char*>a;for(auto&x:v)a.push_back(const_cast<char*>(x.c_str()));a.push_back(nullptr);execvp(a[0],a.data());_exit(127);}close(p[1]);std::string out;char b[4096];auto end=std::chrono::steady_clock::now()+std::chrono::seconds(sec);bool timeout=false;for(;;){auto left=std::chrono::duration_cast<std::chrono::milliseconds>(end-std::chrono::steady_clock::now()).count();if(left<=0){timeout=true;break;}pollfd fd{p[0],POLLIN,0};int r=poll(&fd,1,int(left));if(r<0){if(errno==EINTR)continue;timeout=true;break;}if(!r){timeout=true;break;}ssize_t n=read(p[0],b,sizeof(b));if(n<=0)break;out.append(b,size_t(n));if(out.size()>4*1024*1024){timeout=true;break;}}close(p[0]);if(timeout){kill(-pid,SIGKILL);kill(pid,SIGKILL);}int st=0;waitpid(pid,&st,0);return timeout?std::string{}:out;}
std::string sh(const std::string&cmd,int timeout){std::string bad=";|&$";bad+=char(96);bad+="<>(){}*?\\\"'\n";if(cmd.find_first_of(bad)!=std::string::npos)return{};std::istringstream in(cmd);std::vector<std::string>a;for(std::string t;in>>t;)a.push_back(t);return run_argv(a,timeout);}
bool glob_match(const std::string&p,const std::string&t){return fnmatch(p.c_str(),t.c_str(),0)==0;}
}
