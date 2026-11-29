#!/usr/bin/env python3
"""Compiles and runs the isolated C++ utility checks. This is not auditor parity."""
import shutil, subprocess, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
class TestCppUtil(unittest.TestCase):
 def test_util_helpers(self):
  cxx=shutil.which("g++") or shutil.which("c++") or shutil.which("clang++")
  if not cxx: self.skipTest("no C++ compiler available")
  with tempfile.TemporaryDirectory() as td:
   exe=Path(td)/"util_test"
   build=subprocess.run([cxx,"-std=c++17","-Wall","-Wextra","-I",str(ROOT/"src"),str(ROOT/"tests/cpp/util_test.cpp"),str(ROOT/"src/util.cpp"),"-o",str(exe)],capture_output=True,text=True,timeout=120)
   self.assertEqual(build.returncode,0,build.stderr)
   run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=60)
   self.assertEqual(run.returncode,0,run.stdout+run.stderr)
if __name__=="__main__": unittest.main()
