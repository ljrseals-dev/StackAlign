#include "json_reader.hpp"
#include <cctype>
#include <stdexcept>
namespace sa::minijson {
static void ws(const std::string&s,size_t&i){while(i<s.size()&&std::isspace((unsigned char)s[i]))++i;}
static std::string str(const std::string&s,size_t&i){if(i>=s.size()||s[i]!='"')throw std::runtime_error("expected JSON string");++i;std::string o;while(i<s.size()){char c=s[i++];if(c=='"')return o;if(c!='\\'){o+=c;continue;}if(i>=s.size())throw std::runtime_error("truncated escape");char e=s[i++];switch(e){case '"':case '\\':case '/':o+=e;break;case 'n':o+='\n';break;case 'r':o+='\r';break;case 't':o+='\t';break;case 'b':o+='\b';break;case 'f':o+='\f';break;case 'u':if(i+4>s.size())throw std::runtime_error("truncated unicode");i+=4;o+='?';break;default:throw std::runtime_error("bad escape");}}throw std::runtime_error("unterminated string");}
Value parse_value(const std::string&s,size_t&i){ws(s,i);if(i>=s.size())throw std::runtime_error("unexpected EOF");Value v;char c=s[i];
if(c=='{'){++i;v.kind=Value::Obj;v.obj=std::make_shared<Object>();ws(s,i);if(i<s.size()&&s[i]=='}'){++i;return v;}while(true){ws(s,i);auto k=str(s,i);ws(s,i);if(i>=s.size()||s[i++]!=':')throw std::runtime_error("expected colon");(*v.obj)[k]=parse_value(s,i);ws(s,i);if(i<s.size()&&s[i]==','){++i;continue;}if(i<s.size()&&s[i]=='}'){++i;break;}throw std::runtime_error("expected object delimiter");}}
else if(c=='['){++i;v.kind=Value::Arr;v.arr=std::make_shared<Array>();ws(s,i);if(i<s.size()&&s[i]==']'){++i;return v;}while(true){v.arr->push_back(parse_value(s,i));ws(s,i);if(i<s.size()&&s[i]==','){++i;continue;}if(i<s.size()&&s[i]==']'){++i;break;}throw std::runtime_error("expected array delimiter");}}
else if(c=='"'){v.kind=Value::Str;v.s=str(s,i);}
else if(s.compare(i,4,"true")==0){v.kind=Value::Bool;v.b=true;i+=4;}
else if(s.compare(i,5,"false")==0){v.kind=Value::Bool;v.b=false;i+=5;}
else if(s.compare(i,4,"null")==0){i+=4;}
else{size_t a=i;while(i<s.size()&&(std::isdigit((unsigned char)s[i])||s[i]=='-'||s[i]=='+'||s[i]=='.'||s[i]=='e'||s[i]=='E'))++i;if(a==i)throw std::runtime_error("invalid value");v.kind=Value::Num;v.s=s.substr(a,i-a);}
return v;}
Value Parser::parse(){return parse_value(src,i);}
Value parse(const std::string&s){size_t i=0;auto v=parse_value(s,i);ws(s,i);if(i!=s.size())throw std::runtime_error("trailing JSON");return v;}
}
