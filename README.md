# JNU_DFXISP_Research

**FPGA 동적 부분 재구성을 이용한 조도 적응형 영상 처리 아키텍처**

AMD ZCU104(`xczu7ev-ffvc1156-2-e`)에서 동적 부분 재구성(DFX)을 이용해 일반 조도용 `NormalISP`와 저조도용 `LowlightISP`를 단일 재구성 영역(RP)에 교체 적재하는 연구의 설계 소스와 실험 결과 그림을 담은 저장소입니다.

> **실험 전 튜토리얼:** 개발 환경 구성, HLS ISP 설계, DFX 구현, PetaLinux, Vitis AI, 종단 실행까지의 기초 절차는 튜토리얼 저장소 [JNU_DFXISP_Tutorials](https://github.com/haengmini/JNU_DFXISP_Tutorials.git)에서 먼저 따라 해 볼 수 있습니다.

## 구성

```text
.
├── README.md
├── Description.md        # 연구 개요, 구조, ISP·DFX·AI·PetaLinux·End-to-End 종합 문서
├── NormalISP/            # 일반 조도용 ISP RM (HLS C++, 원본 해상도 H×W) + 기준 벡터 테스트벤치
├── LowlightISP/          # 저조도용 ISP RM (HLS C++, 2×2 비닝 H/2×W/2) + 기준 벡터 테스트벤치
├── hls/reference_csv.hpp # 테스트벤치용 기준 벡터 CSV 읽기 헤더
├── vectors/              # 비트 단위 회귀 검증용 기준 벡터 CSV
├── checker/              # 조도 판정기(HLS) · 히스테리시스 · DFX 트리거 RTL 및 테스트벤치
├── dfx_shell/            # 전환 보호 회로, AXI 응답 관측기, ICAP 브리지 RTL (PL 정적 요소)
├── rm_wrapper/           # RM 제어 AXI-Lite 래퍼 RTL 및 테스트벤치
├── vivado/               # 재구성 영역 pblock 제약(.xdc)
├── petalinux/overlay/    # PetaLinux 2024.1 프로젝트 설정, 디바이스 트리, Vitis AI 3.5 레시피
├── ai/                   # DPU 구성(arch.json)과 보드용 YOLOv8n INT8 xmodel
├── paper_fig/            # 논문 그림 (구조도와 5장 결과 그래프)
└── e2e/results/figures/  # ZCU104 종단 실험 결과 그래프
```

## 환경

- **보드:** AMD Zynq UltraScale+ MPSoC ZCU104
- **도구:** Vitis HLS 2024.1, Vivado 2024.1, PetaLinux 2024.1, Vitis AI 3.5
- **DPU:** DPUCZDX8G B4096 1코어 · **검출 모델:** YOLOv8n (person, car, bicycle)

## 논문 v2.2 주요 결과

| 항목 | 결과 |
| --- | --- |
| 평균 ISP 교체 시간 | 93회 전환에서 3.787 ms (ISP 처리의 0.41~0.92%) |
| ISP 처리 시간 | NormalISP 933.5 ms → LowlightISP 410.2 ms (56.1% 단축) |
| LUT 절감 (동시 구현 대비, 계산값) | ISP 단독 46.3%, 제어 포함 15.6%, 전체 설계 2.1% |
| 야간 객체 검출 `mAP@[.5:.95]` (보드 INT8, 3시드) | LowlightISP가 NormalISP보다 상대 4.4% 높음 |
| ISP 단계 프레임당 보드 입력 에너지 | NormalISP 12.35 J, LowlightISP 5.42 J |
| 주간 포화 화소 비율 | NormalISP 0.41%, LowlightISP 2.14% |

야간 검출 정확도의 시드 평균 차이는 0.017이며, 프레임 재표집 95% 신뢰구간은 [0.005, 0.031]입니다. 부동소수점 모델의 차이는 약 0.006으로, 보드 INT8 결과에는 양자화 영향이 섞여 있을 수 있습니다. DFX 자동 전환과 LowlightISP 고정의 차이는 평가한 세 구간에서 0.001 이하였습니다. 이 차이만으로 통계적 동등성을 확정할 수는 없습니다.

설계 구조, 측정 조건과 그림은 [Description.md](Description.md)에서 확인할 수 있습니다.

> 데이터셋(PASCALRAW, LOD/NOD RAW) 이미지와 라벨은 원 배포처 라이선스 때문에 포함하지 않습니다.
