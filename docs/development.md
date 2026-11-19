# 개발과 검증

## PC 테스트

Python 의존성과 C++17 컴파일러, make를 설치한 뒤 저장소 루트에서 `make test`를 실행합니다. 체크 항목은 HLS 골든, Normal·Lowlight ISP의 C++ 및 Python 출력, 보드 제어 모의 시험, RAW12 데이터 변환 검증입니다.

## HLS·Vivado 패브릭 설계

`isppipeline/hls/`는 회로 소스와 골든 시험입니다. 보드의 ISP·체커·DFX RTL 소스는 `hw/`, Linux 실행 코드는 `board/app/`에 있습니다. 실험에 사용한 DPU 아키텍처 설정은 `hw/NormalISP_DPU/arch.json`을 확인하세요.

Vivado·Vitis HLS 2024.1과 `en_US.UTF-8` 로케일을 준비합니다. 아래는 보드 없이 두 RM을 합성하고 DFX 구성을 비교하는 패브릭 실습입니다.

```bash
hls_source="$PWD/isppipeline/hls"
work=$(mktemp -d)
cp "$hls_source/src/dfxisp_accel.cpp" "$hls_source"/include/*.hpp "$hls_source/scripts/dfx/export_rms.tcl" "$work/"
(
  cd "$work" &&
  export DFX_HLS_ROOT="$work" DFX_WORK_ROOT="$work/dfx" &&
  vitis_hls -f export_rms.tcl &&
  vivado -mode batch -source "$hls_source/scripts/dfx/dfx_flow.tcl" &&
  vivado -mode batch -source "$hls_source/scripts/dfx/dfx_flow_config2.tcl"
)
```

`$work/dfx/pr_verify_final.rpt`에서 두 구성의 호환 여부를 확인합니다. 최종 보드 실험은 [검증된 SD 이미지와 부분 비트스트림](research.md)을 사용합니다. 전체 DPU·PetaLinux 이미지 빌드의 기록은 [기존 통합 문서](https://github.com/haengmini/dfxisp/tree/53e088834915b0c206c916ec53a3b18247ceefc1/hw)를 참고하세요.
