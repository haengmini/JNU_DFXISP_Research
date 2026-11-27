SUMMARY = "Vitis AI RunTime"
DESCRIPTION = "Runner is an application level runtime interface for DPU IPs based on XRT. It use XIR subgraph as input, and run it on different targets. There are also emulators implemented with same interface to make debuging eaiser."

require recipes-vitis-ai/vitis-ai-library/vitisai.inc

# 2024.1 edge XRT (2.17.0) dropped the legacy xcl* C API (xclOpen/xclProbe/
# xclIPName2Index/...) that this recipe's default pinned SRCREV of VART 3.5
# still depends on (do_configure fails: "cannot find xclIPName2Index"; the
# do_compile that follows if that check is bypassed fails on undefined
# references to the rest of the legacy API family). AMD's own Vitis-AI v4.0
# release already ships a VART tree ported to the modern xrt::device/
# xrt::kernel/xrt::xclbin C++ API (confirmed: zero legacy xcl* calls in the
# active edge build graph - the only remaining calls are in the PCIe-cloud-only
# device_memory_cloud.cpp and the unbuilt xrt_device_handle_butler.cpp).
# Use that local copy instead of fetching the old pinned commit.
SRC_URI = "file://vart-modern-xrt"
SRCREV = ""
S = "${WORKDIR}/vart-modern-xrt"

DEPENDS = "json-c xir target-factory"

# By default, Vart enables vitis-flow which depends on xrt. Please remove this line if use vivado-flow
PACKAGECONFIG:append = " python"

# vitisai.inc turns on "test", which builds sample/test executables that this
# VART tree fails to compile (leftovers from an unclean upstream merge: a
# truncated include, an Abseil-only target, a duplicated add_subdirectory).
# None of them are needed for DPU inference - only the runtime libraries and
# the Python bindings are.
PACKAGECONFIG:remove = "test"

PACKAGECONFIG[test] = "-DBUILD_TEST=ON,-DBUILD_TEST=OFF,opencv,"
PACKAGECONFIG[python] = "-DBUILD_PYTHON=ON -DPYTHON_INSTALL_DIR=${PYTHON_DIR},-DBUILD_PYTHON=OFF,,python3-core"
PACKAGECONFIG[vitis] = ",,xrt,"

inherit cmake python3-dir

EXTRA_OECMAKE += " -DBUILD_SHARED_LIBS=ON -DENABLE_SIM_RUNNER=OFF -DENABLE_DPU_RUNNER=ON -DCMAKE_BUILD_TYPE=Release -DCMAKE_SYSROOT=${STAGING_DIR_HOST}"

do_configure:prepend() {

	rm -rf ${STAGING_DIR_HOST}/usr/share/cmake/XRT/
}

# Vart uses dl_open, so package the .so files in the runtime package
FILES_SOLIBSDEV = ""
INSANE_SKIP:${PN} += "dev-so"
FILES:${PN} += " \
	${libdir}/*.so \
	${PYTHON_SITEPACKAGES_DIR} \
"

SYSROOT_DIRS += "${bindir}"
