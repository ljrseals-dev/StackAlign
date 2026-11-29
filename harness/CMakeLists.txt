cmake_minimum_required(VERSION 3.16)
project(StackAlignHarnessCpp LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
add_executable(stackalign-harness
  src/main.cpp src/evidence.cpp src/report.cpp src/util.cpp src/baseline.cpp
  src/json_writer.cpp src/json_reader.cpp src/checks_nginx.cpp src/checks_vsftpd.cpp
  src/checks_fail2ban.cpp src/checks_firewall.cpp src/checks_filesystem.cpp
  src/checks_observability.cpp)
target_include_directories(stackalign-harness PRIVATE src)
find_package(OpenSSL REQUIRED)
target_link_libraries(stackalign-harness PRIVATE OpenSSL::Crypto)
target_compile_options(stackalign-harness PRIVATE -Wall -Wextra -Wpedantic)
