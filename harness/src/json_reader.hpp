#pragma once
#include <string>
#include <map>
#include <vector>
#include <memory>
namespace sa::minijson {
struct Value; using Object=std::map<std::string,Value>;using Array=std::vector<Value>;
struct Value {enum Kind{Null,Str,Num,Bool,Obj,Arr}kind=Null;std::string s;double n=0;bool b=false;std::shared_ptr<Object>obj;std::shared_ptr<Array>arr;};
struct Parser {const std::string&src;size_t i=0;explicit Parser(const std::string&v):src(v){} Value parse();};
Value parse(const std::string& s);
}
