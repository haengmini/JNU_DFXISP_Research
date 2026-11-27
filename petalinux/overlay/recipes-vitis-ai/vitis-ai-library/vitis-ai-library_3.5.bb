SUMMARY = "Vitis AI LIBRARY"
DESCRIPTION = "Xilinx Vitis AI components - VITIS AI LIBRARY"

require recipes-vitis-ai/vitis-ai-library/vitisai.inc

# Must stay in lockstep with the VART source (see vart_3.5.bb): the modern-XRT
# VART reshaped xir::XrtDeviceHandle (get_handle/get_cu_addr/get_cu_index/
# get_cu_mask/get_fingerprint -> get_device_handle/get_kernel_handle/
# get_cu_fingerprint/read_register/write_register). The old pinned SRCREV of
# vai_library calls the removed methods and fails to compile against it.
#
# This tree is a hybrid, because neither source is usable alone: Vitis-AI v4.0
# publishes vai_library only partially (no cmake/ helpers, usefultools/ and
# cxir/ ship without their CMakeLists.txt). So the base is the complete tree at
# the pinned SRCREV, with only the four files that touch the reshaped API
# replaced by their already-ported v4.0 counterparts:
#   usefultools/src/xdputil_query.cpp, usefultools/src/write_register.cpp,
#   benchmark/include/vitis/ai/getbatch.hpp, dpu_task/src/dpu_task_imp.cpp
SRC_URI = "file://vai-library-modern-xrt"
SRCREV = ""
S = "${WORKDIR}/vai-library-modern-xrt"

DEPENDS = "protobuf-native vart opencv googletest libeigen libeigen-native pkgconfig-native"

PACKAGECONFIG[test] = ",,,"
PACKAGECONFIG[python] = "-DBUILD_PYTHON=ON -DPYTHON_INSTALL_DIR=${PYTHON_DIR},-DBUILD_PYTHON=OFF,, graphviz python3-graphviz bash"

inherit cmake python3-dir

EXTRA_OECMAKE += " -DCMAKE_BUILD_TYPE=Release -DCMAKE_SYSROOT=${STAGING_DIR_HOST} -DBUILD_SHARED_LIBS=ON"
EXTRA_OECMAKE += " -DARG_ENABLE_IF=TRUE"

FILES_SOLIBSDEV = ""
INSANE_SKIP:${PN} += "dev-so"

FILES:${PN} += " \
	${datadir} \
	${libdir}/*.so \
	${prefix}/settings.sh \
	${PYTHON_SITEPACKAGES_DIR} \
"
