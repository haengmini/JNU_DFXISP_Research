# DFXISP 따라 하기: 선행 저장소 튜토리얼 경로

이 문서는 `dfxisp` 연구를 처음부터 끝까지 따라 하는 길을 안내합니다. `dfxisp`에서 시작해 `JNU_DFXISP_FPGA`, `JNU_DFXISP_AI`, `JNU_Lab_Petalinux`, `JNU_DFXISP_ISP`를 차례로 튜토리얼처럼 실습하고, 마지막에 다시 `dfxisp`로 돌아와 본 연구를 수행합니다.

각 단계는 **보드 없이 PC에서 확인되는 부분**과 **Vivado 2024.1 또는 ZCU104 보드가 있어야 하는 부분**을 나눠 적었습니다. 앞의 부분은 이 문서를 쓰면서 Linux 서버(보드·Vivado 없음)에서 직접 실행해 확인했고, 뒤의 부분은 확인하지 못해서 각 저장소 문서의 절차를 그대로 따라야 합니다.

## 0. 준비

작업 폴더 하나에 다섯 저장소를 모두 받습니다. 폴더 이름을 바꾸지 마세요. 튜토리얼 스크립트가 형제 폴더로 서로를 찾습니다.

```bash
mkdir dfxisp_work && cd dfxisp_work
for r in dfxisp JNU_DFXISP_FPGA JNU_DFXISP_AI JNU_Lab_Petalinux JNU_DFXISP_ISP; do
  git clone https://github.com/haengmini/$r.git
done
```

