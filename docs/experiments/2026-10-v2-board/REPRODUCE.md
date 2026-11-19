# 10월 YOLOv8n 보드 실험 재현

현재 실행 경로는 YOLOv8n 기준 모델과 학습 시드 3개의 비교를 재현합니다. 10월 보고서의 YOLO·SSD 비교표와 그래프는 과거 결과 보관용입니다.

## PC에서 과거 비교표와 그림 재생성

[PC 실습 환경](../../../TUTORIAL.md)을 준비하고 `dfxisp` 루트에서 실행합니다.

```bash
experiment=docs/experiments/2026-10-v2-board
output=$(mktemp -d)
python "$experiment/scripts/plot/plot_final_live_comparison.py" --out "$output"
cmp "$output/comparison.csv" "$experiment/results/final_live_comparison/comparison.csv"
```

18행 표와 PNG/PDF/SVG가 생성되며 `cmp`는 같은 CSV에서 종료 상태 0을 반환합니다. 한글 폰트가 필요하면 `DFXISP_FONT`를 설치한 Noto Sans KR TTF 경로로 지정합니다.

## 보드 실행 전 파일 확인

10월 실험은 ZCU104에서 200개의 서로 다른 RAW12 프레임을 네 순서로 총 600회 처리했습니다. ZCU104에서 DPU 런타임과 UIO가 설정된 기존 실험 부팅 이미지가 필요합니다.

이 컴퓨터에서 `dfxisp` 루트 기준으로 실행합니다. 다른 컴퓨터에서는 각 인자를 보관본 경로로 바꾸세요.

```bash
deployment="$PWD/hw/DFXISP/deploy/experiment_v2"
python3 docs/experiments/2026-10-v2-board/scripts/check_board_artifacts.py \
  --deployment "$deployment" \
  --boot "$PWD/hw/DFXISP/deploy/por_fix_package/boot" \
  --normal "$HOME/hw_collect/board/partials" \
  --eval "$HOME/dfxisp_eval_20261007"
```

[체크섬 목록](artifacts.sha256)의 파일, RAW 200개와 라벨의 체크섬, 프레임 구성을 검사합니다. 정확한 Normal 파일은 `~/hw_collect/board/partials/`에 있습니다. 배포 폴더의 `partial_normal.icap.bin`은 다른 체크섬을 가집니다. 위 검사 명령에 `--stage <새 디렉터리>`를 추가하면 검사를 통과한 파일을 보드용 `exp/` 구조와 `boot/BOOT.BIN`으로 복사합니다.

이 컴퓨터에는 YOLOv8n 재현용 사본이 `~/Desktop/DFXISP-2026-10-yolo-replay/`에 있습니다.

```bash
python3 docs/experiments/2026-10-v2-board/scripts/check_board_artifacts.py \
  --bundle "$HOME/Desktop/DFXISP-2026-10-yolo-replay"
```

## ZCU104에서 실행

호스트 검사 성공 후 실험 스크립트가 사용하는 경로에 파일을 준비합니다.

기존 실험 SD의 Linux 파티션을 사용합니다. 이 컴퓨터에는 기본 Linux 이미지의 `image.ub`, `boot.scr`, `rootfs.ext4`가 `hw/DFXISP/petalinux/unified_dfx_dpu_v2/images/linux/`에 보관되어 있습니다. 10월 검증에 사용한 POR 수정 `BOOT.BIN`은 준비 폴더의 `boot/`에 있는 파일입니다. 새 SD를 구성하는 경우에는 파티션과 Linux 이미지의 조합을 별도로 확인해야 합니다.

| 보드 경로 | 파일 |
|---|---|
| `/home/root/exp/` | 배포 폴더의 `app/`, `dataset.json`, `bayer/`, `labels/`, `models/` |
| `/home/root/exp/partials/partial_normal_bs1.icap.bin` | 체크섬이 일치하는 Normal 파셜 |
| `/home/root/exp/partials_blc16/partial_lowlight_blc16_bs1.icap.bin` | BLC16 Lowlight 파셜 |
| `/home/root/exp/v2live/` | YOLO 3시드 xmodel과 `live_ref.json` |

모델 파일명과 실행 조건은 [YOLO 실행 스크립트](scripts/board/board_v2_dfx_live.py)에 명시돼 있습니다. `--preflight`에서 DPU 모델 로딩과 추론을 확인합니다.

실제 측정 전 **보드 전원을 완전히 껐다 켜고** 초기 상태 `DFXC=0x7, GUARD=0x0`을 확인합니다. 이어서 PL 구성이 진행 중이지 않을 때 [AMD의 Zynq UltraScale+ ICAP 선택 절차](https://docs.amd.com/r/en-US/pg213-pcie4-ultrascale-plus/Using-Tandem-PCIe-on-Zynq-MPSoC-Devices)를 따라 JTAG의 PSU 타깃에서 CSU `PCAP_CTRL`의 `PCAP_PR`(비트 0)을 0으로 설정하고 다시 읽어 확인합니다. 이 단계는 DPU 사전 검사와 별개이며, 콜드 부팅할 때마다 확인합니다. JTAG 타깃이 보이지 않으면 호스트의 Xilinx USB JTAG 장치 읽기·쓰기 권한을 확인합니다.

위 검사를 마친 후 `--cold-boot-verified --out <새 결과 디렉터리>`를 전달합니다. 프레임별 ISP 해시 검증을 통과하고 결과 상태가 `COMPLETE`여야 합니다. 보호 로직이 오류를 락에 걸면 결과와 상태를 보관하고, 새 콜드 부팅과 ICAP 선택 확인 후 다시 시작합니다.

```bash
# ZCU104 셸에서 DPU 사전 검사
cd /home/root/exp
python3 v2live/board_v2_dfx_live.py --preflight

# 콜드 부팅 및 PCAP_PR=0 읽기 확인 이후 YOLO 실행.
python3 v2live/board_v2_dfx_live.py --cold-boot-verified --out /home/root/exp/dfx-yolo-replay
```

보드 결과 디렉터리의 `status.json`과 `dfx_*.jsonl`을 호스트로 복사한 뒤, `dfxisp` 루트에서 검증합니다. 프레임 순서, ISP 출력 해시, 모델별 검출 레코드 수와 프레임 대응을 확인합니다. `--prior <이전 결과 폴더>`를 추가하면 이전 실행의 검출 결과와도 비교합니다.

```bash
python3 docs/experiments/2026-10-v2-board/scripts/verify_yolo_replay.py \
  --bundle "$HOME/Desktop/DFXISP-2026-10-yolo-replay" \
  --results /path/to/collected-results
```

이 절차는 보관된 부팅 이미지와 모델을 사용한 자동 전환 실험 재실행입니다. 보드 부팅 이미지·모델 재빌드와 고정 ISP 기준선 재측정은 별도 절차입니다. 고정 ISP와 자동 전환을 합친 비교표는 위 PC 명령으로 기존 측정값에서 재생성합니다.
