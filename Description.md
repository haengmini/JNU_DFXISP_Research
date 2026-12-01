# Description — 연구 종합 문서

> **FPGA의 동적 부분 재구성을 이용한 조도 적응형 영상 처리 아키텍처**  
> `AMD ZCU104 (xczu7ev)` · `Vitis HLS / Vivado 2024.1` · `정본 dfxisp_essen → 정리본 dfxisp_v2`

<details open>
<summary><strong>📑 목차 바로가기</strong></summary>

- [기본 정보](#기본-정보)
- [연구 개요](#연구-개요)
  - [연구 배경과 문제](#연구-배경과-문제)
  - [연구 목적](#연구-목적)
  - [선행 연구와 본 연구의 위치](#선행-연구와-본-연구의-위치)
  - [제안 구조](#제안-구조)
  - [구현과 검증 환경](#구현과-검증-환경)
  - [검증 현황 및 미확인 항목](#검증-현황-및-미확인-항목)
  - [연구 범위](#연구-범위)
- [연구 흐름](#연구-흐름)
- [1. ISP](#1-isp)
  - [1.1 일반 조도용 ISP RM (재구성 영역 — NormalISP)](#11-일반-조도용-isp-rm-재구성-영역--normalisp)
  - [1.2 저조도용 ISP RM (재구성 영역 — LowlightISP)](#12-저조도용-isp-rm-재구성-영역--lowlightisp)
  - [1.3 기준 모델 검증 데이터 (기준 벡터 CSV)](#13-기준-모델-검증-데이터-기준-벡터-csv)
  - [1.4 테스트와 합성 결과](#14-테스트와-합성-결과)
- [2. DFX](#2-dfx)
  - [2.1 장면 조도 판정 (PL 정적 요소 — Scene Checker)](#21-장면-조도-판정-pl-정적-요소--scene-checker)
  - [2.2 PL 정적 요소: DFX 전환 제어, 안전, ICAP 브리지](#22-pl-정적-요소-dfx-전환-제어-안전-icap-브리지-dfx_shell)
  - [2.3 DFX 구현과 최종 연결 구조](#23-dfx-구현과-최종-연결-구조)
  - [2.4 checker 테스트](#24-checker-테스트)
- [3. AI](#3-ai)
  - [3.1 모델과 DPU 구성](#31-모델과-dpu-구성)
  - [3.2 학습 기록](#32-학습-기록)
  - [3.3 양자화와 컴파일 재구축](#33-양자화와-컴파일-재구축)
  - [3.4 보드 DPU 추론 확인](#34-보드-dpu-추론-확인)
  - [3.5 DPU IP 설정](#35-dpu-ip-설정)
  - [3.6 10월 실험에서의 모델 역할](#36-10월-실험에서의-모델-역할)
  - [3.7 한계와 미확인 항목](#37-한계와-미확인-항목)
- [4. PetaLinux](#4-petalinux)
- [5. End-to-End](#5-end-to-end)
  - [5.3 결과 그림 (논문 5장 최종본)](#53-결과-그림-논문-5장-최종본)
- [6. 결론 및 향후 과제](#6-결론-및-향후-과제)

</details>

---

## 기본 정보

| 항목 | 내용 |
|---|---|
| **논문 제목** | FPGA의 동적 부분 재구성을 이용한 조도 적응형 영상 처리 아키텍처 |
| **학위 / 소속** | 석사 학위논문 (제주대학교 전자공학과) |
| **저자 / 지도교수** | 이형민 / 허재영 |
| **작성일 / 최종 수정일** | 2026-11-22 / 2026-11-27 |
| **대상 보드** | AMD ZCU104 (`xczu7ev-ffvc1156-2-e`) |
| **개발 도구** | Vitis HLS 2024.1, Vivado 2024.1 |
| **정본 / 정리 폴더** | `dfxisp_essen` (읽기 전용) / `dfxisp_v2` |

---

## 연구 개요

### 연구 배경과 문제

자율주행, 로봇, 소형 모빌리티·드론, 지능형 감시, 피지컬 AI 등 엣지 머신 비전 시스템은 **카메라 센서 → ISP → 검출 모델 → 판단·제어** 경로로 환경을 인식한다. 영상 기반 객체 검출기의 성능은 카메라 센서의 Bayer RGGB RAW(화소마다 단일 색 밝기만 기록된 가공 전 원본) 데이터를 RGB로 변환하는 **ISP(Image Signal Processor)**의 출력 품질에 좌우된다. 전통적인 ISP 튜닝은 사람의 시각적 품질이나 PSNR·SSIM을 목표로 하지만, 보기 좋은 영상이 AI 모델의 인식에 항상 유리하지는 않으며, ISP의 처리 방식(특히 디모자이킹과 감마 압축 등)이 모델이 받는 특징과 전체 연산 부담을 함께 바꾼다.

저조도 환경에서는 광자 산탄 잡음과 읽기 잡음으로 경계·질감이 약해지고 신호 대 잡음비(SNR)가 급격히 낮아져, 주간 기준의 단일 고정 ISP만으로는 대응하기 어렵다. 이득만 높이면 어두운 영역은 밝아지지만 잡음도 함께 증폭되고 밝은 영역이 포화된다. 반면 저조도에서는 `2×2` 비닝(binning)으로 인접 동일 색 화소를 평균해 잡음 비중을 줄이고 노출 이득을 높이는 대신, 출력 해상도가 가로·세로 절반($H/2 \times W/2$)으로 줄어든다. 이처럼 밝은 장면과 어두운 장면에 적합한 ISP는 **구조 자체가 다르며**, 두 구조의 ISP를 FPGA에 상시 함께 배치(always-on)하면 선택되지 않은 회로의 자원까지 계속 점유하므로 자원이 제한된 임베디드 환경에서는 비효율적이다.

<details>
<summary><strong>📘 기술 배경 요약 (ISP 파이프라인 · FPGA DFX 용어 · 객체 검출 평가 지표)</strong></summary>

- **일반 ISP 파이프라인 단계:** 블랙 레벨 보정(BLC, 센서 기준 오프셋 제거) → 잡음 제거 → 디모자이킹(주변 화소로 누락 색 복원) → 화이트 밸런스(광원 색 치우침 보정) → 색 보정 행렬(센서 색을 표준 색으로 변환) → 감마·톤 처리(밝기 특성 조정). 저조도에서는 블랙 레벨을 과도하게 빼면 약한 신호가 0으로 잘리는 문제가 발생한다.
- **FPGA DFX 핵심 용어:**
  - **Static (PL 정적 요소):** 재구성 중에도 계속 동작·유지되는 공통 회로(Scene Checker, DFX Controller, ICAPE3 브리지, DPU 등).
  - **RP (Reconfigurable Partition):** 기능을 바꿔 넣는 물리 영역.
  - **RM (Reconfigurable Module):** RP에 적재되는 개별 하드웨어 기능(`NormalISP`, `LowlightISP`).
  - **Partial Bitstream:** RP만 다시 구성하는 설정 파일.
  - **Decoupler:** 재구성 중 RP와 PL 정적 요소 사이의 신호를 격리하는 회로.
  - **ICAPE3:** FPGA 내부 구성 접근 포트.
- **객체 검출 평가 지표 및 환경 구분:**
  - 분류(영상 종류)와 달리 검출은 물체의 종류와 경계 상자 위치를 함께 예측한다. **Precision**(검출 중 정답 비율), **Recall**(실제 물체 중 검출 비율), **IoU**(예측·정답 상자 겹침 비율), **AP**(정밀도-재현율 곡선 요약), **mAP**(클래스별 AP 평균)을 사용하며, `mAP@50`(IoU 0.50 기준)과 위치 정확도에 더 엄격한 `mAP@[.5:.95]`(다중 IoU 평균)를 함께 본다.
  - **PC FP32** 평가는 소프트웨어 ISP와 부동소수점 모델을 사용하며 Adaptive 구성은 오프라인 선택이다. **보드 INT8** 평가는 하드웨어 ISP, PS 전처리, DPU 추론을 수행하며 DFX 구성은 Checker 선택에 따라 부분 비트스트림을 실제로 적재한다. 같은 모델명이라도 정밀도·입력 변환·출력 해석이 다르므로 PC와 보드 수치는 분리해 해석한다.

</details>

### 연구 목적

> [!IMPORTANT]
> 본 연구의 주어는 **FPGA 동적 부분 재구성(DFX)** 하드웨어 아키텍처이며, 조도 적응형 영상 처리는 적용 분야다.  
> DFX는 검출 정확도를 직접 높이는 영상 알고리즘이 아니라, **단일 재구성 영역에 조도별 ISP를 시분할로 배치해 하드웨어 자원을 절감하는 구현 기법**이다.

본 연구는 장면 조도에 따라 서로 다른 완결 ISP 회로를 실행 중에 교체하는 DFX 기반 아키텍처를 설계·구현하고, ZCU104 보드에서 종단 간 동작, 검출 정확도, 처리 시간, 자원 및 전환 비용을 분리해 검증한다.

1. **독립된 완결 ISP 2종 설계** — `NormalISP`와 `LowlightISP`를 RAW에서 RGB까지 각각 독립 파이프라인으로 설계
2. **단일 재구성 영역 공유** — DPU와 공통 제어 회로는 PL 정적 요소에 유지하고 필요한 ISP 1개만 RP에 적재해 미사용 ISP의 자원 점유 제거
3. **자동 밝기 판정 및 프레임 경계 안전 전환** — RAW 어두운 화소 비율과 히스테리시스로 모드를 판정하고 프레임 경계에서만 안전하게 교체
4. **ZCU104 구현 및 분리 실측 검증** — 조도 판정 → 부분 재구성 → ISP 처리 → DPU 객체 검출 전 경로의 안정적 동작 확인, 상시 병렬 배치 대비 자원 절감 효과 확인 및 고정 ISP 대비 검출 성능 비저하 확인

### 선행 연구와 본 연구의 위치

선행 연구는 크게 네 축으로 전개되어 왔으며, 대부분 단일 ISP 내부의 파라미터·일부 단계 조정이나 고정 하드웨어 구성에 초점을 둔다.

| 연구 축 | 대표 연구 | 주요 특징 (+) | 한계 및 본 연구와의 차이 (−) |
|---|---|---|---|
| **AI용 ISP 재설계** | Buckler 등, VisionISP, ISP4ML | 디모자이킹·감마의 인식 영향 분석, 비트·해상도 축소 전달, 모델별 ISP 구성 비교 | 고정 구성 또는 분류 중심 분석이며, 조도 적응이나 FPGA 동적 교체를 다루지 않음 |
| **저조도 개선** | GenISP, Dark-ISP, Zero-DCE | 검출기 지도 학습 기반 신경망 ISP, RAW 색 보정·톤 매핑 학습(Dark-ISP: LOD/NOD·RetinaNet·V100, mAP 31.5), 비지도 밝기 곡선 추정 | 학습 모델 의존성·구현 부담이 크거나 화질 개선 중심이며 FPGA ISP 교체가 아님 |
| **환경 적응 ISP** | DynamicISP, AdaptiveISP | 이전 프레임 검출 정보로 Gain·Gamma·잡음 파라미터 동적 제어(DynamicISP: LOD·CenterNet·RTX 2080, mAP 43.6~44.0), 강화학습으로 모듈·순서·파라미터 선택(AdaptiveISP: LOD/COCO RAW-like·YOLOv3·RTX 3090, mAP 47.1) | 단일 ISP 내부의 설정값 또는 모듈 선택에 국한 |
| **FPGA 하드웨어 구현** | Infinite-ISP, HISP, Hybrid VPU, Retinex 회로, Khalifat 등 | 공개 하드웨어 ISP(Infinite-ISP), UNet+전통 ISP 결합(HISP: SID·AXU9EG·256×256·200 MHz, ARM 대비 14.67배·524.93 ms·약 1.9 FPS·8.56 W, BRISQUE 39.9/PIQE 52.73), ISP·CNN 자원 공유(Hybrid VPU: Kintex-7·200 MHz·INT8, 최대 163.2 GOPS·444.3 FPS·MAC 활용률 94%+·6.89~7.91 W·INT8 정확도 감소 0.2~1.1%p), 저조도 전용 Retinex 회로, 단계 단위 재구성(Khalifat 등) | 환경별 ISP 전체 교체 없음, RAW 전체 ISP 아님, 또는 사용자 결정 기반의 단계 단위 재구성 |

> 선행 연구 간에는 데이터셋, 검출 모델, 실행 플랫폼 및 평가 지표가 서로 다르므로, 각 문헌의 보고 수치를 단순 나열해 본 연구와의 직접적인 성능 우위로 해석하지 않는다.

**본 연구의 차별점:** 설정값이나 일부 필터 단계의 조정을 넘어 **독립된 완결 ISP 전체(`NormalISP`, `LowlightISP`)를 교체 단위**로 삼고, RAW 밝기 판정에 따른 자동 모드 선택과 프레임 경계에서의 안전 전환 제어를 단일 재구성 영역에서 통합 구현한다.

### 제안 구조

시스템은 **PS·DDR4**, **PL 정적 요소(Static Logic)**, **PL 재구성 영역(RP, Reconfigurable Partition)**의 3개 계층으로 분리되며, **영상 데이터 경로**(`RAW → 선택된 ISP → DDR RGB → PS 전처리 → DPU`)와 **교체 제어 경로**(`RAW 통계 → 모드 요청 → 안전 조건 확인 → 비트스트림 적재`)를 분리해 운용한다. ISP와 DPU는 DDR로만 데이터를 주고받으므로 ISP를 교체하는 동안에도 DPU와 정적 제어 회로는 그대로 유지된다(단, ISP 영상 처리 자체는 처리 중 회로 변경을 막기 위해 프레임 사이에서만 정지한다).

![그림 4.1](paper_fig/fig4_1_architecture.png)

**그림 4.1. DFX 기반 조도 적응형 ISP 아키텍처.** 위쪽은 데이터 경로(Bayer RAW → ISP 파티션 → RGB → PS → DPU), 점선 상자는 제어 경로(checker → 전환 보호 회로 → DFX Controller → ICAPE3)이다. PS 제어 프로그램은 허가·확정을 주고, 부분 비트스트림은 DDR에서 DFX Controller로 적재된다.

- **PS · DDR4**는 RAW 프레임과 ISP 출력을 관리한다. 보드 실험에서는 PS가 DDR4의 RGB32 출력을 읽어 전처리한 뒤 DPU에 전달한다.
- **PL 정적 요소**의 Scene Checker는 `checker_scan`과 히스테리시스 RTL로 구성된다. `checker_scan`은 어두운 화소 비율을 계산하고 `hyst_flags`를 `ap_vld`와 함께 RTL에 전달한다. 안정 모드가 바뀌면 전환 요청이 생성되고, PS가 전환을 승인하면 DFX Controller가 부분 재구성을 수행한다.
- **PL 재구성 영역(RP)**에는 두 재구성 모듈(RM) 중 하나만 탑재된다.
  - **`NormalISP`** (<kbd>일반 조도</kbd>): AMD Vitis Vision L3 `isppipeline` 단계 순서를 따라 `BLC → Bayer 이득 제어 → 3×3 양선형 디모자이킹 → Gray-World AWB → 3×3 CCM → 감마 보정` 수행 (`H×W` RGB 출력)
  - **`LowlightISP`** (<kbd>저조도</kbd>): `2×2 RAW 비닝·디모자이킹 결합 → BLC → 노출 이득(2.0×)·고정 WB → 3×3 CCM → 감마 보정` 수행 (`H/2×W/2` RGB 출력)

<details>
<summary><strong>🔀 조도 판정(그림 4.3) & DFX 교체 절차(그림 4.4) 보기</strong></summary>

#### Scene Checker Schmitt 히스테리시스 상태 전이

![그림 4.3](paper_fig/fig4_3_checker.png)

**그림 4.3. (a) 프레임별 조도 판정과 (b) 히스테리시스 상태 전이.** (a) `checker_scan`이 어두운 화소 수(raw < 256)를 세고, 재구성 요청·진행 중이면 결정을 보류하며, 전환 후 1프레임 이상 유지된 경우에만 64% 초과 시 `LOW_LIGHT`, 60% 미만 시 `NORMAL`로 판정하고 그 사이에서는 현재 모드를 유지한다. (b) 중심 62%, 진입 64%·이탈 60%의 상태 전이 구간이다. 리셋 시 초기 모드는 `NORMAL`이다.

#### PL 하드웨어 트리거 · PS 안전 허가(permit) 협조 시퀀스

![그림 4.4](paper_fig/fig4_4_safe_swap.png)

**그림 4.4. DFX 교체 절차.** ① 허가(유휴 상태 확인) → ② 확정(새 요청 차단) → ③ 대기(진행 중 과정 완료) → ④ 분리(비트스트림 로드) → ⑤ 검증(대상 RM 확인 + 해제) → ⑥ 실행(허가 해제, ISP 실행) 순서이다. 모드가 유지되면 교체를 취소하고 현재 ISP를 실행하며, ②~⑤ 단계에서 오류가 나면 FAULT 상태로 허가·활성화를 해제하고 정지한다. PS 쪽은 `controller.py`가 `permit`·`commit`을 설정·해제한다.

</details>

### 구현과 검증 환경

![그림 1.1](paper_fig/fig1_1_scope.png)

**그림 1.1. 개발 환경과 플랫폼.**

- **정수 기준 모델:** 모든 ISP 산술은 정수(bit-exact)로 설계하고 **HLS C++**를 기준 모델로 삼는다.
- **합성 및 호환성 검증:** Vitis HLS 2024.1로 각 RM과 판정기를 합성하고, Vivado 2024.1에서 DFX 구현 및 `pr_verify`로 두 RM의 PL 정적 요소 호환성을 검증한다.
- **회귀 및 보드 검증:** 독립 구현에서 생성한 고정 기준 벡터 CSV와 C 시뮬레이션으로 대조한다. 보드 검증은 실제 센서 RAW 데이터셋(주간 PASCALRAW, 야간 NOD(Sony))을 파일로 순차 입력해 **고정 `NormalISP` / 고정 `LowlightISP` / 자동 전환(DFX)** 세 구성을 동일 검출기·동일 입력으로 비교한다.
- **데이터셋 출처:**
  - 주간 PASCALRAW: A. Omid-Zohoor, D. Ta, and B. Murmann, “PASCALRAW: Raw image database for object detection,” Stanford Digital Repository, 2014. [Online]. Available: https://purl.stanford.edu/hq050zr7488
  - 야간 NOD(Sony): I. Morawski, Y.-A. Chen, Y.-S. Lin, and W. H. Hsu, “NOD: Taking a closer look at detection under extreme low-light conditions with night object detection dataset,” in Proceedings of the British Machine Vision Conference (BMVC), 2021. [Online]. Available: https://doi.org/10.48550/arXiv.2110.10364
  - 원본 이미지와 라벨은 각 배포처에서 받아야 하며, 본 저장소에는 포함하지 않는다.

### 검증 현황 및 미확인 항목

- [x] **보드 종단 동작 및 정확도 비교 (2026-10 ZCU104 실험)**[^1]  
  RAW 입력 → 장면 판정 → RM 전환 → ISP → DPU 검출(YOLOv8n, SSD-MobileNet) 전 경로 동작 확인. DFX 자동 전환의 정확도는 최선 고정 ISP와 동등 수준이었으며, 야간 mAP 향상의 주원인은 주·야간 균형 학습 모델로 확인됨.
- [x] **보드 재현 검증 (2026-11-19 및 2026-11-25 v2 A단계 재실행)**[^2]  
  10월 자동 전환 실험 재현 완료 — **600프레임** 순차 처리, **RM 전환 93회**, 600프레임 ISP 출력 해시 **100% 일치**, 검출 레코드 **2,400/2,400 일치**.
- [x] **PR 전환 지연 실측 (2026-11-25, A단계 93회)** — 평균 **3.7876 ms** (표준편차 0.0114 ms, 최대 3.8153 ms, `c.swap()` 기준).
- [x] **소비 전력 실측 (2026-11-25, A단계 INA226 12V 레일)** — 8,543샘플 기준 평균 **13.26 W** (표준편차 0.51 W, 최대 15.15 W; 판정·전환 12.98 W, ISP 13.09 W, DPU 13.39 W).
- [x] **주간(day) 성능 비저하 확인 (2026-11-25, `this_run` vs `archived`)** — DFX live 대 고정 NormalISP 차이 `reference_old +0.0128`, 3시드 평균 `+0.0043` mAP50-95 (비저하).
- [x] **자원 절감 계산 (v2 구현 보고서 기반, `calculated`)** — ISP+제어 기준 LUT −15.6% (−1,748), FF −0.9% (−136), BRAM −50.0% (−1.5), DSP −33.3% (−14).
- [x] **B단계: v2 자체 통합 PL(`build/vivado_dpu_por/`) 실보드 600프레임 재현 (2026-11-25)** — `HAS_POR_RM 1` 반영 재빌드 + `_bs1` 바이트 스왑 후 A단계(정본 PL) 대비 ISP 해시 **600/600**, 검출 레코드 **2,400/2,400**, 전환 **93/93** 비트 단위 완전 일치, PR 지연 평균 **3.7871 ms**, 소비 전력 평균 **13.41 W** 확인(사용자 승인 하에 전원 재투입 없이 `fpga_manager` 재구성 후 `DFXC=0x7, GUARD=0x0, PCAP_PR=0` 검증 대체 절차 적용).
- [ ] **미확인 항목** — always-on(두 ISP 상시 탑재) 실제 구현·측정, 새 장면(unseen scene) 일반화 검증.

### 연구 범위

본 문서와 실험 검증의 경계는 다음과 같다.

- **포함 범위:** FPGA DFX 기반 조도 적응형 ISP 전환 아키텍처, `NormalISP`/`LowlightISP`의 HLS 구현, PL 장면 판정 및 PS 협조 전환 제어, 동일 DPU 검출기를 이용한 보드 동작·성능 비교.

> [!CAUTION]
> **제외 범위:** 객체 검출기의 학습·개선(동일 모델을 평가 도구로만 사용), 실시간 카메라 스트리밍 입력 환경에서의 처리량 및 프레임 유실 검증.

---

## 연구 흐름

![그림 5.1](paper_fig/fig5_1_development_flow.png)

**그림 5.1. 개발 및 평가 과정.** ① ISP 설계(Python 기초 모델 → Vitis HLS C-Sim·C-Synth·C/RTL 공동 시뮬레이션 → IP), ② 하드웨어 플랫폼(Vivado 블록 디자인·DFX 설정·배치 배선·호환성 검증 → 전체·부분 비트스트림, XSA), ③ 시스템 소프트웨어(PetaLinux 이미지·제어 응용·xmodel), ④ 검출 모델(Vitis AI 학습·양자화·컴파일)을 거쳐 ⑤ ZCU104 보드에서 조도 판정 시 부분 비트스트림으로 ISP를 교체하고 ⑥ 교체 시간·전력·mAP를 측정한다. 아래 단계별 기록에서 보듯 HW 구현과 실센서 RAW 검증 결과는 SW 단계의 알고리즘·상수 재검증에 다시 반영하였다.[^3]

1. **문제 설정 및 아키텍처 정의 (`2026.07`)**  
   저조도 객체 검출 성능 저하를 SNR 문제와 ISP 구조 차이(풀해상도 vs 2×2 비닝·고이득)로 정식화했다. PL 정적 요소에는 제어·판정·DFX 컨트롤러만 두고, 단일 RP에 `NormalISP`와 `LowlightISP` 전체 파이프라인을 상호배타적으로 교체하는 아키텍처를 정본 구조로 확정했다.[^4]

2. **SW 트랙: 기준 모델·판정기·정확도 검증 (`Stage 0~3`, `2026.07~08`)**  
   정수(bit-exact) 산술 기준선을 고정하고, RAW 도메인 `dark16` 통계 기반 장면 판정기(중심 62%, 히스테리시스 진입 64%·이탈 60%)를 확정했다. 실제 센서 RAW(주간 PASCALRAW, 야간 NOD(Sony)) 교차 검증을 통해 BLC 재보정(2/2), WB 모드 분리 기각(공통 유지), 톤 커브(감마 2.0), 2×2 비닝·디모자이킹 결합 구조를 정립했다.[^3][^5]

3. **HW 트랙: HLS 합성·검증 및 패브릭 DFX 구현 (`Stage 4~5`, `2026.07~08`)**  
   Vitis HLS 2024.1로 `NormalISP`, `LowlightISP`, `checker_scan`을 합성하고 C 시뮬레이션 및 C/RTL 공동 시뮬레이션을 수행했다. 이어 Vivado 2024.1에서 패브릭 단위 DFX 구현, `pr_verify` 호환성 검증, PL 정적 요소 히스테리시스 모듈(`checker_hysteresis.v`) 기반 하드웨어 트리거 체인 시뮬레이션을 완료했다.[^3][^5]

4. **ZCU104 보드 통합 및 실보드 검증 (`2026.09~10`)**  
   9월 23일 1단계 보드 통합 DFX에서 HLS IP 래퍼 단위 RP 경계로 소프트웨어 트리거 기반 `pr_verify` 통과와 부분 비트스트림 생성을 확인했다.[^6] 이어 10월 8일 DPU·Scene Checker·히스테리시스 RTL·DFX Controller를 통합한 블록 디자인(BD) 게이트 전 단계를 통과하고 PetaLinux와 `BOOT.BIN`을 구성했다.[^7] 10월 ZCU104 실보드 실험에서는 잠긴 PL 정적 요소 위에 `BLC_LEVEL12=16`을 반영한 `LowlightISP` RM을 재빌드해 탑재하고, 주간·야간·혼합 RAW에 대해 고정 `NormalISP`, 고정 `LowlightISP`, 자동 전환(DFX) 세 구성을 YOLOv8n과 SSD-MobileNet(SE 블록 양자화 오류 수정 포함)으로 비교했다.[^1]

5. **재현 검증, 후속 비교 및 정리 (`2026.11~현재`)**  
   11월 19일 ZCU104에서 10월 YOLOv8n 자동 전환 실험을 재현해 600프레임 순차 처리, RM 전환 93회, 600프레임 ISP 출력 해시 및 검출 레코드 2,400건의 보관본 일치를 확인했다.[^2] 11월 20일에는 `Normal` / `Lowlight 2×2` / `Lowlight 4×4` 비닝 3방식 비교 및 HLS C-합성 후속 실험을 수행했다.[^8] 현재는 정본(`dfxisp_essen`)의 핵심 산출물을 `dfxisp_v2`로 선별·이관 중이며, 현재 설계 기준 always-on 대비 자원 절감 정량 수치 재측정이 후속 과제로 남아 있다.

---

## 1. ISP

> **튜토리얼 대응:** 1장 ISP 생성 · **저장소:** `JNU_DFXISP_ISP` · **연구 흐름 위치:** 3단계(HLS 합성·검증)

조도별 영상 처리 모듈 두 개(재구성 모듈, RM)를 HLS C++로 구현한 부분이다. 두 모듈은 6개 매개변수의 타입·순서가 같은 최상위 함수를 가져 하나의 재구성 영역(RP)에 교체 탑재할 수 있다.

두 ISP는 정본의 연산을 유지하며 V2에서는 보드 top의 제어 pragma를 변경했다(§2.3). 기준 벡터 CSV 두 개는 정본과 바이트 단위로 일치한다(`cmp` 대조).

```text
dfxisp_v2/
├── NormalISP/
│   ├── NormalISP.hpp / NormalISP.cpp       # 🟢 v2 존재 (RP 공통 포트 계약 / 구현)
│   ├── NormalISP.md                        # 🟢 v2 존재 (설계 설명서)
│   └── NormalISP_reference_tb.cpp          # 🟢 v2 존재 (기준 벡터 C-sim)
├── LowlightISP/
│   ├── LowlightISP.hpp / LowlightISP.cpp   # 🟢 v2 존재
│   ├── LowlightISP.md                      # 🟢 v2 존재
│   └── LowlightISP_reference_tb.cpp        # 🟢 v2 존재
├── vectors/
│   ├── NormalISP_vectors.csv               # 🟢 v2 존재 (10 cases, RAW 528 / RGB 528)
│   └── LowlightISP_vectors.csv             # 🟢 v2 존재 (11 cases, RAW 592 / RGB 147)
└── hls/
    ├── run_hls.tcl                         # 🟢 v2 존재 (Vitis HLS Tcl 빌드)
    ├── reference_csv.hpp                   # 🟢 v2 존재 (기준 벡터 CSV 로더)
    └── RESULTS.md                          # 🟢 v2 존재 (C-sim·C-synth·co-sim·export 결과)
```


---

### 1.1 일반 조도용 ISP RM (재구성 영역 — NormalISP)

#### `NormalISP/NormalISP.hpp` · 🟢 *v2 존재*

밝은 장면에서 로드되는 일반 조도용 ISP RM 헤더로, `LowlightISP()`와 **6개 매개변수의 타입·순서가 동일한 RP 슬롯 공통 포트 계약**을 정의한다.

```cpp
// 보드 / DFX RM 최상위 (NormalISP · LowlightISP 동일 시그니처)
extern "C" void NormalISP(
    const uint16_t* raw_bayer, uint32_t* rgb_out,
    int width, int height, int* out_width, int* out_height);
```

- **추가 선언:** 열거형 `NormalISPAwbMode` (<kbd>NORMAL_ISP_AWB_OFF=0</kbd>, <kbd>NORMAL_ISP_AWB_ON=1</kbd>), 개발·분석용 `NormalISP_dev(..., int awb_mode, int* out_width, int* out_height)`

#### `NormalISP/NormalISP.cpp` · 🟢 *v2 존재*

일반 조도용 ISP RM의 정수 연산 HLS 구현(`run_normal_isp`)이다. 최상위 `NormalISP`는 <kbd>AWB_ON</kbd> 고정이며 입력 해상도($H \times W$, 보드 실험 기준 `1368×912`)를 보존해 밝은 장면의 공간 세부 정보를 유지하는 주력 ISP로 동작한다.

![그림 4.2](paper_fig/fig4_2_isp_pipelines.png)

**그림 4.2. (a) NormalISP와 (b) LowlightISP.** (a) NormalISP: RGGB 입력에 Bayer BLC(레벨 32, `*258 >> 8`)와 위치별 Q8 이득(R=286, G=256, B=307)을 적용한다. 3×3 양선형 디모자이킹 후 Gray-World AWB 이득을 적용한다. 3×3 CCM의 음수 결과는 0으로 제한한 뒤 `>> 8`로 스케일을 복원한다. 12비트 값을 `>> 4`로 8비트로 변환해 감마 2.0 LUT를 적용하고, 원본 해상도의 RGB32(`0x00RRGGBB`)를 출력한다.

- **핵심 연산식:** BLC 복원 $\text{clip}(\lfloor(\max(v-32,0)\cdot 258)/256\rfloor, 0, 4095)$, 감마 LUT $\gamma(v_8) = \lfloor\sqrt{255 \cdot v_8}\rfloor$

<details>
<summary><strong>📋 상세 스펙 (처리 세부 · 핵심 상수 · HLS 인터페이스)</strong></summary>

- **처리 세부:**
  - 위치별 이득: 경계 외 좌표는 `[0, width-1]`/`[0, height-1]`로 복제, `[0, 4095]` 클램프
  - AWB: `AWB_ON` 시 별도 1차 스캔으로 보정 Bayer의 R/G/B 평균을 구해 `gain_r=(mean_g*256)/mean_r`, `gain_b=(mean_g*256)/mean_b`를 `[64, 1024]`로 클램프해 디모자이킹 후 R/B에 적용(`AWB_OFF` 시 256 바이패스)
  - 가드: null 또는 비양수 크기 입력 시 `out_width=out_height=0` 반환
- **핵심 상수:** `RAW12_MAX=4095`, `BLC_LEVEL12=32`(`2<<4`), `BLC_MUL_Q8=258`, `GAIN_R_Q8=286`, `GAIN_B_Q8=307`, `AWB_GAIN_MIN_Q8=64`, `AWB_GAIN_MAX_Q8=1024`, `CCM_Q8={{288,-24,-8},{-24,296,-16},{-16,-32,304}}`(각 행 합 256), `GAMMA2_LUT[256]`(`0..255`), `LOOP_TRIPCOUNT` y `4..1080` / x `4..1920`
- **파이프라인** (명시적 `PIPELINE` 없음, 자동 파이프라인 결과 RGB 루프 II=9 — 3×3 창 RAW 읽기)
- **HLS 인터페이스:** `raw_bayer`(`m_axi gmem0`, `depth=2048`) → `rgb_out`(`m_axi gmem1`, `depth=2048`), 인자 레지스터는 `s_axilite control`에 유지하고, 보드 top의 `return`은 `ap_ctrl_hs`로 RM 제어 래퍼에 연결한다

</details>

---

### 1.2 저조도용 ISP RM (재구성 영역 — LowlightISP)

#### `LowlightISP/LowlightISP.hpp` · 🟢 *v2 존재*

어두운 장면에서 로드되는 저조도용 ISP RM 헤더로, `NormalISP()`와 동일한 RP 슬롯 포트 시그니처를 유지한다.

```cpp
// 보드 / DFX RM 최상위 (NormalISP와 동일 RP 슬롯 시그니처)
extern "C" void LowlightISP(
    const uint16_t* raw_bayer, uint32_t* rgb_out,
    int width, int height, int* out_width, int* out_height);
```

- **추가 선언:** 열거형 `LowlightISPBinning` (<kbd>LOWLIGHT_ISP_BIN_SUBSAMPLE=0</kbd>, <kbd>LOWLIGHT_ISP_BIN_BINNING=1</kbd>), 개발·분석용 `LowlightISP_dev(..., int bin_mode, int* out_width, int* out_height)`

#### `LowlightISP/LowlightISP.cpp` · 🟢 *v2 존재*

저조도용 ISP RM의 정수 연산 HLS 구현(`run_lowlight_isp`)이다. 최상위 `LowlightISP`는 <kbd>BINNING</kbd> 고정이며 출력 해상도는 가로·세로 절반(`1368×912 → 684×456`)으로 축소된다. 비닝 단계에서 직접 RGB를 생성하므로 별도의 디모자이킹 단계를 두지 않으며, 프레임별 AWB 통계 계산 대신 일정한 고정 채널 이득을 적용한다.

- **설계 근거:**
  - **비닝 선행:** R/B 각 4화소, G 8화소의 동일 색 평균을 BLC보다 먼저 수행한다. 서로 독립인 잡음을 가정할 때 평균 비닝은 신호 평균을 유지하면서 잡음 분산을 줄여 이론적으로 4화소 평균 약 **6 dB**, 8화소 평균 약 **9 dB**의 SNR 이득을 제공하며, BLC 선행 시 발생하는 0 절단 편향을 완화하고 출력 화소 수를 1/4로 줄여 처리량도 함께 낮춘다.
  - **BLC 보정 및 오프셋 선택:** 빛이 없어도 암전류·회로 오프셋으로 RAW 값이 0보다 클 수 있으므로 기준 밝기를 뺀 뒤 남은 유효 범위를 0~4095로 복원한다(예: 오프셋 32 기준 복원 계수 $4095/4063 \approx 1.0079$, Q8 `258/256`; 오프셋 16 기준 Q8 `257/256`). 오프셋을 과도하게 크게 잡으면 약한 저조도 신호가 0으로 소실되므로 야간 RAW(NOD(Sony) 321장, YOLOv8n)에서 12비트 오프셋 0~256 스윕을 수행했으며, Lowlight 표 최대값은 오프셋 **16**(mAP `0.3823`, 오프셋 32는 `0.3810`)으로 확인되었다.
  - **노출 이득·고정 WB 결합:** 어두운 신호가 8비트 양자화에서 사라지지 않도록 12비트 영역에서 전체 노출 이득 **2.0×**(Q8 `512`)와 고정 WB(R `1.117`/Q8 `286`, G `1.000`/Q8 `256`, B `1.199`/Q8 `307`)를 결합한 이득(**R 2.234 / Q8 572, G 2.000 / Q8 512, B 2.398 / Q8 614**, `>> 8`)을 적용하고 포화 제한한다.


**LowlightISP 처리 흐름 (그림 4.2(b)).** RGGB 입력은 2×2 비닝·디모자이킹에서 같은 색끼리 평균한다. RGB 도메인 BLC(레벨 16, `*257 >> 8`)를 적용한 뒤 노출 이득(2.0×)과 고정 WB를 곱한다. 3×3 CCM과 8비트 변환(`>> 4`), 감마 2.0 LUT를 거쳐 가로·세로가 절반인 RGB32(`0x00RRGGBB`)를 출력한다.

- **핵심 연산식:** 출력 해상도 $W_{\text{out}} = \max(1, \lfloor W/2 \rfloor),\; H_{\text{out}} = \max(1, \lfloor H/2 \rfloor)$, BLC 복원 $\text{clip}(\lfloor(\max(v-16,0)\cdot 257)/256\rfloor, 0, 4095)$

<details>
<summary><strong>📋 상세 스펙 (처리 세부 · 핵심 상수 · HLS 인터페이스)</strong></summary>

- **처리 세부:**
  - 비닝·디모자이킹: `BINNING(1)`은 2×2 인접 RGGB 셀 경계 클램프 후 동일 색 평균(`R=sum_r/4`, `G=sum_g/8`, `B=sum_b/4`), `SUBSAMPLE(0)`은 단일 RGGB 셀(`R=r`, `G=(g0+g1)/2`, `B=b`)
  - 이득 및 WB: `gain_q8=(512*wb_q8)>>8`, `[0, 4095]` 클램프(적응형 AWB 없음)
  - 가드: null 또는 비양수 크기 입력 시 `out_width=out_height=0` 반환
- **핵심 상수:** `RAW12_MAX=4095`, `BLC_LEVEL12=16`(`1<<4`), `BLC_MUL_Q8=257`, `EXPOSURE_GAIN_Q8=512`(2.0×), `WB_R_Q8=286`, `WB_G_Q8=256`, `WB_B_Q8=307`, `CCM_Q8={{288,-24,-8},{-24,296,-16},{-16,-32,304}}`, `GAMMA2_LUT[256]`(`0..255`), `LOOP_TRIPCOUNT` y `1..540` / x `2..960`, 내측 루프 `#pragma HLS PIPELINE II=1` (요청 II=1, 합성 II=16 — 출력 화소당 RAW 16회 읽기 대 단일 `m_axi` 읽기 포트)
- **HLS 인터페이스:** `raw_bayer`(`m_axi gmem0`, `depth=2048`) → `rgb_out`(`m_axi gmem1`, `depth=2048`), 인자 레지스터는 `s_axilite control`에 유지하고, 보드 top의 `return`은 `ap_ctrl_hs`로 RM 제어 래퍼에 연결한다

</details>

---

### 1.3 기준 모델 검증 데이터 (기준 벡터 CSV)

독립 Python 구현에서 생성해 고정한 비트 단위 회귀 검증 픽스처다.

- **`vectors/NormalISP_vectors.csv`** · 🟢 *v2 존재*\
  **10개 케이스** · 입력 RAW **528화소** / 기대 RGB(`0x00RRGGBB`) **528화소** (해상도 보존, `awb_mode` 0/1 포함)
  <details>
  <summary>열 구조 및 케이스 상세</summary>

  - 열 구조: `case,in_w,in_h,awb_mode,out_w,out_h,kind,idx,val`
  - 케이스: `8×8` 8개(`flat_mid_awb_off/on`, `flat_dark_awb_on`, `gradient_awb_off/on`, `blue_cast_awb_off/on`, `saturated_awb_on`), `5×3` 1개(`odd_dims_awb_on`), `1×1` 1개(`one_pixel_awb_on`)

  </details>

- **`vectors/LowlightISP_vectors.csv`** · 🟢 *v2 존재*\
  `BLC=16` 반영본 · **11개 케이스** · 입력 RAW **592화소** / 기대 RGB(`0x00RRGGBB`) **147화소** (절반 해상도, `bin_mode` 0/1 포함)
  <details>
  <summary>열 구조 및 케이스 상세</summary>

  - 열 구조: `case,in_w,in_h,bin_mode,out_w,out_h,kind,idx,val`
  - 케이스: `8×8→4×4` 9개(`flat_mid`, `flat_dark`, `flat_near_floor`, `gradient`, `gradient_subsample`, `noisy_dark`, `noisy_dark_subsample`, `hard_edge`, `saturated`), `5×3→2×1` 1개(`odd_dims`), `1×1→1×1` 1개(`one_pixel`)

  </details>

---

### 1.4 테스트와 합성 결과

> 빌드 명령과 전체 결과는 `hls/RESULTS.md`를 기준으로 한다(2026-11-23, Vitis HLS 2024.1, `xczu7ev-ffvc1156-2-e`, 클럭 4 ns, Tcl 모드).

- **4단계 검증 체계:** 소프트웨어에서 실보드까지 ① **Python 기준 구현**(동일 RAW 기능·출력 확인) → ② **HLS C-sim**(합성 대상 C/C++ 화소 단위 대조) → ③ **RTL co-sim**(생성 RTL과 C/C++ 동일 테스트벤치 비교) → ④ **ZCU104 실보드 검증**(실제 출력·인터페이스·모드 전환·검출 확인) 순으로 검증한다.
- **C-sim 테스트벤치 (🟢 v2 존재):** `NormalISP/NormalISP_reference_tb.cpp`는 `NormalISP_dev`를 호출해 기준 CSV 10개 케이스를 화소 단위로 대조하고, `awb_mode`가 `AWB_ON`인 케이스에서는 `NormalISP()`(보드/DFX 최상위) 출력이 `NormalISP_dev`와 같은지도 확인한다. `LowlightISP/LowlightISP_reference_tb.cpp`도 같은 구조로 11개 케이스를 검사한다. 두 테스트벤치는 CSV 로더 `hls/reference_csv.hpp`를 쓰며, v2의 `NormalISP`·`LowlightISP` 함수를 직접 호출한다.
- **정본 테스트와의 차이:** 정본 `NormalISP_tb.cpp`·`LowlightISP_tb.cpp`는 구조·정상성 7항목만 검사하고 기준 CSV를 읽지 않는다. 정본 `hls/tests/test_default_isp_csim.cpp`·`test_lowlight_isp_csim.cpp`는 CSV를 대조하지만 정본 함수가 아닌 중복 사본(`default_isp`, `lowlight_isp`)을 호출한다. v2 테스트벤치는 두 한계를 함께 해소한다.
- **결과 요약 (`hls/RESULTS.md` 기록):**

  | ISP | C-sim | 추정 클럭 (목표 4 ns) | LUT / FF / DSP / BRAM_18K | 달성 II |
  |---|---|---|---|---|
  | NormalISP | PASS 10/10 | 2.920 ns (uncertainty 1.08 ns) | 12,812 / 9,512 / 28 / 4 | AWB 스캔 1, RGB 처리 9 |
  | LowlightISP | PASS 11/11 | 2.920 ns (uncertainty 1.08 ns) | 7,041 / 4,913 / 14 / 4 | 16 (요청 1) |

  C/RTL co-sim과 RTL export(IP catalog)도 두 ISP 모두 통과한 것으로 기록되어 있다(상세는 `hls/RESULTS.md`).
- **달성 II의 한계:** 두 ISP의 화소 루프에서 단일 읽기 포트(`m_axi gmem0`) 제약으로 `HLS 200-885` 경고가 발생했다. LowlightISP는 출력 화소당 `raw[]` 16회 읽기로 II=16(요청 II=1), NormalISP는 3×3 창 읽기로 자동 파이프라인된 RGB 루프에서 II=9를 기록했다. 보드 실험은 저장된 프레임을 재생했다. LowlightISP 설계 문서 §5

---

## 2. DFX

> **튜토리얼 대응:** 2장 DFX 전환 · **저장소:** `JNU_DFXISP_DFX` · **연구 흐름 위치:** 1단계(장면 조도 판정과 DFX 전환 트리거 생성), 3~4단계(DFX 구현)

PL 안에서 재구성되지 않는 부분(**PL 정적 요소**)과 이를 통해 두 ISP를 RP에 교체하는 구조를 다룬다. 장면 판정(checker), 전환 트리거와 안전 제어(`dfx_shell`), DFX 구현 결과 순서로 구성한다.

```text
dfxisp_v2/
├── checker/                        # HLS 코어, 연구용 TB, RTL 4종, RTL TB 3종
│   ├── checker.hpp / checker.cpp   # 🟢 v2 존재
│   ├── checker_reference_tb.cpp    # 기준 계산 C-sim·C/RTL co-sim
│   ├── checker_hysteresis.v        # 🟢 v2 존재
│   ├── dfxc_trigger_adapter.v      # 🟢 v2 존재
│   ├── pr_latency_probe.v          # 🟢 v2 존재
│   ├── checker_ip.v                # 🟢 v2 존재 (최종 통합 BD 기준본)
│   ├── README.md                   # 🟢 v2 존재
│   └── tb/                         # 🟢 v2 존재 (RTL 테스트벤치 3종)
└── dfx_shell/                      # 🟢 v2 존재 (DFX 제어·안전·ICAP 브리지 RTL 4종 + README)
    ├── dfx_safety_guard.v
    ├── axi_response_error_observer.v
    ├── axi_response_monitor_wrapper.v
    ├── icap_dfx_bridge.v
    └── README.md
```


---

### 2.1 장면 조도 판정 (PL 정적 요소 — Scene Checker)

`checker.hpp`는 주석 정리를 제외한 코드가 정본과 동일하다(`g++ -E -P` 대조). `checker.cpp`는 정본과, checker RTL 4개는 TF 패키지 소스와 바이트 단위로 일치한다(`cmp` 대조).

> **연구 흐름 위치:** 1단계 — 장면 조도 판정 + DFX 전환 트리거 생성 (PL 정적 요소)

#### 1) `checker/checker.hpp` · 🟢 *v2 존재*

PL 정적 요소 장면 판정기의 핵심 로직 헤더로, 외부 헤더 의존성 없이 열거형을 인라인 정의한다.

- **모드 및 플래그:** <kbd>NORMAL (0)</kbd>, <kbd>LOW_LIGHT (1)</kbd>, <kbd>AUTO (2)</kbd> / <kbd>ABOVE_ENTER (1&lt;&lt;0)</kbd>, <kbd>BELOW_EXIT (1&lt;&lt;1)</kbd>
- **정수 판정식 (`checker_select_mode`, `AUTO` 모드, $N = W \times H$):**

$$\text{dark} = \sum_{i=0}^{N-1} \mathbb{I}\!\left(\text{raw}[i] < T_{\text{dark}}\right)$$

$$\text{dark} \times 100 > 64 \cdot N \;\Rightarrow\; \texttt{ABOVE\_ENTER}, \qquad \text{dark} \times 100 < 60 \cdot N \;\Rightarrow\; \texttt{BELOW\_EXIT}, \qquad \text{dark} \times 100 > 62 \cdot N \;\Rightarrow\; \texttt{LOW\_LIGHT}$$

<details>
<summary><strong>📋 상세 스펙 (핵심 상수 · 오버로드 · 입출력)</strong></summary>

- **핵심 상수:** `DARK_RATIO_PCT=62`, `HYST_ENTER_PCT=64`, `HYST_EXIT_PCT=60`, `LOOP_TRIPCOUNT min=16 max=2073600`
- **강제 모드 동작:** <kbd>NORMAL</kbd> / <kbd>LOW_LIGHT</kbd> 입력 시 `dark_count=0`과 대응 플래그를 즉시 반환 (`checker_select_mode` 2개 오버로드)
- **입출력:** 입력 `raw(uint16_t*)`, `width`, `height`, `mode`, `dark_pixel_threshold`, `verdict_pct`, `enter_pct`, `exit_pct` / 출력 반환값(선택 모드), `hyst_flags`, `dark_count`
- **실운용 임계값:** 보드 실운용 `dark_pixel_threshold` = **256** (`raw12`, `16<<4`, 8비트 환산 16 미만 화소, 출처: `dfxisp_essen/experiment_v2/app/zcu_modes.py:33`, `s_axilite` 런타임 인자로 전달)
- **판정 후보 비교 및 임계값 보정(Calibration):**
  - 후보군 비교: `C0`(`dark50 > 0.80`), `C1`(`dark16 > 0.62`), `C2`(`dark16 > 0.55`), `C3`(`logmean < -3.218`), `C4`(`dark16 > 0.48` & `entropy < 5.55`). `dark16` 비율은 화소 비교와 누적만으로 계산이 단순해 로그·엔트로피 기반 후보 대비 하드웨어 연산 부담이 크게 낮다.
  - 중심 임계값 선정: 재현율(TPR)과 오탐률(FPR)의 차인 Youden 지수($J = \text{TPR} - \text{FPR}$)를 최대화하는 지점으로 **62%**를 채택했다(**$J = 0.936 - 0.089 = 0.847$, $\text{AUC} = 0.977$**; 초기 dark8~16 AUC 보정은 RAW-like 기반이며 실제 RAW 보드 평가와 구분).
  - 히스테리시스 및 시간축 안정화: 단일 기준(62%)에서는 경계 부근의 프레임 간 흔들림(Jitter)으로 잦은 전환이 발생하므로 60~64% 완충 구간(진입 64%, 이탈 60%)을 설정했다. 내부 시뮬레이션에서 100프레임당 전환이 단일 기준 **1.5회 → 히스테리시스 0회**로 억제되었다. (공간적 경계 변동을 흡수하는 히스테리시스와 별도로, 일시적 그림자·광원 변화를 거르기 위한 연속 3프레임 조건도 초기 설계에서 검토되었으나, 보드 실운용에서는 64%/60% 히스테리시스와 프레임 경계 안전 전환 조합을 사용한다.)

</details>

#### 2) `checker/checker.cpp` · 🟢 *v2 존재*

PL 정적 요소 장면 판정기의 HLS 합성 최상위 함수 `checker_scan` 래퍼다. `!raw_bayer || width <= 0 || height <= 0` 가드 시 `selected_mode=NORMAL`, `hyst_flags=BELOW_EXIT`, `dark_count=0`을 즉시 반환한다.

```cpp
extern "C" void checker_scan(
    const uint16_t* raw_bayer, int width, int height, int mode,
    uint16_t dark_pixel_threshold,
    int verdict_pct, int enter_pct, int exit_pct,
    int* selected_mode, int* hyst_flags, int* dark_count);
```

<details>
<summary><strong>🔌 HLS 인터페이스 상세</strong></summary>

- `raw_bayer`: `m_axi`, `bundle=gmem0`, `offset=slave`, `depth=2048`, `max_widen_bitwidth=128` + `s_axilite`
- 제어 입출력(`width`, `height`, `mode`, `dark_pixel_threshold`, `verdict_pct`, `enter_pct`, `exit_pct`, `selected_mode`, `dark_count`, `return`): `s_axilite`, `bundle=control`
- `hyst_flags`: `ap_vld` (후단 RTL 히스테리시스 블록 `checker_hysteresis.v` 직결용)

</details>

#### 3) `checker/checker_hysteresis.v` · 🟢 *v2 존재*

PL 정적 요소 Schmitt 히스테리시스 모드 중재기 및 PR 트리거 생성 RTL 모듈이다.

- **역할:** `checker_scan`의 `hyst_flags`(`above_enter`, `below_exit`)와 `flags_vld` 펄스를 받아 안정 모드(`mode`, 리셋 시 `0=NORMAL`)를 유지하고, 모드 전환 시 `pr_trigger`를 올려 `pr_busy` ack 수신 즉시 해제한다. 요청 대기 또는 재구성 중(`pr_trigger || pr_busy`)에는 판정을 동결하며, 전환 직후 `DWELL_FRAMES` 동안 재전환을 억제한다.
- **파라미터 및 입출력:** 파라미터 `DWELL_FRAMES=1`(기본값, 카운터 폭 `DWELL_W` 자동 계산) / 입력 `clk`, `rst_n`, `flags_vld`, `above_enter`, `below_exit`, `pr_busy` / 출력 `pr_trigger`, `mode`

#### 4) `checker/dfxc_trigger_adapter.v` · 🟢 *v2 존재*

`checker_hysteresis.v`와 AMD DFX Controller IP(PG374) 사이를 연결하는 어댑터 RTL 모듈이다.

- **역할:** `pr_trigger && !pr_busy` 조건에서 `mode`에 따라 one-hot 하드웨어 트리거 `vs_hw_triggers`(`2'b01`=Normal, `2'b10`=Lowlight)를 생성하고, `pr_busy = vs_rm_shutdown_req | vs_rm_decouple`, `vs_rm_shutdown_ack = vs_rm_shutdown_req & rm_ap_idle`을 조합 논리로 합성한다.
- **입출력:** 입력 `clk`, `rst_n`, `mode`, `pr_trigger`, `vs_rm_shutdown_req`, `vs_rm_decouple`, `rm_ap_idle` / 출력 `pr_busy`, `vs_hw_triggers[1:0]`, `vs_rm_shutdown_ack`

#### 5) `checker/pr_latency_probe.v` · 🟢 *v2 존재*

`checker_ip.v` 내부(`u_probe`)에서 PG374 경계 지연을 계측하는 보조 RTL 모듈이다.

- **역할:** 제어 경로에 개입하지 않고 `vs_rm_shutdown_req`→`vs_rm_shutdown_ack` 구간(`drain_cycles`)과 `trigger_seen`→`vs_rm_decouple` 해제 구간(`swap_cycles`)을 카운트해 `meas_valid` 펄스로 결과를 래치한다.
- **입출력:** 입력 `clk`, `rst_n`, `trigger_seen`, `vs_rm_shutdown_req`, `vs_rm_shutdown_ack`, `vs_rm_decouple` / 출력 `drain_cycles[31:0]`, `swap_cycles[31:0]`, `meas_valid`

#### 6) `checker/checker_ip.v` · 🟢 *v2 존재 (TF 최종본 기준)*

`checker_scan`, `checker_hysteresis`, `dfxc_trigger_adapter`, `pr_latency_probe`를 통합하는 PL 정적 요소 래퍼 RTL이다.

- **역할:** `checker_scan`의 `s_axi_control`(7-bit 주소)과 `m_axi_gmem0`(미사용 AXI USER 포트 제거, 응답 USER `1'b0` 고정)를 외부로 연결하고, `hyst_flags_ap_vld` 기준 `frame_cnt`와 `meas_valid` 기준 `swap_cnt`를 집계해 읽기 전용 `s_axi_status`(6-bit 주소, 쓰기 시 `SLVERR`) 맵(`0x00 stable_mode`, `0x04 frame_cnt`, `0x08 swap_cnt`, `0x0C drain_cycles`, `0x10 swap_cycles`)으로 노출한다.
- **파라미터 및 입출력:** 파라미터 `DWELL_FRAMES=1` / 포트 `aclk`, `aresetn`, `s_axi_control_*`, `checker_interrupt`, `m_axi_gmem0_*`(USER 포트 제외), `s_axi_status_*`, `vs_hw_triggers[1:0]`, `vs_rm_shutdown_req`, `vs_rm_shutdown_ack`, `vs_rm_decouple`, `rm_ap_idle`

---

### 2.2 PL 정적 요소: DFX 전환 제어, 안전, ICAP 브리지 (`dfx_shell/`)

> **연구 흐름 위치:** PL 정적 요소 — DFX 전환 제어/안전 (상세: `dfx_shell/README.md`)

**안전 전환(Safe Swap) 6단계 절차 및 Fail-closed 원칙:**
1. 이전 프레임의 처리 완료와 회로의 유휴 상태(`rm_ap_idle`) 확인
2. `AXI Shutdown Manager`로 새 요청 차단(Shutdown)
3. `CTRL`, `GMEM0`, `GMEM1` 세 경로의 진행 중 전송 종료(drain) 각각 확인
4. `DFX Decoupler`로 RP와 PL 정적 요소를 격리하고 `ICAPE3`로 부분 비트스트림 적재
5. 목표 RM 식별과 초기 준비 상태를 확인한 뒤 격리 해제
6. 새 RM 재시작 및 다음 프레임 처리

이 절차는 ① **프레임 사이에서만 교체**, ② **각 단계의 안전 조건을 신호로 확인한 뒤 진행**, ③ **확인된 상태만 성공으로 인정**의 세 기준을 따른다. 다음 **4가지 FAULT 조건**(단계별 대기 시간 초과, 읽기 값과 기대 상태의 불일치, 제어/메모리 버스 오류, 목표와 다른 RM 적재) 중 하나라도 발생하면 허가·활성화 신호를 즉시 해제하고 정지(Fail-closed)하며, 자동 재시도 없이 외부의 명시적 복구로만 재개한다.

#### 7) `dfx_shell/dfx_safety_guard.v` · 🟢 *v2 존재*

트리거 발행 전 `permit`/`commit` 승인, 취소, 타임아웃, fault 래치를 담당하는 사용자 안전 게이트 RTL이다.

- **역할:** `ctrl[7:0]`(`[0]=enable [1]=permit [2]=commit [3]=cancel [4]=fault [5]=recover [6]=recovery_verified`)과 DFXC/drain/RM 상태를 감시해, 안전 조건 충족 시에만 1사이클 `hw_triggers`와 `shutdown_ack`를 출력한다. 트리거 발행 전(`pending`)에만 취소를 허용하며, `inflight` 중 취소나 오류·타임아웃 발생 시 fail-closed `fault`를 래치한다.
- **파라미터 및 입출력:** 파라미터 `TIMEOUT_CYCLES=1024` / 입력 `clk`, `rst_n`, `ctrl[7:0]`, `candidate[1:0]`, `rm_idle`, `drain_ctrl`, `drain_read`, `drain_write`, `shutdown_req`, `decouple`, `event_error`, `status_valid`, `dfx_status[31:0]` / 출력 `hw_triggers[1:0]`, `shutdown_ack`, `guard_status[31:0]`

#### 8) `dfx_shell/axi_response_error_observer.v` · 🟢 *v2 존재*

정적 PL 클럭에서 AXI 읽기/쓰기 응답의 `SLVERR`/`DECERR`(`rresp[1]`/`bresp[1]`)을 수동 감시하는 오류 관측기 RTL이다.

- **역할:** `rvalid && rready && rresp[1]` 또는 `bvalid && bready && bresp[1]` 발생 시 `read_fault`/`write_fault`를 래치하고, 조합 선행 신호 `fault_now`를 즉시 출력한다. `safe_reset_req && safe_reset_confirm && quiescent && !rvalid && !bvalid`일 때만 해제된다(보조 모듈 `response_authorization_gate` 포함).
- **입출력:** 입력 `clk`, `rst_n`, `rvalid`, `rready`, `rresp[1:0]`, `bvalid`, `bready`, `bresp[1:0]`, `safe_reset_req`, `safe_reset_confirm`, `quiescent` / 출력 `read_fault`, `write_fault`, `fault_now`, `fault_hold`

#### 9) `dfx_shell/axi_response_monitor_wrapper.v` · 🟢 *v2 존재*

기존 AXI4 연결을 유지한 채 `axi_shutdown_gmem0/M_AXI`와 `axi_shutdown_gmem1/M_AXI`를 수동 감시하기 위한 `MONITOR` 모드 BD 래퍼 RTL이다.

- **역할:** `mon_gmem0`(읽기 응답)과 `mon_gmem1`(쓰기 응답) 전 포트를 입력으로 받아 내부 `axi_response_error_observer`에 연결하고, `fault_now`를 `dfx_controller_0/vsm_VS_0_event_error`와 OR해 `safety_guard/event_error`로 전달한다.
- **입출력:** 입력 `clk`, `rst_n`, `mon_gmem0_*`, `mon_gmem1_*`, `safe_reset_req`, `safe_reset_confirm`, `quiescent` / 출력 `read_fault`, `write_fault`, `fault_now`, `fault_hold`

#### 10) `dfx_shell/icap_dfx_bridge.v` · 🟢 *v2 존재*

DFX Controller와 Zynq UltraScale+ `ICAPE3` 프리미티브를 연결하는 PL 정적 요소 브리지 RTL이다.

- **역할:** DFX Controller 기준 포트명으로 `ICAPE3`를 인스턴스한다(`icap_o` → `ICAPE3.I`, `ICAPE3.O` → `icap_i`).
- **입출력:** 입력 `icap_clk`, `icap_o[31:0]`, `icap_csib`, `icap_rdwrb` / 출력 `icap_i[31:0]`, `icap_avail`, `icap_prdone`, `icap_prerror`

---

### 2.3 DFX 구현과 최종 연결 구조

![그림 4.5](paper_fig/fig4_5_ip_composition.png)

**그림 4.5. PL 정적 요소와 재구성 영역의 IP.**

> **연구 흐름 위치:** 3~4단계 — 패브릭 DFX 구현(`pr_verify`)과 보드 통합 블록 디자인(BD)

**1단계 구현 결과 (2026-09-23)[^6]** — 검증된 NormalISP 보드 셸을 PL 정적 요소로 쓰고, HLS가 생성한 IP 래퍼 전체를 RP로 지정했다(내부 `inst` 셀을 RP 경계로 잡으면 합성 후 최적화로 Normal→Lowlight 포트가 맞지 않았다).

| 항목 (완성 설계 기준) | Normal | Lowlight |
|---|---:|---:|
| WNS @ 100 MHz | +3.102 ns | +2.830 ns |
| DRC 오류 / Critical warning | 0 / 0 | 0 / 0 |
| LUT / DSP / BRAM tile | 8,477 / 28 / 1.5 | 7,752 / 14 / 1.5 |

`pr_verify` 통과(파티션 핀 121개, 정적 셀 10,212개 비교, 호환). 비트스트림 크기는 full 19,311,229 B, partial Normal 1,504,826 B, partial Lowlight 1,476,154 B이다.

**최종 통합 BD의 트리거·안전 경로[^7]** — `unified_final_v2/gate_reports/source_paths.txt`가 소스 설계로 가리키는 `unified_work/frame_idle_safety_gate/corrective_contract/timeout_fixed`의 BD에서 확인한 연결이다.

```text
checker_ip ──vs_hw_triggers(후보)──▶ safety_guard ──hw_triggers──────▶ dfx_controller
isp_rp.rm_ap_idle ──rm_idle──▶ safety_guard, checker_ip
dfx_controller.rm_shutdown_req ─▶ AXI Shutdown Manager ×3(제어·gmem0·gmem1), checker_ip, safety_guard
AXI Shutdown Manager ×3 .in_shutdown ─▶ safety_guard (drain 확인)
safety_guard ──shutdown_ack──▶ dfx_controller ;  dfx_controller.rm_decouple ─▶ DFX Decoupler, checker_ip, safety_guard
PS permit GPIO ──ctrl──▶ safety_guard ;  safety_guard.guard_status ─▶ GPIO
AXI 응답 관측기(response_observer) ─▶ safety_guard.event_error
```

- **`rm_idle`은 RM의 실제 `ap_idle`이다.** TF와 V2 모두 `rm_ap_idle`을 가드와 checker에 전달한다.
- **가드와 어댑터는 직렬이다.** `checker_ip` 내부 `dfxc_trigger_adapter`가 만든 후보 트리거를 `safety_guard`가 `candidate`로 받아 게이트하고, DFX Controller의 `rm_shutdown_ack`는 가드가 만든다.
- DPU(`dpuczdx8g_0`)와 DPU용 클럭·SmartConnect도 같은 BD에 있으나 이 절의 범위 밖이다(§3).
- **Pblock.** 최종 `isp_rp_floorplan.xdc:1–4`에 `pblock_isp_rp`, 1단계와 같은 클럭 리전 `X1Y0:X2Y0`, `SNAPPING_MODE=ON`이 설정되어 있다. 최종 구현 보고서 `unified_final_v2/gate_reports/{normal,lowlight}_utilization_pblock.rpt:36–48`의 `CONTAIN_ROUTING`과 `EXCLUDE_PLACEMENT`는 모두 1이다.
- **비트스트림 주소·크기.** `TF/edit_bd.tcl:14–26`과 최종 BD의 DFXC `ALL_PARAMS`에 RM_0 Normal `0x70800000`, RM_1 Lowlight `0x70A00000`, 각각 1,447,292 B가 설정되어 있다. PS는 해당 DDR 주소에 파셜을 적재하고 크기와 읽기 값을 확인한다(`experiment_v2/app/zcu_runtime.py:21–29,119–131`). 런타임 DFXC 주소·크기 쓰기는 보드 전환 코드에서 사용하지 않는다. 최종 통합 BD 조사

#### RM 제어 방식 변경(정본 대비)

| 항목 | TF | V2 |
| --- | --- | --- |
| HLS 블록 제어 | `s_axilite`의 AP_CTRL | `ap_ctrl_hs`의 개별 핀을 공유 RTL 래퍼에 연결 |
| 외부 idle | 생성 Verilog 후처리에서 `assign rm_ap_idle = ap_idle;` 추가(`TF/idle_ip_repo/NormalISP/hdl/verilog/NormalISP.v:277`) | RTL 래퍼가 코어의 `ap_idle`을 RP 경계로 전달 |
| PS 접근 | AP_CTRL의 start, done, idle | 래퍼가 같은 비트를 제공하며 인터럽트 레지스터와 auto-restart는 0으로 읽힘 |
| 연산·인터페이스 | 원래 ISP 연산, AXI-Lite 인자 오프셋, RP 포트 | 기준 벡터 비트 일치, 인자 오프셋과 RP 포트 일치 |

2차 탐색에서는 AXI-Lite 제어를 보존하면서 지속적인 idle 핀을 제공하는 HLS 단독 후보를 찾지 못했다. 방안 B는 블록 제어를 분리하고 PS가 쓰는 AP_CTRL 동작을 RM 내부의 직접 작성 RTL에서 구현한다. XSim에서 두 RM 각각 8×8 입력 3개와 연속 재시작을 통과했고, RP 경계의 포트 이름·방향·폭은 양 RM과 TF 사이에서 일치했다. 2차 탐색 결과 · 래퍼 계약 · 체크포인트 1

V2의 DPU 제외 통합 BD는 TF와 동일한 100 MHz PL0, PS 제어 주소 5개 및 DFXC 부분 비트스트림 설정을 사용한다. Vivado의 `validate_bd_design`을 통과했으며 DPU 관련 연결과 SmartConnect 포트 번호를 제외한 비교에서 신호 네트 30개와 인터페이스 네트 18개가 일치했다. 체크포인트 2

두 DFX 구성의 배선 후 WNS/TNS/WHS는 각각 +3.750/0/+0.010 ns이고, `pr_verify -full_check`가 통과했다. Normal 전체 비트스트림 1개와 부분 비트스트림 2개를 생성했다. 두 ICAP 페이로드는 각각 1,447,292 B로, DFXC의 크기 설정과 일치한다. 이 빌드의 보드 전환 확인은 (확인 필요). 구현 보고서 · 비트스트림 보고서

#### V2 재현 결과 (DPU 제외, 2026-11-23)

Vivado 2024.1(`xczu7ev-ffvc1156-2-e`, PL0 100 MHz)에서 DPU와 DPU 전용 클럭·AXI·IRQ 경로를 제외한 DFX 구성을 끝까지 재현했다(체크포인트 2~5). 아래 수치는 각 체크포인트 요약과 원본 보고서(`build/vivado/reports/`)에서 대조해 확인했다.

| 단계 | 항목 | V2 재현 결과 (DPU 제외) | 원본 보고서 |
| --- | --- | --- | --- |
| CP2 | 통합 BD 검증 | `validate_bd_design -force` 통과, TF 대비 신호 네트 30/30 · 인터페이스 네트 18/18 일치, PS 주소 5개(`0xA0000000`, `0xA2000000`, `0xA3000000`, `0xA3010000`, `0xA3020000`, 각 64 KiB), DFX aperture DRC 오류·경고 0건 | `CHECKPOINT2.md`, `cp2_connection_compare.txt` |
| CP3 | 합성 자원 (LUT / FF / RAMB18 / DSP) | 상위(Normal 포함) 20,832 / 29,322 / 4 / 40 · PL 정적 요소(차감) 15,419 / 22,028 / 1 / 12 · Normal RM 5,413 / 7,294 / 3 / 28 · Lowlight RM 4,662 / 5,076 / 3 / 14 | `synth_1_hier.rpt`, `isp_rp_inst_0_synth_1_hier.rpt`, `isp_rp_lowlightISP_inst_0_synth_1_hier.rpt` |
| CP4 | 구현 타이밍·배선·DRC (@100 MHz) | 두 구성 모두 WNS/TNS/WHS **+3.750 / 0.000 / +0.010 ns**, 실패 엔드포인트 0, 배선 오류 0, DRC 오류 0, Critical Warning 0, DRC 경고 Normal 81건 / Lowlight 50건 (권고 각 2건) | `normal_timing.rpt`, `lowlight_timing.rpt`, `normal_route.rpt`, `lowlight_route.rpt`, `normal_drc.rpt`, `lowlight_drc.rpt` |
| CP4 | 구현 자원 (LUT / FF / RAMB18 / DSP) | 전체 Normal 18,370 / 26,887 / 4 / 40 · Lowlight 17,631 / 24,670 / 4 / 26 · PL 정적 요소(차감) 13,110 / 19,595 / 1 / 12 | `normal_hier.rpt`, `lowlight_hier.rpt` |
| CP4 | pblock 사용률 (`X1Y0:X2Y0`, 가용 18,880 / 37,760 / 24 / 216) | Normal: LUT 5,260 (27.86%), FF 7,292 (19.31%), BRAM 1.5 (6.25%), DSP 28 (12.96%)<br/>Lowlight: LUT 4,521 (23.95%), FF 5,075 (13.44%), BRAM 1.5 (6.25%), DSP 14 (6.48%) | `normal_pblock.rpt`, `lowlight_pblock.rpt` |
| CP5 | `pr_verify` 통계 | RM 1, 파티션 핀 198, PL 정적 요소 타일 29,573, 사이트 2,750, 셀 39,234, 배선 노드 459,398, 배선 PIP 429,255 — 두 체크포인트 호환(`are compatible`) | `pr_verify.log` |
| CP5 | 비트스트림 크기 | `full_normal.bit` 19,311,212 B · `partial_{normal,lowlight}.bit` 각 1,447,425 B · `partial_{normal,lowlight}.{bin,icap.bin}` 각 **1,447,292 B** (DFXC `BS SIZE=1447292` 일치) | `bitstream_sha256.txt`, `CHECKPOINT5.md` |

- **1단계(2026-09-23)와 V2 재현 구분:** 1단계는 PS·SmartConnect·AXI-Lite 어댑터만 포함한 최소 셸(전체 LUT 8,477/7,752, `pr_verify` 파티션 핀 121, 정적 셀 10,212)이었고, V2 재현은 여기에 `checker_ip`, `safety_guard`, `dfx_controller_0`, `dfx_decoupler_0`, AXI Shutdown Manager 3개, `response_observer`, `icap_dfx_bridge_0`을 통합한 PL 정적 요소(Static Logic) 구성이다.
- **최종 통합 설계(TF)와 비교 범위:** 이번 V2 재현은 DPU(`dpuczdx8g_0`)와 DPU 전용 클럭·SmartConnect를 제외한 구성이므로, 전체 LUT/FF/DSP 및 전역 WNS(TF의 +0.064 ns는 DPU 클럭 위저드 경로)는 TF와 직접 비교하지 않는다.
- **갱신된 확인 사항과 미확인 항목:** 통합 BD 검증 통과 및 V2 partial `.bin`/`.icap.bin` 크기(1,447,292 B)와 DFXC `BS SIZE` 설정 일치를 확인했다. V2 생성 비트스트림의 ZCU104 실보드 동작과 10월 POR 수정 보드 비트스트림·TF 설계 간 구성 프레임 단위 계보는 `(확인 필요)`. 체크포인트 3 · 체크포인트 4 · 체크포인트 5

#### V2 통합 하드웨어 후보 재현 결과 (6장용: DFX + 두 ISP + DPU + XSA, 2026-11-24)

> 이 결과는 4장(DPU 전용) 산출물이 아니라 **6장 End-to-End용 통합 하드웨어 후보**(`build/vivado_dpu/`)다.

기존 `vivado/build_static_bd.tcl`·`vivado/build_dfx.tcl`에 `WITH_DPU=1` 분기를 추가해(`WITH_DPU=0` 경로는 수정 전후 BD `get_bd_cells`/`nets`/`intf_nets`/`addr_segs` 및 `write_bd_tcl` diff **0줄** 확인, 기존 `build/vivado/` 미변경) 별도 폴더 `build/vivado_dpu/`에서 DPU(`xilinx.com:ip:dpuczdx8g:4.1`, B4096, `URAM_N_USER=46`, `clk_wiz_0` 600/300 MHz, `smc_dpu_{instr,data0,data1}` → HPC0/HP1/HP2, 제어 `0xA1000000`/16 MiB, `xlconcat_0` → `pl_ps_irq0`)를 통합한 전체 흐름(CP2~CP5 + `.xsa` 내보내기)을 재현했다.

| 단계 | 항목 | V2 재현 결과 (DPU 포함) | 근거 |
| --- | --- | --- | --- |
| CP2 | 통합 BD 검증 | `validate_bd_design -force` 통과 (33초, 오류·CW 0건), 29개 IP 인스턴스·주소 6개·DPU 파라미터 22종 모두 TF BD와 일치 | `build/vivado_dpu/cp2.log` |
| CP3 | 합성 | PL 정적 요소(DPU 포함) + 두 RM 합성 완료 (1,732초) | `build/vivado_dpu/cp3.log`, `reports/synth_1_utilization.rpt` |
| CP4 | 구현 타이밍·DRC | 두 구성 모두 WNS/TNS/WHS **+0.012 / 0.000 / +0.010 ns** (실패 엔드포인트 0 / 501,120), DRC 오류 0 · CW 0 (경고 Normal 674 / Lowlight 643, 권고 각 1), 소요 3,204초 | `build/vivado_dpu/reports/{normal,lowlight}_{timing,drc}.rpt` |
| CP4 | 구현 자원 (LUT / FF / BRAM / URAM / DSP) | Normal: **83,519 / 142,549 / 84.5 / 46 / 750** (DPU 제외 대비 +65,149 / +115,662 / +82.5 / +46 / +710)<br/>Lowlight: **82,789 / 140,332 / 84.5 / 46 / 736** (`dpuczdx8g_0` 단독: 50,876 / 98,503 / 82.5 / 46 / 710) | `build/vivado_dpu/reports/{normal,lowlight}_{utilization,hier}.rpt` |
| CP4 | pblock 사용률 (`X1Y0:X2Y0`) | Normal: LUT 5,260 (27.86%), FF 7,292 (19.31%), BRAM 1.5 (6.25%), DSP 28 (12.96%)<br/>Lowlight: LUT 4,530 (23.99%), FF 5,075 (13.44%), BRAM 1.5 (6.25%), DSP 14 (6.48%) | `build/vivado_dpu/reports/{normal,lowlight}_pblock.rpt` |
| CP5 | `pr_verify` | RM 1, 파티션 핀 29, PL 정적 요소 타일 29,573, 사이트 21,491, 셀 254,905, 배선 노드 3,845,877 — 호환(`are compatible`) | `build/vivado_dpu/reports/pr_verify.log` |
| CP5 | 비트스트림·XSA | `full_normal.bit` 19,311,212 B · `full_normal.bin` 19,311,092 B · `partial_{normal,lowlight}.{bin,icap.bin}` 각 **1,447,292 B** (DFXC `BS SIZE` 일치) · `dfx_ch2_dpu_normal.xsa` **5,783,018 B** (`sha256: 3a0672f6aaeb92355e325bec1c2ec0cda67e496c3d7089e8ef9dcb3d427d0a7f`), 지문 `0x101000056010407` 일치, `vivado/verify_dpu_build.sh` 전 항목 PASS | `build/vivado_dpu/cp5.log`, `vivado/verify_dpu_build.sh` |

- **정본 XSA(`dfx_zcu104_timeout_fixed_normal.xsa`) 대조:** HWH 기준 IP 인스턴스 29종, PS 제어 주소 6개(`0xA0000000`, `0xA1000000`/16 MiB, `0xA2000000`, `0xA3000000`, `0xA3010000`, `0xA3020000`), DPU 핵심 파라미터 22종, DPU 마스터→PS HP/HPC 포트(`HPC0`/`HP1`/`HP2`), `clk_wiz_0` 600/300 MHz, IRQ0 경로가 모두 일치한다. 유일한 차이는 `isp_rp` 내부 슬레이브 인터페이스 이름(`s_axi` vs TF `s_axi_control`, 래퍼 구조 차이)과 XSA 내부 BD/비트스트림 파일명(`dfx_ch2.*` vs `NormalISP_zcu104_design1.*`)뿐이다. 이 XSA를 5장 PetaLinux 입력으로 교체했을 때의 DTB 생성·실보드 부팅·PR 전환 검증은 `(확인 필요)`.

---

### 2.4 checker 테스트

- **`checker` C-sim 테스트 및 RTL 테스트벤치**
  - **V2 HLS 검증.** `checker_reference_tb.cpp`는 연구용 독립 계산으로 합성 RAW의 조도 경계, 강제 모드와 입력 가드를 대조한다. C-sim 22/22, C/RTL co-sim 21/21, C-synth와 RTL 내보내기를 완료했다. 널 포인터 가드는 C-sim에서 검증했다. `hyst_flags[31:0]`와 `hyst_flags_ap_vld`는 RTL의 독립 출력이다. HLS 실행 결과
  - **정본 배치 하네스.** `dfxisp_essen/hls/results/tools/checker_hls_tb.cpp`와 `checker_hls_csim_tb.cpp`는 매니페스트 CSV로 실제 RAW를 입력하고 `checker_scan` 출력 세 개를 CSV로 기록한다. 정본 하네스의 임계값은 4096이며, V2 연구용 테스트와 보드 실운용 임계값은 256이다.
  - **RTL 테스트벤치 (🟢 v2 존재 — `checker/tb/`):**
    - `checker/tb/checker_hysteresis_tb.v`: Schmitt 밴드(인밴드 무변화), `pr_busy` ack까지 트리거 유지, 중복 트리거 방지, `DWELL_FRAMES=1` 억제 자가 검증 TB.
    - `checker/tb/checker_to_dfxc_tb.v`: `checker_hysteresis → dfxc_trigger_adapter → [PG374 계약 모델 BFM] → rm_ap_idle` 모델 연동 TB.
    - `checker/tb/checker_ip_tb.v`: `checker_scan` 합성 RTL 포함 `checker_ip` 통합 TB(AXI-Lite 맵 + 버스트 DDR 읽기 모델). `xvlog --sv` · `xelab` · `xsim`으로 V2 HLS 내보내기 RTL(`build/checker_scan/solution1/impl/verilog/*.v`) 및 TF 최종본 `checker_ip.v`와 함께 실행해 수정 없이 통과했다(`checker_ip_tb PASS: real HLS RTL, m_axi DDR model, ap_vld, runtime recalibration, status bank`, `frames=5 swaps=3 drain=4 swap=38`). `dut(.*)` 연결이 미사용 AXI USER 와이어 5개를 무시하므로 포트 호환이 확인되었다(로그: `build/handoff_tb/`).

---

## 3. AI

> **튜토리얼 대응:** 3장 Vitis AI(YOLOv8n 학습·양자화), 4장 DPU 연결 · **저장소:** `JNU_DFXISP_AI`

```text
ai/                                  🟢
├── models/                          🟢 학습된 입력과 보관 DPU 모델
├── arch/                            🟢 DPU 지문 설정
├── data/                            🟢 4장 테스트 10장 목록(`demo_list.txt`)과 보정 목록. 원본 이미지·라벨은 라이선스 때문에 미포함
├── board/run_detector.py             🟢 VART 실행과 numpy 후처리
├── scripts/                         🟢 재구축·검증·배포 스크립트
├── results/                         🟢 검출 JSON, 구조 및 검출 대조(주석 이미지는 로컬 재생성, 미포함)
└── README.md · DPU_CONFIG.md · BOARD_RUN.md · RESULTS.md
```

### 3.1 모델과 DPU 구성

객체 검출기는 ISP와 DFX의 평가 도구다. 보관된 YOLOv8n 체크포인트는 `person`, `car`, `bicycle` 3클래스를 사용한다. 서로 다른 해상도의 ISP 출력(`NormalISP` `1368×912`, `LowlightISP` `684×456`)은 PS에서 리사이즈·정규화한 뒤 모델의 `fix_point`에 맞춰 양자화되어 동일한 **INT8 RGB(NHWC)** 텐서(YOLOv8n `[1, 640, 640, 3]`, SSDLite `[1, 320, 320, 3]`)로 DPU에 전달된다. 두 ISP에 동일한 입력 변환을 적용하므로 같은 검출 모델을 그대로 사용할 수 있으나, LowlightISP의 출력 해상도 축소가 곧 DPU 연산량 감소로 직결되지는 않는다. DPU의 첫 서브그래프에서 박스 분포와 클래스 로짓을 받아 PS에서 numpy로 DFL·디코드·NMS를 실행한다. AI 파일과 입력 출처

### 3.2 학습 기록

10월 실험에서는 BASE `yolov8n.pt`의 활성화를 학습 전에 Hardswish로 치환했다. 야간 Normal과 Lowlight(BLC16) 두 뷰 및 주간 replay를 사용했다. 전체 파라미터를 학습하는 A_full과 앞 10층을 고정하는 B_freeze10을 비교했다. 기본 설정은 SGD, `lr0=0.002`, 30 epoch, 640 입력, 배치 16 및 지정 시드였다. 보드 SD 백업의 `v2live` 모델은 A_full 시드 0·1·2 컴파일본이다. 이번 PC에는 당시 작업 폴더와 학습 데이터가 없어 학습은 생략했다. 학습 코드 근거와 모델 해시

### 3.3 양자화와 컴파일 재구축

Vitis AI 3.5 CPU 컨테이너에서 체크포인트의 `state_dict` 355키를 이관해 분류 head를 복원했다. 재구축 당시 최초 데모 6장을 제외한 NOD·PASCALRAW 참조 JPG 128장으로 PTQ를 수행한 뒤 batch 1 xmodel을 내보내고 B4096에 컴파일했다. 최종 xmodel의 DPU 서브그래프는 1개이고 지문은 `0x101000056010407`이다. 4장 호스트 10장 검출 수는 SiLU FP32 44건, Hardswish FP32 62건, Hardswish INT8 60건이다. 10월 보정에는 학습 분할의 ISP 출력 PNG를 사용했다. 실행 결과

### 3.4 보드 DPU 추론 확인

정본 `dataset/test`의 PASCALRAW 5장과 NOD 5장을 재구축 모델, reference, v2live 3개로 각각 처리했다. 재구축 모델의 검출 60건이 호스트 INT8과 모두 대응했고, 45건이 같은 클래스·IoU 0.5 이상으로 GT에 대응했다. 재구축 모델의 첫 DPU 서브그래프 호출은 평균 66.1 ms/장, JPG 로드를 제외한 처리는 208.8 ms/장이었다. `2014_003044`, `DSC03927`은 기존 보정 목록에도 포함된다. 4장 결과는 정확도 평가가 아닌 DPU 동작 확인용이다. 실행 결과 · 보드 재생 절차

### 3.5 DPU IP 설정 및 4장 DPU 전용 하드웨어 재현

TF의 `dpuczdx8g_0`은 B4096·URAM 구성으로, 보드 조회에서 지문 `0x101000056010407`, 300 MHz, 1코어, Vivado 플로우를 확인했다. TF의 DPU 제어 주소는 `0xA1000000`이다. 명령 AXI는 HPC0, 두 데이터 AXI는 HP1·HP2를 사용한다. 클럭 위저드의 첫 출력은 600 MHz, 두 번째는 300 MHz다. DPU 연결과 보드 확인 · TF BD·XCI 키와 9월 계획 대조

**4장 DPU 전용 하드웨어 빌드 및 실보드 추론 확인 (2026-11-25, 초안):** `vivado/build_dpu_only.tcl`(`PR_FLOW` 비활성, 단일 구현)로 ISP·DFX 없이 PS + `dpuczdx8g:4.1`(B4096, `URAM_N_USER=46`, `0xA1000000`/16 MiB) + `clk_wiz_0`(600/300 MHz) + 1:1 SmartConnect 3개 + `xlconcat_0 → pl_ps_irq0`을 빌드했다(`WNS=+0.128 ns / TNS=0 / WHS=+0.010 ns`, 전체 LUT 58,195 · FF 106,086 · BRAM 82.5 · URAM 46 · DSP 710, `dpuczdx8g_0` 단독 LUT 50,842 · FF 97,990, 소요 2,147초, `vivado/verify_dpu_only.sh` 8/8 PASS). `dpu_only.bit.bin`(19,311,092 B, SHA-256 `1d17b63c…c8a9d1f`)을 `fpga_manager`(`flags=0`)로 ZCU104에 전체 재구성한 뒤 `xdputil query` 지문 `0x101000056010407`을 확인하고, 3장 재구축 모델(`yolov8n_dpu_v2rebuild.xmodel`)로 데모 6장(PASCAL 3 + LOD 3)을 추론해 기존 보드 결과(`ai/results/board/rebuild`)와 32건 전부 비트 단위 완전 일치(`max_diff=0`, 평균 DPU 65.2 ms/장)를 확인했다. DPU 전용 보드 결과 · AI 결과 요약

### 3.6 10월 실험에서의 모델 역할

10월 보고는 야간 검출 향상의 대부분을 새 혼합 학습 모델과 학습 데이터에 돌렸다. YOLO DFX 자동 전환은 최고 고정 구성과 같은 수준이며, 최고 고정 구성을 앞섰다는 근거는 확인되지 않았다. 근거는 정본 `2026-10-v2-board/README.md:13–19` 및 `notes/2026-10-14-v2-balanced-model-board-replay.md:116–120,279–285`다.

### 3.7 한계와 미확인 항목

보관 FP32 모델은 SiLU를 사용했고, 이번 양자화에서는 SiLU를 Hardswish로 치환했다. 재구축 보정 자료는 10월 ISP 학습 PNG와 출처가 다르다. 보정 목록과 겹치는 2장을 포함한 고정 JPG 10장으로는 검출 일반화나 ISP별 정확도를 판단할 수 없다. 10월 학습의 재현과 보드 부팅 비트스트림의 TF 빌드 계보는 (확인 필요).

---

## 4. PetaLinux

> **튜토리얼 대응:** 5장 PetaLinux 빌드 · **저장소:** `JNU_DFXISP_Petalinux`

- **입력과 설정.** 5장 PetaLinux 2024.1 빌드의 하드웨어 입력은 정본 통합 XSA를 사용했다(이후 `WITH_DPU=1` 변형으로 V2 자체 DPU 통합 XSA `build/vivado_dpu/dfx_ch2_dpu_normal.xsa`도 재현했으나, 이 XSA로 PetaLinux를 재빌드하는 검증은 `(확인 필요)`). 커널은 DPU·UIO를 켜고, rootfs는 XRT 없는 VART Python, NumPy·Pillow를 선택했다. 재현 절차와 입력 해시
- **장치 트리.** V2에서 장치 트리를 139초에 생성했고 정본 DTB와 SHA-256이 일치했다. DPU `0xA1000000`와 인터럽트, `0xA2000000`의 DFX Controller, UIO 제어 노드 4개를 확인했다. DTB 검사 근거
- **전체 이미지.** 승인한 정본의 16 MiB 예약 버퍼에 두 부분 비트스트림을 두는 조건으로 DTB 검사를 통과했다. PetaLinux 전체 빌드와 BOOT.BIN·WIC 패키징을 완료했다. WIC의 FAT 부팅 파티션에서 BOOT.BIN, Image, boot.scr, system.dtb를 바이트 대조했다. 새 이미지 부팅과 실제 CMA 물리 주소는 (확인 필요). 이미지 크기와 해시 · 부팅 점검 준비


---

## 5. End-to-End

> **튜토리얼 대응:** 6장 RAW → DFX → ISP → DPU(AI) 전체 · **저장소:** `JNU_DFXISP_Tutorials` · **상세 결과:** e2e/RESULTS.md · e2e/README.md

2026-11-25 KST에 ZCU104 보드(v2 5장 PetaLinux 2024.1 커널·rootfs + 정본 `BOOT.BIN` `2d2a0454…`, 정본 BLC16 부분 비트스트림 2종)에서 600프레임 종단 폐루프 실행(A단계)을 재현하고 INA226 소비 전력과 PR 전환 지연을 함께 실측했다. 아래 모든 수치는 e2e/scripts/make_results.py가 생성하고 `--check`로 일치 검증한 [e2e/results/](e2e/results/) CSV 기준이다.

- **평가 데이터셋 및 프로토콜:** 입력은 `1368×912` 12비트 RGGB RAW이며, 주간 **PASCALRAW(Nikon NEF) 100장**, 야간 **NOD(Sony ARW) 100장**, 혼합 **200장**(주간 100 + 야간 100 풀링)을 3클래스(`Person`, `Car`, `Bicycle`) 균형 학습 모델(YOLOv8n, SSD-MobileNet/SSDLite)로 평가한다. 동일 보드·동일 검출기·동일 전처리·동일 프레임 순서에서 `Normal 고정`(출력 `1368×912`), `Lowlight 고정`(출력 `684×456`), `DFX 자동 전환`(PC 비교에서는 오프라인 `Adaptive` 선택) 세 구성만 바꿔 비교한다.
- **실제 프레임 선택 예시 (단일 프레임 예시이며 전체 정확도를 대표하지 않음):**
  - 주간 `PASCALRAW 2014_004237`: 어두운 화소 비율 **30.3%** (< 진입 64%) → `NormalISP`(1368×912) 선택, 검출 4개.
  - 야간 `NOD DSC02760`: 어두운 화소 비율 **99.7%** (> 진입 64%) → `LowlightISP`(684×456) 선택, 검출 12개.

### 5.1 목적 1 — 종단 동작 · 재현성 · 안전 (A단계, `measured`)

- **실행 완결성:** `night` 100 / `day` 100 / `mixed` 200(시드 104) / `mixed_blocks` 200 총 **600프레임**(고유 `day` 100 + `night` 100) `COMPLETE`, 벽시계 872초(`exit=0`).
- **해시 및 검출 재현성:** ISP 출력 SHA-256 **600 / 600 (100.0%)** 일치, 4개 모델(`old`, `s0`, `s1`, `s2`) 검출 레코드 **2,400 / 2,400 (100.0%)**이 2026-11-19 정본 실행(`board-run.0UUDZV`)과 완전 일치(`verify_yolo_replay.py` PASS).
- **두 RM 활용 및 전환:** 총 **93회** 전환(`night` 3, `day` 17, `mixed` 54, `mixed_blocks` 19). `day` 도메인 300장 중 Normal **184 (61.33%)** / Lowlight **116 (38.67%)**, `night` 도메인 300장 중 Normal **27 (9.00%)** / Lowlight **273 (91.00%)**, 전체 600장 중 Normal **211 (35.17%)** / Lowlight **389 (64.83%)**.
- **ISP 단독 처리 시간 및 PR 전환 지연:**
  - **ISP 처리 시간(실측):** `NormalISP` **933.7 ms** → `LowlightISP` **410.5 ms** (**56.0% 단축**, 전체 검출 지연·DPU 단독 지연과 구분).
  - **PR 전환 지연:** A단계 93회 실측 평균 **3.7876 ms**(표준편차 **0.0114 ms**, 최소 **3.7672 ms**, 최대 **3.8153 ms**, 이론 ICAP 최소 3.618 ms 대비 ~0.17 ms 오버헤드). 전체 271회 교체 실측 평균은 **3.992 ms**(표준편차 **0.028 ms**, 부분 비트스트림 약 **1.38 MiB**)로, ISP 처리 시간 대비 **0.43%(Normal)~0.97%(Lowlight)** 수준(**1% 이하**)이다.
- **안전 동작:** 초기 `DFXC=0x7, GUARD=0x0` → 종료 `DFXC=0x107, GUARD=0x45`, 오류 래치 **0건**, AXI 응답 관측기 이상 **0건**. (v2 rootfs Python 3.10 ARM64 `O_SYNC` mmap에서 `struct.pack_into`의 바이트 분할 쓰기 글리치를 막기 위해 `e2e/app_v2/board_v2_dfx_live.py`에 단일 32비트 `ctypes.c_uint32` 옵션 `--atomic-mmio`를 적용했다.)
- **B단계(v2 자체 통합 PL) 수정 전 실패 증거 및 수정 후 완결:**
  - *수정 전 결과 (`build/vivado_dpu/`):* `vivado/bd_parameters.tcl:245`에 `HAS_POR_RM 1`이 누락되어 `fpga_manager` 적재 후 `DFXC=0x0`(EMPTY)으로 기동, `isp-control(0xA0000000)` 접근 시 `SIGBUS(135)` 발생(실패 증거로 보존).
  - *수정 후 결과 (`build/vivado_dpu_por/` + `_bs1`):* `HAS_POR_RM 1` 반영 후 재빌드(`WNS=+0.050 ns`, LUT 83,479/82,753, FF 142,381/140,164, BRAM 84.5, URAM 46, DSP 750/736, `pr_verify` PASS, `verify_dpu_build.sh` 12/12 PASS, `.xsa` 5,816,918 B) 및 `ICAPE3`용 32비트 바이트 스왑(`-bs 1`, `665599aa`) 적용. 사용자 승인 하에 전원 재투입 없이 `fpga_manager` 전체 재구성 후 `DFXC=0x7, GUARD=0x0, RM=0x4, PCAP_PR=0`을 확인하고 600프레임(벽시계 **848초**, `exit=0`, 종료 `DFXC=0x107, GUARD=0x45`, 오류 0건)을 완주했다. **A단계 대비 ISP 출력 해시 600/600(100.0%), 검출 레코드 2,400/2,400(100.0%), RM 전환 93/93(100.0%) 완전 일치**, PR 지연 평균 **3.7871 ms** (SD 0.0109, 최대 3.8104), INA226 전력 평균 **13,414.72 mW** (최대 15,387.5 mW, `n=8,311`)로 **v2 PL의 ISP·DFX·checker가 정본과 비트 단위로 같게 동작**함을 입증했다. (기존 `build/vivado/`는 `HAS_POR_RM 1` 추가 전 빌드이므로 DFXC 자원 미세 차이는 `(확인 필요)`.)

### 5.2 목적 2 — 자원 효율 · 성능 비저하 · 소비 전력

- **자원 절감 (`calculated`, always-on 실측 아님):**
  - **재구성 영역(ISP 단독, 두 ISP 상주 합 대비 큰 모듈 1개 기준):** **LUT −46.3%**, **레지스터(FF) −41.0%**, **BRAM −50.0%**, **DSP −33.3%** (PL 정적 요소를 포함한 전체 설계 기준 LUT **−5.4%**).
  - **ISP + DFX 제어 서브시스템 기준 (v2 구현 보고서 기반, `e2e/results/resource.csv`):** **LUT −15.6% (−1,748)**, **FF −0.9% (−136)**, **BRAM −50.0% (−1.5 타일)**, **DSP −33.3% (−14)**.
- **성능 비저하 (`this_run` DFX live vs `archived` 2026-10 고정 ISP, mAP50-95, `conf=0.001`):**
  - **주간(`day`):** `reference_old` DFX **0.6502** vs Normal 고정 0.6374(**`+0.0128`**); 3시드 평균 DFX **0.6314 ± 0.0275** vs Normal 고정 0.6270 ± 0.0229(**`+0.0043`**) — 주간 성능 비저하 확인.
  - **야간(`night`):** 3시드 평균 DFX **0.4097 ± 0.0068** vs Lowlight 고정 0.4095 ± 0.0069(**`+0.0002`**), Normal 고정 0.3922 대비 `+0.0175`.
  - **혼합(`mixed`):** 3시드 평균 DFX **0.4636 ± 0.0109** vs Lowlight 고정 0.4642 ± 0.0089(**`−0.0005`**), Normal 고정 0.4473 대비 `+0.0163`.
  - **YOLOv8n / SSD-MobileNet 3클래스 요약 (PC FP32 · 보드 INT8 분리):**
    - PC FP32 야간 `mAP@[.5:.95]`: Lowlight가 YOLOv8n **0.4172**, SSD-MobileNet **0.2539**로 두 검출기 모두에서 엄격 지표를 개선했다.
    - 보드 INT8 야간 `mAP@50`: DFX는 YOLOv8n **0.6276**, SSD-MobileNet **0.4372**를 기록했다.
    - 보드 INT8 `mAP@[.5:.95]`: 야간에는 Lowlight가 Normal 대비 상대 **3.0~4.4%**(YOLOv8n `+4.4%`, SSD `+3.0%`) 높고 DFX는 Lowlight와 **±0.1% 이내** 수준을 유지했다. 주간에는 DFX가 Normal과 **±0.7% 이내**(YOLOv8n `+0.7%`, SSD `−0.3%`)로 동등하며, SSD 주간에서는 Lowlight가 Normal보다 3.1% 낮아 주간 Normal 선택의 유효성이 확인된다.
  - 야간 mAP 향상의 주원인은 DFX가 아니라 주·야간 균형 학습 모델이며, DFX는 고정 ISP 대비 정확도를 떨어뜨리지 않는 비저하 구현 기법으로 확인되었다(최선 고정 ISP 대비 전구간 우월성이나 통계적 비열등성을 확정한 결과는 아님).
- **소비 전력 (`measured`, INA226 12V 레일, `n=8,543`):** 전체 평균 **13,257.84 mW** (13.26 W, 표준편차 513.51 mW, 최대 **15,150.0 mW**). 구간별 평균은 판정·전환 12,981.76 mW, ISP 처리 13,088.09 mW, DPU 추론 13,394.77 mW. (INA226 보드 입력 전력 측정이며 ISP 단독 전력이나 프레임당 에너지로 직접 환산하지 않는다.)
- **해석 한계:** 3시드 표준편차는 독립 반복이 아니며, `mixed`는 주·야간 프레임의 합으로 새 독립 표본이 아니다. 새 장면 일반화는 검증되지 않았으며, 순차 폐루프 실행이므로 실시간 처리량·프레임 유실은 측정하지 않았다. 통합 워크북 · [결과 CSV·그림](e2e/results/)

### 5.3 결과 그림 (논문 5장 최종본)

수치는 논문 v2.1 최종본 기준이다(ISP 933.5 → 410.2 ms, 56.1% 단축; 교체 평균 3.787 ms; 전체 설계 LUT 2.1% 절감, 계산값).

![그림 5.2](paper_fig/fig5_2_dfx_impl_comparison.png)

**그림 5.2. 하드웨어 자원 사용량.**

![그림 5.3](paper_fig/fig5_3_rp_resources.png)

**그림 5.3. 재구성 영역 하드웨어 자원 사용량.**

![그림 5.4](paper_fig/fig5_pipeline_latency.png)

**그림 5.4. 프레임당 단계별 처리 시간 구성.**

![그림 5.5](paper_fig/fig5_4_selection_energy.png)

**그림 5.5. (a) 조도 판정 비율과 (b) 프레임당 ISP 단계 에너지.**

![그림 5.6](paper_fig/fig5_day_processing_example_large_text.png)

**그림 5.6. 주간 프레임의 처리 과정과 검출 결과 예.**

![그림 5.7](paper_fig/fig5_night_processing_example_large_text.png)

**그림 5.7. 야간 프레임의 처리 과정과 검출 결과 예.**

![그림 5.8](paper_fig/fig5_5_accuracy.png)

**그림 5.8. ZCU104 객체 검출 정확도: (a) mAP@50과 (b) mAP@[.5:.95].**

- **기존 참고 기록:** 10월 ZCU104 실보드 실험[^1]과 11월 19일 YOLOv8n 자동 전환 재현(600프레임, 전환 93회)[^2]은 [연구 흐름](#연구-흐름) 4~5단계에 정리했다.

---

## 6. 결론 및 향후 과제

### 핵심 결론
- **완결 ISP 전체 교체 아키텍처 실증:** 독립된 2종의 완결 ISP(`NormalISP`, `LowlightISP`), RAW 어두운 화소 비율 기반 히스테리시스 조도 판정, 프레임 경계 Fail-closed 안전 전환 제어를 ZCU104 단일 재구성 영역에 통합 구현했다.
- **처리 효율 및 전환 비용:** `LowlightISP`는 프레임당 ISP 처리 시간을 **56.0% 단축**(933.7 → 410.5 ms)하며, DFX 교체 시간은 **3.79~3.99 ms**로 ISP 처리 시간의 **1% 이하(0.43~0.97%)**에 그친다.
- **자원 효율 및 검출 성능:** 두 ISP 상주 합 대비 재구성 영역 자원 **33~50% 절감**(LUT 46.3%, FF 41.0%, BRAM 50.0%, DSP 33.3%; 전체 설계 LUT 5.4%, ISP+제어 기준 LUT 15.6%)을 계산 확인했으며, 야간에는 `LowlightISP`가 `NormalISP` 대비 엄격 mAP에서 상대 3.0~4.4% 우세하고 DFX는 조도별 주력 ISP 수준을 유지했다.

### 기대 효과
1. **검출 성능 유지:** 조도가 변화하는 환경에서도 구간별 주력 ISP 수준의 검출 정확도를 유지한다.
2. **자원 부담 감소:** 필요한 ISP 1개만 재구성 영역에 적재해 미사용 ISP의 상시 자원 점유를 줄인다.
3. **환경별 독립 확장성:** 서로 다른 환경(야간, 악천후 등)에 맞춘 완결 ISP를 독립적으로 설계하고 동일 RP에 교체 적용할 수 있다.

### 향후 과제
1. **AI 인식 특화 ISP:** 사람의 시각 화질보다 객체 검출 특징 보존에 최적화된 ISP 파이프라인 설계
2. **DFX 전환 손실 최소화:** 실시간 스트리밍 환경에서 교체 중 프레임 손실과 제어 대기 시간 단축
3. **입력 경량화 및 AI 연산 부담 검증:** 필요한 인식 정보를 유지하면서 실제 AI 모델 연산량 감소까지 연결되는 종단 효율 검증
4. **FPGA 하드웨어 최적화 및 직접 비교:** 두 ISP 동시 상주(always-on) 회로의 실제 배치·배선 구현과 자원·전력·지연을 직접 비교하고 회로 효율 개선

---

[^1]: 2026-10 ZCU104 보드 실험 정본 기록: `dfxisp_essen/2026-10-v2-board/README.md`
[^2]: 2026-11-19 YOLOv8n 보드 재현 검증 기록: `dfxisp_essen/STATUS.md`
[^3]: Stage 0~6 및 나선형 되먹임 기록: `dfxisp_essen/ROADMAP.md`
[^4]: 정본 아키텍처 및 시스템 사양서: `dfxisp_essen/README.md`, `dfxisp_essen/SPEC.md`
[^5]: 전체 실험 종합 표(EXP-01~43): `dfxisp_essen/DFXISP_실험_종합정리.csv`
[^6]: 1단계 보드 통합 DFX 결과(2026-09-23): `dfxisp_essen/DFX/RESULTS.md`
[^7]: 통합 BD 게이트 통과 산출물(2026-10-08): `dfxisp_essen/unified_final_v2/gate_exit.json`
[^8]: 2026-11-20 비닝 3방식 비교 및 HLS C-합성 실험: `dfxisp_essen/binning_3way_20261120/`
