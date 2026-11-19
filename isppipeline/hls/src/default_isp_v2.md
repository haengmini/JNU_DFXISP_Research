# default_ISP — 파일 개요

`src/default_isp.cpp`와 `include/default_isp.hpp`는 default_ISP를 구현한다.
default_ISP는 표준 ISP arm을 AMD Vitis Vision L3 `isppipeline` 예제의 단계 순서와
단계 도메인에 맞춰 다시 구성한 것이다. 기존 `dfxisp_accel.cpp`의 `RM_NORMAL_TONE`이
쓰던 직접 짠 순서는 따르지 않는다.

`default_isp.hpp`는 두 개의 진입점을 선언한다.
- `default_isp(...)` — AWB 모드 전환(on/bypass)을 런타임 인자로 노출하는 개발/분석용 top이다.
- `rm_default_isp_top(...)` — AWB를 켠 상태로 고정한 top이다. 다른 RM top과 포트 시그니처
  (타입, 순서, 개수)가 같아서, 같은 Reconfigurable Partition 슬롯에 들어갈 수 있는
  DFX Reconfigurable Module 후보가 된다.

`default_isp.cpp`에는 두 top의 정수 전용 구현이 들어 있으며, Python golden과 bit-exact이다.
이 문서의 나머지는 파이프라인 비교, 의도적인 차이, 상수, 구현 메모, 검증 현황을 다룬다.

## 1. 파이프라인 비교 (Vitis Vision 대 두 arm)

| # | Vitis Vision `isppipeline` | **default_ISP (신규)** |
|---|---|---|
| 1 | blackLevelCorrection — **Bayer** | ✅ 동일 (감산 + 범위 복원) |
| 2 | gaincontrol — **Bayer**, R/B 위치별 | ✅ 동일 (Q8 286/307) |
| 3 | demosaicing | ✅ RGGB bilinear | RGGB bilinear |
| 4 | AWB — **RGB, 프레임별 적응형** | ✅ gray-world 적응형 (bypass 가능) |
| 5 | colorcorrectionmatrix | ✅ **실제 3×3 Q8 행렬** |
| 6 | quantization & dithering | △ `>>4`만 사용 (dithering 생략) |
| 7 | gammacorrection (LUT) | ✅ 동일 LUT (γ2.0) |
| 8 | rgb2yuyv (출력 CSC) | ✗ 의도적으로 생략 → RGB888 |
| — | (gain) | 없음 — 노출 gain은 tone RM 전용이다 |

## 2. 의도적인 차이 세 가지 (Vitis와 다른 점과 그 이유)

1. **출력 CSC(rgb2yuyv) 생략** — 후단이 RGB888을 그대로 받는 DPU/detector이므로
   SPEC.md §5.1의 32-bit AXI 정렬 패킹을 유지한다. YUYV로 바꾸면 이득 없이 평가
   경로 전체를 바꿔야 한다.
2. **Dithering 생략** — Vitis의 quantization & dithering은 비트 깊이를 줄일 때 생기는
   banding을 줄여 주는 선택 단계다. detection mAP에 미치는 영향은 확인되지 않았으므로
   `>>4` 절삭만 남긴다(필요하면 나중에 추가할 수 있다).
3. **AWB 통계 출처** — Vitis는 **이전 프레임의 histogram**에서 gain을 구한다(1프레임
   지연, double-buffer). default_ISP는 **현재 프레임의 Bayer 위치별 평균(gray-world)**을
   쓴다. 프레임 버퍼가 필요 없고 지연도 없는 대신, raw 데이터를 한 번 더 읽어야 한다(§4).
   통계량 자체도 histogram 정규화 대신 gray-world라서 **더 단순하다**. 이 단계는 "같은
   위치에서 같은 역할을 하는 적응형 AWB 단계"로 읽어야 하며, "Vitis와 같은 알고리즘"으로
   읽으면 안 된다.

## 3. 상수

| 단계 | 상수 | 값 | 근거 |
|---|---|---|---|
| (1) BLC | `BLC_LEVEL12` | 32 (= 8-bit 2 << 4) | 2026-07-20 실제 RAW 재보정 배포값 |
| (1) BLC | `BLC_MUL_Q8` | 258 | `round(256 × 4095/(4095−32))` — 감산으로 잃은 범위를 복원한다(Vitis 방식) |
| (2) gain | `GAIN_R_Q8` / `GAIN_B_Q8` | 286 / 307 | 기존 arm의 WB 값과 같다 — 두 arm은 gain의 **크기**가 아니라 gain을 적용하는 **위치**가 다르다 |
| (4) AWB | clamp | Q8 [64, 1024] | 0.25×–4× |
| (5) CCM | 3×3 Q8 | row sum = 256 | 중성 회색을 보존한다. **센서 보정 전까지는 임시값**이므로 색 정확도를 주장하지 말 것 |
| (7) gamma | LUT | γ2.0 `isqrt(255v)` | `dfxisp_accel.cpp`와 byte 단위로 동일하다(arm 간 tone 축을 비교할 수 있도록) |

## 4. 구현 메모

- **BLC/gain은 버퍼 없이 즉석에서(on-the-fly) 적용한다**: demosaic 윈도우가 픽셀을 읽을
  때마다 보정을 적용한다. 보정이 픽셀 단위 연산이라 결과는 같고 프레임 버퍼가 필요 없지만,
  같은 픽셀이 최대 9번까지 다시 보정될 수 있다(연산 중복 대 저장 공간 없음의 trade-off).
- **AWB는 raw 데이터를 한 번 더 읽는다**(통계 pass). checker의 전체 스캔과 합치면
  프레임당 gmem0 읽기가 늘어나므로, 구현 시점에 대역폭 예산에 반영해야 한다.
- **누산기 폭**: 1920×1080×4095 ≈ 8.5e9 이므로 64-bit 누산기를 쓴다.
- CCM 계수가 음수이면 누적값이 음수가 될 수 있으므로 **shift 전에 0으로 floor한다**.
  이렇게 하면 음수 right-shift에 대한 C++의 구현 정의 동작을 피할 수 있고, Python
  golden과 bit-exact인 결과가 유지된다.

## 5. 검증

| 항목 | 상태 |
|---|---|
| Python golden ↔ C++ bit-exact (`make default-isp-verify`) | ✅ 528 px, 케이스 10개 (flat/gradient/color-cast/saturated/홀수 크기 & 1×1) |
| BLC가 Bayer 도메인에서 먼저 적용됨 (pedestal 이하 → 순수 검정) | ✅ |
| AWB가 올바르게 적응함 (color cast에서 채널 불균형 감소) | ✅ |
| CCM이 중성을 보존함 (row sum 256 → 평탄 입력의 채널 편차 ≤ 8) | ✅ |
| 포화 입력에서 RGB8 overflow 없음 | ✅ |
| DFX 계약 (`rm_default_isp_top` 6-인자, 출력이 `default_isp(AWB_ON)`과 동일) | ✅ |
