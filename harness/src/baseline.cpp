#include "baseline.hpp"
#include "json_reader.hpp"
#include <fstream>
#include <sstream>
#include <tuple>
#include <map>
namespace sa {
static int sev_rank(const std::string&s){if(s=="critical")return 0;if(s=="high")return 1;if(s=="medium")return 2;if(s=="low")return 3;return 4;}
BaselineDiff diff_against_baseline(const std::string&path,const Report&current){
 BaselineDiff out;std::ifstream f(path);if(!f){out.regressed=true;out.details.push_back("baseline not readable: "+path);return out;}
 std::ostringstream ss;ss<<f.rdbuf();minijson::Value root;
 try{root=minijson::parse(ss.str());}catch(const std::exception&e){out.regressed=true;out.details.push_back(std::string("baseline JSON invalid: ")+e.what());return out;}
 if(root.kind!=minijson::Value::Obj||!root.obj){out.regressed=true;out.details.push_back("baseline is not a JSON object: "+path);return out;}
 using Key=std::pair<std::string,std::string>;std::map<Key,int>base,cur;
 auto fi=root.obj->find("findings");
 if(fi!=root.obj->end()&&fi->second.kind==minijson::Value::Arr&&fi->second.arr)for(const auto&v:*fi->second.arr){
  if(v.kind!=minijson::Value::Obj||!v.obj)continue;auto get=[&](const char*k){auto x=v.obj->find(k);return x!=v.obj->end()&&x->second.kind==minijson::Value::Str?x->second.s:std::string();};
  if(get("type")=="insufficient_evidence"||get("key").find("INSUFFICIENT_EVIDENCE")!=std::string::npos)continue;
  Key k{get("layer"),get("key")};int rank=sev_rank(get("severity"));auto it=base.find(k);if(it==base.end()||rank<it->second)base[k]=rank;
 }
 for(const auto&f:current.findings){if(f.type=="insufficient_evidence"||f.key.find("INSUFFICIENT_EVIDENCE")!=std::string::npos)continue;Key k{f.layer,f.key};int rank=sev_rank(f.severity);auto it=cur.find(k);if(it==cur.end()||rank<it->second)cur[k]=rank;}
 for(const auto&[k,s]:cur){auto it=base.find(k);if(it==base.end()){out.regressed=true;out.details.push_back("new finding: ["+k.first+"] "+k.second);}else if(s<it->second){out.regressed=true;out.details.push_back("severity increased: ["+k.first+"] "+k.second);}}
 return out;
}
}
