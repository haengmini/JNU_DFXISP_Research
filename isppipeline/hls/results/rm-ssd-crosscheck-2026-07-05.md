# RM 저조도: R1(전해상도) 대 R0(binning)에 대한 독립 제3 검출기(SSD-MobileNet) 교차 검증

File   : isppipeline/hls/results/rm-ssd-crosscheck-2026-07-05.md
Date   : 2026-07-05 21:46 KST
Branch : exp/principled-checker-rm-2026-07-05
Campaign version: principled-v3

## 목적

RM 저조도 트랙(`tools/rm_versions.py`, R0..R3)은 "전해상도 VST-LUT tone(R1)이
2x2 binning 기준(R0)보다 낫다"는 주장을 **같은 계열**의 검출기 두 개, 즉
YOLOv8n과 YOLOv8s로 검증했다. 이 노트는 **독립적이고 구조가 다른** 검출기인
SSD + MobileNetV3-Large(SSDLite320, anchor 기반, single-shot, 비-YOLO 구조)를
추가해, R1 > R0 결론이 ISP arm의 성질인지 YOLO 검출기 계열의 부산물인지
검증한다.

## 수행 내용

- 검출기: **torchvision `ssdlite320_mobilenet_v3_large`**, COCO 사전학습
  (`SSDLite320_MobileNet_V3_Large_Weights.COCO_V1`). `model_paths.configure_torch_model_cache()`로
  완전 오프라인 로드했다.
  - 가중치 파일(`ssdlite320_mobilenet_v3_large_coco-a79551df.pth`, 약 13.4 MB)이
    `model/detectors/ssdlite320_mobilenet_v3_large/`에 **없었다**(`SOURCE.txt`만
    준비돼 있었음). 이 세션에서 인터넷에 접속할 수 있어 `https://download.pytorch.org/models/...`
    에서 내려받아 `SOURCE.txt`에 이미 적혀 있던 경로에 두었고, 미리 준비된
    파일일 때 `configure_torch_model_cache()`가 하는 것과 같은 방식으로 torch hub
    체크포인트 캐시에 복사했다.
  - TensorFlow SSD-MobileNetV1 경로(`model/detectors/ssd_mobilenetv1_coco_2018_01_28/`)는
    **사용할 수 없었다**. `pipeline.config`/`checkpoint` 메타데이터만 있고
    (`frozen_inference_graph.pb` 없음), 이 환경에는 `tensorflow`가 설치돼 있지 않다
    (`ModuleNotFoundError: No module named 'tensorflow'`). 작업 지시에 따라
    torchvision 경로를 썼고 TF 경로는 더 진행하지 않았다.
  - 전체 실행 전에 3장 스모크 테스트를 통과했다(작업 이력의 콘솔 로그 참고:
    ExDark R0/R1, 3프레임, 퇴화하지 않은 mAP 값).
- 임시 실행기: `tools/eval_map_rmversions_ssd.py`(신규 파일, 정식
  `eval_map_rmversions.py`와 `eval_map_newrm_ssd.py`는 수정하지 않음). RAW 도메인
  렌더링에는 `rm_versions.run_arm`을 재사용하므로(YOLO 실행과 동일한 arm 이미지),
  `eval_map_newrm_ssd.py`의 torchvision-SSD 로딩 방식과 COCO80->COCO91 카테고리
  재매핑을 그대로 쓴다(torchvision SSD 출력은 빈 번호가 있는 91-id COCO 공간을 쓴다).
  GT 박스는 전해상도 픽셀 좌표로 만들고, 검출기 박스는 (절반 해상도일 수 있는, binning된)
  렌더링 이미지에서 전해상도로 되돌려 채점한다. 이는 `eval_map_rmversions.py`의
  공정한 버킷팅 방식과 같다.
- 실행한 버전: **R0**(기준 2x2 bin), **R1**(전해상도 VST-LUT), **R3**(전해상도
  CLAHE, 추가 비용이 작아 포함). R2(bin+denoise 변형)는 R1 대 R0 문제의 핵심이
  아니어서 생략했다.
- 데이터셋: `data/exdark_val`(실제 저조도 사진)과 `data/coco_val`(합성 RAW/저조도
  경로를 쓰는 COCO 검증 부분집합). 각각 n=150, CPU만 사용했다.

