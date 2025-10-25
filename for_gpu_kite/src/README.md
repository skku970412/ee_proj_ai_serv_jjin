# Source Skeleton

`src/` 디렉터리는 vLLM과 LMCache 패치 프로토타입을 위한 스켈레톤을 담는다.

예상 하위 구성:

- `vllm_patch/`
  - `block_manager_patch.py`: 페이지 메타데이터 확장, loc 상태 관리
  - `dual_resident_policy.py`: promote/evict/on_fault 훅 구현
- `lmcache_adapter/`
  - `shadow_store.py`: CPU shadow 저장소 래퍼, pinned memory 풀
- `telemetry/`
  - `metrics.py`: PCIe 전송량, shadow hit rate 카운터 노출

구현에 착수하면 위 구조를 따라 파일을 추가하고, 실험에 필요한 플래그를 vLLM 런처에 연결할 예정이다.
