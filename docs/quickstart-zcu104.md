# ZCU104에서 YOLOv8n 첫 실행

ZCU104, 전원 어댑터, SD 카드, USB JTAG/UART 연결 및 Vivado 2024.1의 XSDB가 필요합니다. SD 부팅 스위치, UART 115200, PetaLinux 기본 부팅은 [JNU_Lab_Petalinux](https://github.com/haengmini/JNU_Lab_Petalinux)를 먼저 참고하세요.

## 1. 검증된 SD와 실행 파일 준비

이 예제는 DPU와 UIO가 설치된 DFXISP 실험 SD 환경을 사용합니다. 필요한 실행 패키지는 [체크섬 목록](../board/research/artifacts.sha256)으로 확인합니다. 패키지를 준비하는 방법과 배포 상태는 [연구 재현 안내](research.md)에 있습니다. 일반 PetaLinux 실습 SD에 이 패키지를 복사하는 것만으로는 DPU 환경이 구성되지 않습니다.

호스트에서 패키지 경로를 지정합니다.

```bash
python3 board/research/check_board_artifacts.py --smoke --bundle /path/to/dfxisp-yolo-bundle
```

기존 실험 SD에 패키지의 `exp/` 내용을 보드의 `/home/root/exp/`에 배치합니다. 새 버전으로 전환할 때는 현재 디렉터리를 백업한 뒤 배치하세요. 패키지를 생성할 때 이 저장소의 실행 스크립트도 `exp/v2live/`로 복사됩니다.

## 2. 콜드 부팅과 ICAP 확인

보드 전원을 완전히 껐다 켠 뒤 UART로 로그인하세요. 보드 셸에서 초기 상태를 읽습니다.

```bash
cd /home/root/exp
python3 -c 'import sys; sys.path.insert(0, "app"); from zcu_runtime import UioBackend; io = UioBackend(); print(hex(io.read(0xa2000000)), hex(io.read(0xa3020008))); io.close()'
```

출력이 `0x7 0x0`이면 PL 구성 작업이 끝난 상태에서 **호스트 터미널**로 돌아와 실행합니다.

```bash
xsdb -no-ini board/select_icap.tcl
```

`ICAP_SELECTED_OK`와 `new=0`을 확인합니다. PSU 타깃이 안 보이면 호스트 Ubuntu에서 USB의 Xilinx JTAG 장치에 사용자 읽기·쓰기 권한이 있는지 확인하세요. 콜드 부팅 때마다 이 확인을 반복합니다. [AMD ICAP 선택 절차](https://docs.amd.com/r/en-US/pg213-pcie4-ultrascale-plus/Using-Tandem-PCIe-on-Zynq-MPSoC-Devices)

## 3. 한 장 처리

**보드 셸**에서 실행합니다.

```bash
cd /home/root/exp
python3 v2live/board_v2_dfx_live.py --smoke --preflight
python3 v2live/board_v2_dfx_live.py --smoke --cold-boot-verified --out /home/root/dfxisp-smoke
cat /home/root/dfxisp-smoke/status.json
head -n 1 /home/root/dfxisp-smoke/dfx_old_night.jsonl
```

사전 검사에 `PREFLIGHT_DPU_ONLY_PASS`, 실행 결과에 `COMPLETE`, 검출 파일에 JSON 한 줄이 나옵니다. 보호 로직이 오류를 기록하면 로그를 보존하고 새 콜드 부팅부터 시작합니다. 600프레임 실험은 [연구 재현](research.md)에서 진행합니다.