## 결과 (mAP@[.5:.95] COCOeval; n=150)

| 검출기 | 데이터셋 | R0 mAP | R1 mAP | R1-R0 차이 | R0 mAP@50 | R1 mAP@50 | R3 mAP | R3 mAP@50 |
|---|---|---|---|---|---|---|---|---|
| SSDLite-MobileNetV3 (이번 실행) | ExDark | 0.0732 | 0.0684 | **-0.0048** | 0.1430 | 0.1409 | 0.0693 | 0.1400 |
| SSDLite-MobileNetV3 (이번 실행) | COCO   | 0.1959 | 0.2085 | **+0.0126** | 0.2917 | 0.3134 | 0.2087 | 0.3070 |
| YOLOv8n (이전 실행, 같은 브랜치)   | ExDark | 0.0777 | 0.0838 | +0.0061 | 0.1640 | 0.1768 | 0.0811 | 0.1777 |
| YOLOv8n (이전 실행, 같은 브랜치)   | COCO   | 0.2989 | 0.3263 | +0.0274 | 0.4536 | 0.4896 | 0.3373 | 0.4885 |
| YOLOv8s (이전 실행, 같은 브랜치)   | ExDark | 0.0994 | 0.1087 | +0.0093 | 0.2072 | 0.2359 | 0.1057 | 0.2316 |
| YOLOv8s (이전 실행, 같은 브랜치)   | COCO   | 0.3486 | 0.3979 | +0.0493 | 0.5249 | 0.5775 | 0.3892 | 0.5519 |

CSV: `isppipeline/hls/results/map_rm_ssd_2026-07-05.csv` (이번 실행의 원본 행,
스키마는 `map_rm_{exdark,coco}_yolov8{n,s}_2026-07-05.csv`와 동일).

## 판정

R1이 전해상도에서 binning(R0)보다 낫다는 결론은 구조가 다른 검출기에도
**부분적으로만 일반화된다**. 이 부분적 실패는 잡음 때문이 아니라 의미 있는
정보를 담고 있다. **COCO**에서는 SSDLite가 YOLO 계열 결과를 재현한다(R1이
R0보다 mAP +0.0126, mAP@50 +0.022 높음). 부호가 같고 상대적 크기도
YOLOv8n(+0.0274), YOLOv8s(+0.0493)와 비슷하다. 그러나 이 RM 트랙의 실제 목표
도메인인 실제 저조도 벤치마크 **ExDark**에서는 SSDLite가 순서를 **뒤집는다**.
R0가 R1보다 mAP 0.0048 앞선다(0.0732 대 0.0684). 같은 데이터에서 두 YOLO
모델은 비슷한 크기의 차이(+0.0061 / +0.0093)로 R1이 앞선다. ExDark의 두 방향
차이는 모두 n=150의 표본 잡음에 비해 작다(0.005~0.01 범위의 한 자릿수 mAP 포인트는
이 캠페인의 YOLO 변형들 안에서도 부호가 뒤바뀐 적이 있다. 예: R2 대 R0). 따라서
R1에 대한 강한 반증은 아니다. 그렇다고 명확한 확인도 아니다. 세 검출기 중
SSDLite만이 가장 중요한 데이터셋에서 "R1 > R0"가 성립하지 않는다.
**결론: R1이 R0보다 낫다는 결과는 보편적이 아니라 검출기 계열과 데이터셋에 따라
달라지는 것으로 다뤄야 한다.** COCO에서는 세 검출기 모두에서 견고하게 성립한다.
ExDark에서는 YOLO 계열(3개 중 2개 검출기, 원래의 검증 근거)에서 성립하지만 SSD에서는
성립이 분명하지 않다. RM 트랙의 저조도 주장에 대한 주된 검증 근거는 계속
YOLOv8n + YOLOv8s이며, 이 SSD 교차 검증은 깨끗한 통과가 아니라 주장의 범위를
"검출기 계열 일반화는 COCO에서 확인, 더 어려운 실제 저조도 벤치마크 ExDark에서는
미확인(오히려 약하게 반박됨)"으로 좁히라는 주의 신호로 읽어야 한다.
