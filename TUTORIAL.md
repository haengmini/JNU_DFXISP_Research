# DFXISP 따라 하기

[프로젝트 개요](README.md)에서 RAW → 밝기 판단 → ISP → 객체 검출 순서를 먼저 확인하세요.

PC 실습과 ZCU104 실습의 검출기는 YOLOv8n입니다.

## 준비

같은 작업 폴더에 `dfxisp`, `JNU_DFXISP_ISP`, `JNU_DFXISP_FPGA`, `JNU_DFXISP_AI`를 받습니다. 각 저장소 이름을 폴더 이름으로 사용합니다. 보드 실습에는 [JNU_Lab_Petalinux](https://github.com/haengmini/JNU_Lab_Petalinux)도 필요합니다. 이 컴퓨터에서는 `~/Desktop`이 작업 폴더이며 PetaLinux 실습은 `tutorials/petalinux_accel`에 있습니다.

PC 데모 기준 입력은 `JNU_DFXISP_ISP@831c88a`, `JNU_DFXISP_FPGA@db1e337`, `JNU_DFXISP_AI@4a799c1`의 코드·샘플·가중치입니다.

PC 실습에는 Python 3.10, g++(C++17), make가 필요합니다. 아래 명령은 작업 폴더에서 실행합니다.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r dfxisp/tutorial/requirements.txt
```

## PC 실습

```bash
make -C JNU_DFXISP_ISP test
python dfxisp/tutorial/isp_detector_demo.py --save out
make -C dfxisp/isppipeline/hls verify
```

1. ISP 테스트는 C++와 Python의 골든 값을 비교합니다.
2. 데모는 FPGA 저장소의 RAW 샘플 6장과 AI 저장소의 YOLOv8n 가중치를 읽습니다. 각 프레임의 밝기 판단과 두 ISP의 검출 결과를 출력하고 PNG 12개를 저장합니다. 샘플 라벨과 모델의 클래스 번호가 달라 데모가 자동차와 자전거 ID를 맞춥니다. 검출 수치는 6장 동작 확인용입니다.
3. 최종 HLS 기준 구현은 골든 비교 726픽셀, binning 500개 격자, demosaic 200개 격자를 통과해야 합니다.

이 컴퓨터에서는 CPU 추론에서 정답 50개 중 Default 35개, Lowlight 36개가 매칭됐습니다. 확인한 환경은 PyTorch 2.11.0+cu128, Torchvision 0.26.0+cu128, Ultralytics 8.4.174입니다. 위 설치 명령은 같은 버전의 CPU 전용 휠을 사용합니다.

## ZCU104 실습

1. PetaLinux 저장소의 행렬곱 예제에서 HLS IP → Vivado XSA → PetaLinux → SD 부팅 → UIO 실행을 확인합니다. 보드 앱에서 CPU·FPGA 결과가 일치해야 합니다.
2. FPGA 저장소에서 `make -C JNU_DFXISP_FPGA/isppipeline/hls csim rm-csim default-isp-csim lowlight-isp-csim`을 실행하고, 그 저장소 README의 Vivado 2024.1 패브릭 실습을 진행합니다. FPGA 저장소는 8월 교육용 스냅샷입니다.
3. PetaLinux 저장소의 DPU 통합 문서로 Vitis 플랫폼과 DPU 런타임의 관계를 익힙니다. [최종 보드 실험 재현 안내](docs/experiments/2026-10-v2-board/REPRODUCE.md)에서 필요한 파일과 검증 명령을 확인합니다.

[현재 상태와 실험 결과](STATUS.md)
