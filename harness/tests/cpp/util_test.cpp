// Standalone checks for src/util.cpp: SHA-256 vectors, no-shell execution, timeout.
#include "util.hpp"
#include <chrono>
#include <cstdio>
#include <string>
static int failures = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); ++failures; } } while (0)
int main() {
 CHECK(sa::sha256("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
 CHECK(sa::sha256("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
 CHECK(sa::sha256("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq") == "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
 CHECK(sa::sha256(std::string(1000, 'a')) == "41edece42d63e8d9bf515a9ba6932e1c20cbc9f5a5d134645adb5db1b9737ea3");
 CHECK(sa::run_argv({"echo","hi"},5) == "hi\n");
 CHECK(sa::sh("echo a; echo b",5).empty());
 CHECK(sa::run_argv({"echo","a; echo b"},5) == "a; echo b\n");
 auto t0=std::chrono::steady_clock::now();
 CHECK(sa::run_argv({"sleep","30"},1).empty());
 auto secs=std::chrono::duration_cast<std::chrono::seconds>(std::chrono::steady_clock::now()-t0).count();
 CHECK(secs<5);
 CHECK(sa::run_argv({"definitely-not-a-real-binary-xyz"},2).empty());
 std::puts(failures?"util_test: FAILED":"util_test: OK");
 return failures?1:0;
}
