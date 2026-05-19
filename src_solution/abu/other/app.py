"""HTTP API прототипа АБУ (недоверенная часть). ""
""Все критичные решения передаются в ДВБ через IPC."""

from __future__ import annotations

import os
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from abu.other.event_log import EventLevel, default_log
from abu.other.numpy_workflow import smooth_vibration_window
from abu.other.pseudo_ai import anomaly_vibration, regime_suggest, risk_flag

# Импорт IPC-клиента (передаётся через фабрику)
from .ipc_client import IPCClient


class MissionIn(BaseModel):
    """Входное задание на бурение."""

    target_depth_m: float = Field(gt=0, le=200)
    max_rpm: float = Field(default=300.0, gt=0)


class MissionState(BaseModel):
    """Состояние текущей миссии."""

    mission_id: str
    target_depth_m: float
    depth_m: float = 0.0
    rpm: float = 0.0
    torque_nm: float = 2000.0
    pressure: float = 120.0
    vibration_samples: list[float] = Field(default_factory=list)
    status: str = "running"


class AISuggestIn(BaseModel):
    depth_m: float = Field(ge=0)
    torque_nm: float = Field(ge=0)


def create_app(request_queue, response_queue) -> FastAPI:
    """
    Фабрика приложения FastAPI.

    :param request_queue: очередь multiprocessing.
    Queue для отправки сообщений монитору
    :param response_queue: очередь для получения ответов от монитора
    :return: настроенное приложение FastAPI
    """
    app = FastAPI(title="АБУ (недоверенная часть)", version="0.2.0")
    client = IPCClient(request_queue, response_queue)

    # Внутреннее состояние только для ответов на GET/status и /missions/current
    # Реальное состояние миссии хранится в ДВБ (mission_controller).
    _cached_mission: MissionState | None = None

    @app.get("/api/v1/health")
    def health() -> dict[str, str]:
        default_log.record(EventLevel.INFO, "health_check")
        return {"status": "ok", "service": "abu"}

    @app.get("/api/v1/events/ring")
    def events_ring() -> dict[str, list[str]]:
        return {"lines": default_log.ring_snapshot()}

    @app.get("/api/v1/events/full")
    def events_full_tail() -> dict[str, str]:
        return {"log": default_log.read_full_tail()}

    @app.get("/api/v1/status")
    def status() -> dict[str, Any]:
        """Запрашиваем состояние миссии через IPC у ДВБ."""
        nonlocal _cached_mission
        resp = client.send({
            "from": "other",
            "to": "tcb",
            "type": "get_status"
        })
        if resp.get("error") == "no_mission":
            return {"idle": True}
        # Если есть активная миссия, resp содержит поля depth, rpm, risk и т.д.
        # Обновляем кэш для единообразия ответа
        if _cached_mission is not None:
            _cached_mission.depth_m = resp.get("depth", 0.0)
            _cached_mission.rpm = resp.get("rpm", 0.0)
            _cached_mission.status = resp.get("status", "running")
            # остальные поля (torque, pressure, vibration) можно обновить из локальной симуляции
            # или тоже получать от ДВБ; для простоты оставляем локальную
            # генерацию
            _cached_mission.torque_nm = 2000 + _cached_mission.depth_m * 30
            _cached_mission.pressure = 120 + _cached_mission.depth_m * 0.4
            # вибрация генерируется в tick, здесь можно пропустить
        else:
            # fallback – создать фиктивный объект, чтобы вернуть хотя бы что-то
            _cached_mission = MissionState(
                mission_id="unknown",
                target_depth_m=100.0,
                depth_m=resp.get("depth", 0.0),
                rpm=resp.get("rpm", 0.0),
                status=resp.get("status", "running")
            )
        risk = risk_flag(
            anomaly_vibration(
                _cached_mission.vibration_samples) if _cached_mission.vibration_samples else 0.0,
            _cached_mission.pressure,
            _cached_mission.depth_m,
        )
        return {
            "idle": False,
            "mission_id": _cached_mission.mission_id,
            "depth_m": _cached_mission.depth_m,
            "rpm": _cached_mission.rpm,
            "torque_nm": _cached_mission.torque_nm,
            "pressure": _cached_mission.pressure,
            "vibration_score": anomaly_vibration(
                _cached_mission.vibration_samples) if _cached_mission.vibration_samples else 0.0,
            "risk": risk,
            "mission_status": _cached_mission.status,
        }

    @app.post("/api/v1/missions")
    def start_mission(body: MissionIn) -> dict[str, Any]:
        """Запрос на старт миссии – проверяется ДВБ."""
        nonlocal _cached_mission
        resp = client.send({
            "from": "other",
            "to": "tcb",
            "type": "start_mission",
            "target_depth_m": body.target_depth_m,
            "max_rpm": body.max_rpm,
        })
        if resp.get("status") == "accepted":
            mid = str(uuid.uuid4())
            # Сохраняем кэш для последующих GET-запросов
            _cached_mission = MissionState(
                mission_id=mid,
                target_depth_m=body.target_depth_m,
                rpm=min(150.0, body.max_rpm),
            )
            default_log.record(
                EventLevel.INFO,
                f"mission_started mission_id={mid} target_depth_m={
                    body.target_depth_m}",
            )
            return {"accepted": True, "mission_id": mid}
        else:
            default_log.record(
                EventLevel.WARNING,
                f"mission_start_rejected: {
                    resp.get('error')}")
            raise HTTPException(
                status_code=403,
                detail="Mission not allowed by security policy")

    @app.get("/api/v1/missions/current")
    def current_mission() -> dict[str, Any]:
        """Возвращает текущую миссию (из кэша)."""
        nonlocal _cached_mission
        if _cached_mission is None:
            raise HTTPException(status_code=404, detail="нет активной миссии")
        # Дополнительно можно запросить свежие данные у ДВБ
        resp = client.send(
            {"from": "other", "to": "tcb", "type": "get_status"})
        if resp.get("error") == "no_mission":
            _cached_mission = None
            raise HTTPException(status_code=404, detail="нет активной миссии")
        # Обновляем кэш
        _cached_mission.depth_m = resp.get("depth", _cached_mission.depth_m)
        _cached_mission.rpm = resp.get("rpm", _cached_mission.rpm)
        _cached_mission.status = resp.get("status", _cached_mission.status)
        return _cached_mission.model_dump()

    @app.post("/api/v1/missions/tick")
    def tick_step() -> dict[str, Any]:
        """
        Один шаг симуляции. ДВБ решает, можно ли продолжать, и обновляет состояние.
        """
        nonlocal _cached_mission
        if _cached_mission is None:
            raise HTTPException(status_code=400, detail="нет миссии")

        # Отправляем запрос в ДВБ на выполнение шага
        # Передаём текущие показатели (вибрация и т.д.)– они генерируются здесь
        # (недоверенная часть собирает данные, но решение принимает ДВБ)
        new_vib = 0.1 + 0.05 * (_cached_mission.depth_m %
                                3)  # эмуляция нового замера
        _cached_mission.vibration_samples.append(new_vib)
        # просто для примера, numpy в other
        smooth_vibration_window(_cached_mission.vibration_samples)

        # Получаем рекомендацию режима от недоверенного ИИ
        suggested_rpm, _ = regime_suggest(
            _cached_mission.depth_m, _cached_mission.torque_nm)
        # Лимит RPM из переменной окружения (недоверенный код может его
        # прочитать, но финальное решение в ДВБ)
        env_max_rpm = float(os.environ.get("ABU_MAX_RPM", "300"))

        resp = client.send({
            "from": "other",
            "to": "tcb",
            "type": "tick",
            "current_depth": _cached_mission.depth_m,
            "suggested_rpm": suggested_rpm,
            "env_max_rpm": env_max_rpm,
            # последние 10 замеров
            "vibration_samples": _cached_mission.vibration_samples[-10:],
            "torque_nm": _cached_mission.torque_nm,
            "pressure": _cached_mission.pressure,
        })

        if "error" in resp:
            default_log.record(
                EventLevel.ERROR,
                f"tick_rejected: {
                    resp['error']}")
            raise HTTPException(status_code=403, detail="Tick not allowed")

        # Обновляем локальный кэш на основе ответа ДВБ
        _cached_mission.depth_m = resp.get("depth", _cached_mission.depth_m)
        _cached_mission.rpm = resp.get(
            "rpm", suggested_rpm)  # ДВБ может скорректировать RPM
        _cached_mission.status = resp.get("status", _cached_mission.status)
        _cached_mission.torque_nm = 2000 + _cached_mission.depth_m * 30
        _cached_mission.pressure = 120 + _cached_mission.depth_m * 0.4

        # Логируем событие (недоверенный лог)
        default_log.record(
            EventLevel.INFO,
            f"tick depth={_cached_mission.depth_m} vib_len={len(_cached_mission.vibration_samples)}"
        )

        # Если ДВБ сообщил об остановке, сбрасываем миссию
        if resp.get("stopped"):
            _cached_mission = None
            default_log.record(
                EventLevel.WARNING,
                f"mission_stopped: {
                    resp['stopped']}")

        risk = risk_flag(
            anomaly_vibration(
                _cached_mission.vibration_samples) if _cached_mission and _cached_mission.vibration_samples else 0.0,
            _cached_mission.pressure if _cached_mission else 0.0,
            _cached_mission.depth_m if _cached_mission else 0.0,
        ) if _cached_mission else "low"

        return {
            "mission": _cached_mission.model_dump() if _cached_mission else None,
            "risk": risk,
            "stopped": resp.get("stopped"),
        }

    @app.post("/api/v1/ai/suggest")
    def ai_suggest(body: AISuggestIn) -> dict[str, float]:
        """Псевдо-ИИ рекомендации (недоверенные, возвращаются напрямую)."""
        rpm, feed = regime_suggest(body.depth_m, body.torque_nm)
        return {"suggested_rpm": rpm, "suggested_feed_mm_rev": feed}

    return app
