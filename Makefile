PYTHON ?= python3

.PHONY: demo test

demo:
	$(PYTHON) examples/pc_demo.py

test:
	$(MAKE) -C isppipeline/hls PYTHON="$(PYTHON)" verify default-isp-verify lowlight-isp-verify verify-new-arms
	$(PYTHON) -m unittest discover -s board/tests
	$(PYTHON) isppipeline/hls/tools/build_hw_dataset.py --selftest
