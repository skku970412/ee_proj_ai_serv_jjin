"""
Backward-compatible entrypoint that re-exports the instrumented connector.

기존 런처 스크립트에서 `kite_connector` 모듈을 임포트하던 코드를 유지하기 위해
`src/kite_runtime/kite_connector.py`에 있는 계측 버전을 그대로 노출한다.
"""

import os

from .kite_runtime.kite_connector import (  # noqa: F401
    KiteShadowConnectorV1,
)


def build_connector_config():
    """
    서버 런처들이 기존과 같은 인터페이스로 커넥터 설정을 얻을 수 있도록
    kite_runtime 쪽의 팩토리를 호출한다.
    """
    from .kite_runtime.kite_connector import (
        KiteShadowConnectorV1 as _Connector,
    )
    ttl = float(os.getenv("SHADOW_TTL", "0.75"))
    pin_on_save = os.getenv("SHADOW_ENABLE_LAYER_PIN", "1") != "0"
    lmcache_engine = os.getenv("LMCACHE_ENGINE_NAME", "vllm_v1")
    return {
        "connector_cls": _Connector,
        "connector_kwargs": {
            "kv_connector_extra_config": {
                "shadow_ttl_s": ttl,
                "pin_on_save": pin_on_save,
                "lmcache_engine_name": lmcache_engine,
            }
        },
    }


__all__ = ["KiteShadowConnectorV1", "build_connector_config"]
