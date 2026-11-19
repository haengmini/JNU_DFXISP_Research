# Phase-1 DFX 구현 결과 — 2026-09-23

## 범위

검증된 NormalISP shell을 사용한 보드 통합 ZCU104 DFX 구현:

- static: Zynq UltraScale+ MPSoC PS, DDR/SmartConnect, AXI-Lite adapter, 100 MHz PL 클럭/리셋
- RP: 생성된 HLS IP wrapper 전체
- RM 0: `NormalISP`
- RM 1: `LowlightISP`

이 단계는 소프트웨어가 트리거하는 RM 호환성을 증명하고, 로드할 수 있는 bitstream을 생성한다. checker가 구동하는 자율 트리거와 실제 보드 로딩은 이후 단계로 남아 있다.

## 검증

| 항목 | Normal | Lowlight |
|---|---:|---:|
| WNS @ 100 MHz | +3.102 ns | +2.830 ns |
| TNS | 0.000 ns | 0.000 ns |
| DRC 오류 | 0 | 0 |
| Critical warning | 0 | 0 |
| 라우팅된 CLB LUT, 전체 설계 | 8,477 | 7,752 |
| 라우팅된 register, 전체 설계 | 12,525 | 10,253 |
| DSPs | 28 | 14 |
| BRAM 타일 | 1.5 | 1.5 |

`pr_verify` 통과:

- 비교한 reconfigurable module: 1
- 비교한 partition pin: 121
- 비교한 static cell: 10,212
- 비교한 static routed node: 140,425
- 비교한 static routed PIP: 132,177
- 결과: checkpoint 호환

bitgen의 non-critical warning 37건은 Vivado 로그에 남아 있으며, bitgen은 오류 0건, critical warning 0건을 보고했다.

## 생성된 bitstream

`hw/DFX/build/phase1/` 아래에 생성됨 (git이 무시하는 빌드 산출물):

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `config1_normal_full.bit` | 19,311,229 | `ae2a2426bf13318cb2d5a4fb0abdfd41d3280c87be81a66504a3d4f87e5c68c1` |
| `rm_normal_partial.bit` | 1,504,826 | `7da66e15da5ba6cb5c3933b7142efab1dbeca49b46b5bf7e1d6bd2c00a9121bd` |
| `rm_lowlight_partial.bit` | 1,476,154 | `91e5d5d8263b77ea9356ef9d605e2caa918e072f41188730b84117ef3a6190f9` |

소프트웨어/DFX controller 로딩용으로 대응하는 `.bin` 파일도 함께 생성했다.

## 주요 구현 결과

1. HLS 내부 `inst`는 안전한 RP 경계가 아니다. 합성 이후 최적화가 구현에 종속적인 pin을 드러내 Normal→Lowlight port 불일치를 일으켰다.
2. 생성된 HLS IP wrapper 전체는 유효한 경계다. 안정적인 AXI 인터페이스를 유지하며 `pr_verify`를 통과했다.
3. 프로젝트 합성 DCP를 project mode 밖에서 열면 primary PL-clock 객체가 유지되지 않는다. 그래서 플로우는 검증된 100 MHz 클럭을 PS `pl_clk0`에 명시적으로 생성한다. 그렇지 않으면 구현과 bitgen이 성공해도 timing report에 `WNS=NA`가 표시되어 오해를 부른다.

## 다음 단계

1. ZCU104용으로 full Normal bitstream과 두 partial `.bin` 파일을 준비한다.
2. 소프트웨어가 제어하는 shutdown/decouple/load/restart를 추가하고, 실제 버퍼에서 Normal→Lowlight→Normal 전환을 검증한다.
3. `checker_scan`, `checker_hysteresis`, `dfxc_trigger_adapter`, AMD DFX Controller를 static logic에 통합한다.
4. RM 교체 후마다 `ap_start`를 다시 assert하는 문제를 해결하고 검증한다.