PC에는 g++(C++17), make, Python 3.10 이상이 필요합니다. 아래 Python 환경은 6단계의 `numpy` 검증과 7단계의 검출기 데모에 모두 쓰입니다.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r dfxisp/tutorial/requirements.txt
```

## 1. 시작: dfxisp 개요 읽기

`dfxisp/README.md`의 "한눈에 보기"와 "결과 한 장 요약"을 읽어, 이 연구가 무엇을 하는지 먼저 파악합니다. 장면이 밝은지 어두운지 판단기(checker)가 보고, 밝으면 `NormalISP`, 어두우면 `LowlightISP`를 칩에 바꿔 끼운 뒤(DFX), 그 영상에서 물체 검출 AI가 사람·자동차·자전거를 찾습니다. 이후 단계는 이 흐름의 각 부분을 하나씩 직접 만져 보는 과정입니다.

## 2. JNU_DFXISP_FPGA: 회로 소스와 C 시뮬레이션

이 저장소는 HLS 회로 소스, Vivado DFX 구현 흐름, 실제 RAW 샘플 6장(PASCALRAW 3장, Sony NOD 3장), 설계 사양 `SPEC.md`를 담고 있습니다.

PC에서 확인되는 부분입니다.

```bash
cd JNU_DFXISP_FPGA/isppipeline/hls
make csim rm-csim default-isp-csim lowlight-isp-csim
```

이 명령은 회로 소스를 일반 C++로 컴파일해 골든 벡터(정답 값)와 한 픽셀도 다르지 않은지 비교합니다. 통과하면 `DFXISP golden vector compare passed (726 pixels)`, `default_ISP ... (528 pixels)`, `lowlight_ISP ... (163 pixels)` 같은 줄이 나옵니다.

Vivado 2024.1이 있어야 하는 부분입니다. `scripts/vitis_hls.tcl`로 회로 합성과 공동 시뮬레이션, `scripts/dfx/dfx_flow.tcl`로 DFX 구현을 합니다. 이 단계는 확인하지 못했습니다. `README.md`의 "빌드 / 실행"과 주의 사항(중첩 경로 버그, `.dat` 파일 누락)을 먼저 읽으세요.

## 3. JNU_DFXISP_AI: 물체 검출 모델과 데이터셋

이 저장소는 검출 모델 가중치(`models/yolov8n/yolov8n.pt`, `models/mobilenet/ssdlite-mobilenetv3.pt`), 기준 ISP의 C++ 구현, 전체 데이터셋을 받는 방법을 담고 있습니다.

PC에서 확인되는 부분입니다. 가중치가 열리는지, 샘플 영상에서 사람·자동차·자전거를 찾는지 봅니다. 7단계의 데모가 이를 포함하므로 여기서는 `dataset/README.md`로 데이터셋 구조(원본 RAW, 소프트웨어 평가용, FPGA 입력용 `*_hw`)만 읽어 두세요. 전체 데이터셋(수 GB)은 `dataset/README.md`에 적힌 Google Drive에서 받아야 하며, 이 튜토리얼의 PC 실습에는 필요하지 않습니다.

클래스 번호에 주의하세요. 원본 데이터셋과 모델은 `0 사람, 1 자동차, 2 자전거`를 쓰고, `*_hw` 라벨과 FPGA 저장소의 샘플 라벨은 COCO 번호인 `0 사람, 1 자전거, 2 자동차`를 씁니다. 7단계 스크립트는 이 차이를 맞춰서 비교합니다. 이 변환을 빼면 검출 결과가 맞는데도 정확도가 크게 낮게 나옵니다.

## 4. JNU_Lab_Petalinux: 보드에서 가속기를 쓰는 기본 흐름

ZCU104 보드에서 HLS로 만든 행렬 곱셈 가속기를 PetaLinux 리눅스와 연결하는 튜토리얼입니다. 이후 DFXISP 보드 실험이 같은 흐름(HLS 회로 → Vivado → PetaLinux → 보드 부팅)을 쓰기 때문에 선행으로 거칩니다.

PC에서 확인되는 부분입니다.

```bash
cd JNU_Lab_Petalinux/hls
g++ -std=c++17 -I. mmult.cpp mmult_tb.cpp -o /tmp/mmult_tb && /tmp/mmult_tb
```

`TEST PASSED`가 나오면 가속기의 계산이 맞는 것입니다. 컴파일할 때 사용하지 않는 레이블 경고가 나오지만 무시해도 됩니다.

Vivado, PetaLinux 2024.1, ZCU104가 있어야 하는 부분은 `docs/PetaLinux_tutorial_Note.md`에 단계별로 정리되어 있습니다. 이 단계는 확인하지 못했습니다.

## 5. 보드 연결과 부팅 확인

4단계에서 만든 SD 카드로 ZCU104를 부팅해 UART로 로그인되는지 확인합니다. 보드가 필요한 단계이고, 확인하지 못했습니다. 이 단계가 통과해야 `dfxisp`의 `hw/` 아래 보드 실험을 시작할 수 있습니다.

## 6. JNU_DFXISP_ISP: ISP만 따로 실험

보드 없이 `default_ISP`와 `lowlight_ISP`의 계산을 PC에서 확인하는 저장소입니다.

```bash
cd JNU_DFXISP_ISP
make test
```

`make test`는 C++ 결과와 골든 벡터의 일치, Python 구현과 C++ 구현의 비트 단위 일치, Python이 새로 만든 골든 벡터와 저장소 CSV의 일치를 차례로 확인합니다. 각 단계의 설계 이유는 `python/sim/` 아래 폴더별 보고서(`blc`, `gain`, `binning`, `gamma`, `AWB`, `checker`)에 있습니다.

## 7. 실제 RAW 샘플로 판단기 → ISP → 검출기를 한 번에 돌려 보기

앞 단계에서 확인한 조각을 이어, 보드 없이 PC에서 연구의 전체 흐름을 흉내 냅니다.

```bash
cd dfxisp_work
python dfxisp/tutorial/isp_detector_demo.py --save out
```

스크립트는 `JNU_DFXISP_FPGA`의 실제 RAW 샘플 6장에 대해 판단기가 고른 모드를 출력하고, `default_ISP`와 `lowlight_ISP`가 만든 영상에서 `JNU_DFXISP_AI`의 YOLOv8n으로 검출한 뒤 정답 라벨과 겹침(IoU) 0.5 기준으로 맞춘 결과를 보여 줍니다. `--save out`을 주면 ISP 출력 영상이 `out/`에 저장됩니다. 이 서버의 CPU에서는 약 25초가 걸렸습니다.

이 서버에서 실행한 결과는 다음과 같았습니다. 야간 샘플 3장은 판단기가 모두 `lowlight`를 골랐고, 주간 샘플 3장 중 1장(`2014_000001`)도 `lowlight`로 골라 오판정했습니다. 이 프레임의 어두운 픽셀 비율이 0.630으로 기준 0.62를 아주 조금 넘었기 때문이며, FPGA 저장소 `frames_meta.csv`의 값(0.62988)과 같습니다. 합계는 정답 50개에 대해 `default_ISP`가 31개, `lowlight_ISP`가 34개를 맞췄습니다(재현율 0.62와 0.68, 정밀도 0.82와 0.92).

이 숫자는 샘플 6장의 값이라 통계적 의미가 없습니다. `lowlight_ISP`가 낫다는 근거로 쓰면 안 되고, 흐름이 이어져 동작하는지 확인하는 용도입니다.

## 8. 마지막: dfxisp 본 연구 수행

앞 단계를 마쳤다면 `dfxisp`에서 다음을 순서대로 합니다.

1. 소프트웨어 기준과 회로 시뮬레이션이 일치하는지 확인합니다.
   ```bash
   cd dfxisp/isppipeline/hls
   make verify
   ```
   이 명령은 이 서버에서 통과를 확인했습니다. 골든 벡터 비교, `binning` 교차 검증(500개 격자), `demosaic` 교차 검증(200개 격자)이 모두 통과해야 합니다.
2. `SPEC.md`와 `ROADMAP.md`로 설계와 진행 상태를 읽습니다.
3. `hw/NormalISP`, `hw/LowlightISP`, `hw/DFX`의 README와 스크립트로 보드용 회로를 만듭니다. Vivado 2024.1이 필요하고, 확인하지 못했습니다.
4. 보드에서 `docs/experiments/2026-10-v2-board/`의 실험을 재현합니다. 결과 해석은 그 폴더 `README.md`의 "조심해서 읽을 부분"을 반드시 함께 읽으세요. 이 단계는 보드가 필요하고, 확인하지 못했습니다.

## 막혔을 때

- 7단계에서 정확도가 이상하게 낮으면 3단계의 클래스 번호 차이를 먼저 의심하세요.
- 2단계의 csim이 `-Werror`로 실패하면 g++ 버전이 너무 낮거나 높은 것입니다. g++ 11 이상, C++17을 권장합니다.
- 저장소 문서 안의 `isppipeline/...` 같은 경로는 원본 저장소 기준 표기라서, `JNU_DFXISP_ISP`에서는 `python/`, `cpp/`, `docs/` 아래에 있습니다.
