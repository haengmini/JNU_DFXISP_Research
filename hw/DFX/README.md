# DFX bring-up 작업 공간

이 디렉터리는 ZCU104에서 실제 `NormalISP <-> LowlightISP` Dynamic Function eXchange 통합을 시작하는 곳이다.

## Scope

첫 번째 마일스톤은 checker 자율 트리거에 앞서, 검증된 calculator 데모 순서를 일부러 그대로 따른다.

1. 두 ISP HLS IP가 동일한 RP 경계와 AXI-Lite 레지스터 계약을 노출함을 증명한다.
2. reconfigurable partition이 하나인 static shell을 하나 만든다.
3. `NormalISP`와 `LowlightISP`를 서로 배타적인 RM으로 구현한다.
4. `pr_verify`를 실행하고 full bitstream 하나와 partial bitstream 둘을 만든다.
5. 소프트웨어 트리거 swap이 증명된 뒤에만 `checker_scan -> checker_hysteresis -> dfxc_trigger_adapter -> AMD DFX Controller`를 추가한다.

이렇게 하면 RP 경계 실패와 checker/트리거 실패가 뒤섞이지 않는다.

## 현재 시작 산출물

- `scripts/preflight.py`: 소스/IP 선행 조건을 검증하고 `build/preflight.json`을 만든다.
- `scripts/gen_dfx_controller.tcl`: 하드웨어 트리거 두 개를 가진 AMD DFX Controller IP 계약을 생성한다.
- `constraints/dfx_pblock.xdc`: 실측한 Stage-5 floorplan에서 가져온, 프로젝트 크기에 맞춘 RP pblock이다.
- `rtl/`: 검증된 static 트리거 체인 RTL이며 `isppipeline/hls/checker/ip_repo/src/`에서 복사했다.

## Phase-1 구현

`build_phase1.tcl` 는 검증된 NormalISP ZCU104 shell을 재사용하고, **생성된 HLS IP wrapper 전체**를 RP로 삼는다. 내부 HLS `inst`를 RP 경계로 쓰면 안 된다. 합성이 그 위치에 구현에 따라 달라지는 최적화된 핀을 노출하기 때문에, Lowlight를 넣을 때 포트 불일치로 실패한다. wrapper를 RP 안에 두면 PS, DDR SmartConnect, AXI-Lite adapter, clock, reset은 static logic에 남고, 두 RM 모두 안정적인 AXI 경계를 갖게 된다.

non-project DCP flow에서는 PS `pl_clk0` 제약을 100 MHz로 명시적으로 다시 만든다. 이렇게 하지 않으면 implementation과 bitstream 생성은 성공하는데도 `report_timing_summary`가 `WNS=NA`로 잘못 보고할 수 있다.

```bash
cd ~/Desktop/dfxisp/hw/DFX
python3 scripts/preflight.py
/tools/Xilinx/Vivado/2024.1/bin/vivado -mode batch \
  -source scripts/build_phase1.tcl -tclargs ~/Desktop/dfxisp
/tools/Xilinx/Vivado/2024.1/bin/vivado -mode batch \
  -source scripts/write_phase1_bitstreams.tcl -tclargs ~/Desktop/dfxisp
```

생성된 Vivado 산출물은 `build/` 아래에 두며 `hw/.gitignore`에서 무시된다.

## 나중으로 미룬 결정

RM swap 직후에 누가 `ap_start`를 다시 assert할지는 의도적으로 정하지 않은 채 남겨 두었다. 이 결정은 Phase 1의 소프트웨어 트리거 RP/RM 호환성 증명을 막지 않는다.
