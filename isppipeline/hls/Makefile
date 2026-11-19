CXX ?= g++
CXXFLAGS ?= -std=c++17 -O2 -Wall -Wextra -Werror -Wno-unknown-pragmas -Iinclude -Itests
PYTHON ?= python3

.PHONY: csim verify golden cross-check default-isp-csim default-isp-verify lowlight-isp-csim lowlight-isp-verify verify-new-arms

csim: build/dfxisp_csim
	./build/dfxisp_csim

build:
	mkdir -p $@

build/dfxisp_csim: src/dfxisp_accel.cpp tests/test_dfxisp_csim.cpp include/dfxisp_accel.hpp include/checker.hpp tests/golden_csv.hpp | build
	$(CXX) $(CXXFLAGS) $(filter %.cpp,$^) -o $@

build/default_isp_csim: src/default_isp.cpp tests/test_default_isp_csim.cpp include/default_isp.hpp tests/golden_csv.hpp | build
	$(CXX) $(CXXFLAGS) $(filter %.cpp,$^) -o $@

build/lowlight_isp_csim: src/lowlight_isp.cpp tests/test_lowlight_isp_csim.cpp include/lowlight_isp.hpp tests/golden_csv.hpp | build
	$(CXX) $(CXXFLAGS) $(filter %.cpp,$^) -o $@

golden:
	$(PYTHON) tools/gen_golden_vectors.py --out tests/golden_vectors.csv

cross-check:
	cd tools && $(PYTHON) verify_binning_cross_check.py
	cd tools && $(PYTHON) verify_demosaic_bilinear_cross_check.py

verify: golden
	$(MAKE) csim cross-check

default-isp-csim: build/default_isp_csim
	./build/default_isp_csim tests/default_isp_golden_vectors.csv

default-isp-verify:
	$(PYTHON) ../sw/gen_default_isp_golden.py --out tests/default_isp_golden_vectors.csv
	$(MAKE) default-isp-csim

lowlight-isp-csim: build/lowlight_isp_csim
	./build/lowlight_isp_csim tests/lowlight_isp_golden_vectors.csv

lowlight-isp-verify:
	$(PYTHON) ../sw/gen_lowlight_isp_golden.py --out tests/lowlight_isp_golden_vectors.csv
	$(MAKE) lowlight-isp-csim

verify-new-arms:
	cd ../sw && $(PYTHON) verify_new_arm_pipelines.py
