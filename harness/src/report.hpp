#pragma once
#include "evidence.hpp"
#include <string>
#include <vector>
#include <map>
namespace sa {
struct Finding { std::string id,layer,type,severity,key,evidence,detail,remediation,validate; };
struct Gap { std::string layer,missing,inspect; };
struct Report {
 std::vector<Finding> findings; std::vector<Gap> insufficient; std::vector<std::string> passed;
 void add(std::string layer,std::string type,std::string severity,std::string key,std::string evidence,std::string detail,std::string remediation,std::string validate);
 void need(std::string layer,std::string missing,std::string inspect);
 void ok(std::string message);
 std::string verdict() const;
};
std::string report_json(const Report& r,const std::map<std::string,EvidenceItem>& ev);
std::string manifest_json(const std::map<std::string,EvidenceItem>& ev);
}
