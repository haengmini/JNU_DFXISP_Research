# 연구 결과와 재현

ZCU104에서 200개의 서로 다른 RAW12 입력을 네 순서로 총 600회 처리했습니다. 2026-11-19 재실행에서는 회로 전환 93회, ISP 출력 해시 600건 일치, YOLOv8n 기준 모델과 세 학습본의 검출 레코드 2,400건이 10월 보관본과 일치했습니다. 순차 파일 입력에서 얻은 결과입니다.

| YOLOv8n DFX 순차 실행 | 기존 모델 | 혼합 학습 3회 평균 |
|---|---:|---:|
| 야간 mAP50–95 | 0.2751 | 0.4097 |
| 주간 mAP50–95 | 0.6502 | 0.6314 |

야간 개선의 대부분은 검출기 학습 설정에 귀속됐습니다. 최선의 고정 ISP 대비 DFX 정확도 우위와 연속 영상 프레임 유실은 확인되지 않았습니다. [YOLO 실측 수치](experiments/2026-10-v2-board/results/yolo_dfx_live/dfx_live_analysis.json) · [전체 과거 실험 기록](https://github.com/haengmini/dfxisp/tree/53e088834915b0c206c916ec53a3b18247ceefc1/docs/experiments/2026-10-v2-board)

## 실험 패키지

SD 이미지, 부분 비트스트림, DPU `.xmodel`, RAW 데이터는 검증된 실험 보관본으로 준비합니다. 이 버전은 소스 프리뷰입니다. 실험용 바이너리와 RAW 샘플의 공개 다운로드는 각 파일의 재배포 조건을 확인한 뒤 제공할 수 있습니다.

| 구성 | 공식 출처와 확인 항목 |
|---|---|
| PC용 YOLOv8n | [Ultralytics 공식 가중치](https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt) · [라이선스](https://www.ultralytics.com/license). 프로젝트에서 학습·양자화한 DPU 모델의 배포는 해당 모델과 대응 소스 조건을 확인합니다. |
| RAW 이미지와 라벨 | [RAW-NOD](https://github.com/igor-morawski/RAW-NOD) · [PASCALRAW](https://purl.stanford.edu/hq050zr7488). 원본 다운로드의 조건과 파생 이미지·라벨 재배포 범위를 확인합니다. |
| ZCU104 부팅 이미지·부분 비트스트림 | [AMD ZCU104 BSP 배포처](https://www.amd.com/en/support/downloads/adaptive-socs-and-fpgas/embedded-software.html) · [PetaLinux 2024.1 소스·라이선스 묶기](https://docs.amd.com/r/2024.1-English/ug1144-petalinux-tools-reference-guide/Packaging-Sources-and-Licenses). 실제 이미지에 포함된 구성 요소별 조건을 확인합니다. |

보관본이 있는 환경에서는 저장소 루트에서 다음을 실행합니다.

```bash
python3 board/research/check_board_artifacts.py \
  --deployment /path/to/experiment_v2 \
  --boot /path/to/boot \
  --normal /path/to/normal/partials \
  --eval /path/to/evaluation-archive \
  --stage /path/to/new-yolo-bundle
```

호스트 검사에 통과한 패키지는 [보드 실행 안내](quickstart-zcu104.md)의 경로에 배치합니다. 별도 콜드 부팅과 ICAP 선택 확인 후, 위 안내의 두 보드 명령에서 `--smoke`를 제거하고 새 결과 디렉터리를 지정하면 600프레임을 실행합니다.

첫 실행만 준비한다면 패키지를 만드는 명령에 `--smoke`를 추가합니다. RAW 한 장과 기준 YOLOv8n만 복사합니다.

보드 결과의 `status.json`과 `dfx_*.jsonl`을 가져와 확인합니다.

```bash
python3 board/research/verify_yolo_replay.py \
  --bundle /path/to/yolo-bundle \
  --results /path/to/collected-results
```

`isp_checksums_verified: 600`과 `prediction_records_verified: 2400`을 확인합니다. 이전 결과가 있으면 `--prior`로 비교할 수 있습니다.
