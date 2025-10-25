"""
KITE-lite connector for vLLM + LMCache.

이 모듈은 LMCache의 Dynamic Connector(V1)를 상속해 GPU ↔ CPU 저장 경로에
짧은 shadow TTL을 적용한다. shadow TTL 동안 LMCache controller에 pin을 요청해
CPU 사본을 유지하고, TTL이 지나면 자동 해제되도록 한다.
"""

from __future__ import annotations

import logging
import os
from contextlib import suppress
from dataclasses import dataclass
from typing import Any, Dict, Iterable, Optional

try:
    from lmcache.connector.v1 import LMCacheConnectorV1  # type: ignore
    from lmcache.controller import LMCacheController  # type: ignore
except Exception:  # pragma: no cover - 개발 환경에서만 발생
    LMCacheConnectorV1 = object  # type: ignore
    LMCacheController = None  # type: ignore

try:
    from vllm.logger import init_logger  # type: ignore
except Exception:  # pragma: no cover
    def init_logger(name: str) -> logging.Logger:
        logging.basicConfig(level=logging.INFO)
        return logging.getLogger(name)


LOG = init_logger("kite.connector")


@dataclass
class ShadowConfig:
    """Shadow pinning 동작을 제어하는 설정."""

    ttl_seconds: float = 0.75
    enable_layer_pin: bool = True
    log_failures: bool = True

    @classmethod
    def from_env(cls) -> "ShadowConfig":
        ttl = float(os.getenv("SHADOW_TTL", "0.75"))
        enable = os.getenv("SHADOW_ENABLE_LAYER_PIN", "1") != "0"
        log_failures = os.getenv("SHADOW_LOG_FAILURES", "1") != "0"
        return cls(ttl_seconds=ttl, enable_layer_pin=enable, log_failures=log_failures)


class KiteShadowConnectorV1(LMCacheConnectorV1):  # type: ignore
    """
    LMCacheConnectorV1을 상속해 KV 저장 순간 CPU shadow pin을 수행한다.

    LMCache controller는 레이어별로 pin/unpin API를 제공한다. KITE-lite는
    레이어 저장 직후 pin을 호출하고, 실패하면 경고만 남긴다.
    """

    def __init__(
        self,
        *args: Any,
        shadow_config: Optional[ShadowConfig] = None,
        controller: Optional[LMCacheController] = None,
        **kwargs: Any,
    ) -> None:
        self.shadow_config = shadow_config or ShadowConfig.from_env()
        super().__init__(*args, **kwargs)  # type: ignore[misc]
        self._controller = controller or self._maybe_create_controller()
        if self._controller is None:
            LOG.warning("LMCache controller를 찾을 수 없어 shadow pin을 비활성화합니다.")

    def _maybe_create_controller(self) -> Optional[LMCacheController]:
        if LMCacheController is None:
            return None
        with suppress(Exception):
            return LMCacheController.from_env()
        return None

    # --- overrides ---
    def save_kv_layer(
        self,
        *args: Any,
        layer_id: int,
        **kwargs: Any,
    ) -> Any:
        """
        부모 메서드로 실제 저장을 마친 뒤 shadow pin을 시도한다.
        """
        result = super().save_kv_layer(*args, layer_id=layer_id, **kwargs)  # type: ignore[misc]
        self._pin_layer(layer_id)
        return result

    def start_load_kv(self, *args: Any, **kwargs: Any) -> Any:
        """
        layer load가 시작되면 pin은 더 이상 필요하지 않으므로 미리 해제한다.
        """
        layer_ids: Iterable[int] = kwargs.get("layer_ids") or []
        self._unpin_layers(layer_ids)
        return super().start_load_kv(*args, **kwargs)  # type: ignore[misc]

    # --- helpers ---
    def _pin_layer(self, layer_id: int) -> None:
        if not self.shadow_config.enable_layer_pin or self._controller is None:
            return
        ttl = max(self.shadow_config.ttl_seconds, 0.0)
        try:
            self._controller.pin(layer_id=layer_id, ttl_seconds=ttl)
        except Exception as exc:  # pragma: no cover
            if self.shadow_config.log_failures:
                LOG.warning("Shadow pin 실패(layer=%s, ttl=%.2f): %s", layer_id, ttl, exc)

    def _unpin_layers(self, layer_ids: Iterable[int]) -> None:
        if self._controller is None:
            return
        for layer_id in layer_ids:
            with suppress(Exception):
                self._controller.unpin(layer_id=layer_id)


def build_connector_config() -> Dict[str, Any]:
    """
    서버 런처 스크립트에서 import해 사용할 공용 설정 팩토리.
    """
    cfg = ShadowConfig.from_env()
    return {
        "connector_cls": KiteShadowConnectorV1,
        "connector_kwargs": {
            "shadow_config": cfg,
        },
    }


__all__ = ["KiteShadowConnectorV1", "ShadowConfig", "build_connector_config"]
