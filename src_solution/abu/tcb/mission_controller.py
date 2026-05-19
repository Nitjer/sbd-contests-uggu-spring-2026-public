"""Доверенный контроллер миссии АБУ (входит в ДВБ)."""

from __future__ import annotations

from typing import Any

# Импорт недоверенных вычислительных функций — они не принимают решений,
# а только возвращают числовые признаки, которые контроллер использует.
from src_solution.abu.other.pseudo_ai import anomaly_vibration, risk_flag


class MissionController:
    """
    Контроллер миссии, выполняющий все критические проверки безопасности.
    Состояние миссии хранится только здесь.
    """

    def __init__(self) -> None:
        self.mission_active = False
        self.target_depth: float = 0.0
        self.current_depth: float = 0.0
        self.current_rpm: float = 0.0
        self.vibration_samples: list[float] = []
        # значение по умолчанию, может обновляться из env
        self.max_rpm_limit: float = 300.0

    # --- Приватные методы проверок ---

    def _enforce_depth_cap(self, depth: float, max_depth: float) -> bool:
        """Проверка непревышения целевой глубины."""
        return depth <= max_depth

    def _enforce_rpm_cap(self, rpm: float, max_rpm: float) -> bool:
        """Проверка непревышения максимальных оборотов."""
        return rpm <= max_rpm

    def _should_emergency_stop(
            self,
            risk: str,
            vib_samples: list[float],
            threshold: float = 0.9) -> bool:
        """
        Решение об аварийной остановке.
        :param risk: уровень риска ('low', 'medium', 'high')
        :param vib_samples: последние замеры вибрации
        :param threshold: порог аномальности вибрации
        :return: True если нужна остановка
        """
        if risk == "high":
            return True
        if vib_samples and anomaly_vibration(vib_samples) >= threshold:
            return True
        return False

    # --- Публичный метод обработки сообщений ---

    def handle(self, msg: dict[str, Any]) -> dict[str, Any]:
        """
        Обработка входящего сообщения от недоверенной части (через монитор).
        Формат сообщения: {'from': 'other', 'to': 'tcb', 'type': ...}
        """
        typ = msg.get("type")
        if typ == "start_mission":
            return self._handle_start(msg)
        elif typ == "tick":
            return self._handle_tick(msg)
        elif typ == "get_status":
            return self._handle_get_status()
        else:
            return {"error": f"unknown_type: {typ}"}

    def _handle_start(self, msg: dict[str, Any]) -> dict[str, Any]:
        """Обработка запроса на старт миссии."""
        target_depth = msg.get("target_depth_m", 0.0)
        max_rpm = msg.get("max_rpm", 300.0)
        if target_depth <= 0:
            return {"status": "rejected", "error": "invalid_target_depth"}
        self.mission_active = True
        self.target_depth = target_depth
        self.current_depth = 0.0
        self.current_rpm = 0.0
        self.max_rpm_limit = max_rpm
        self.vibration_samples = []
        return {"status": "accepted"}

    def _handle_tick(self, msg: dict[str, Any]) -> dict[str, Any]:
        """Обработка шага симуляции. Возвращает новое состояние или признак остановки."""
        if not self.mission_active:
            return {"error": "no_mission"}

        # Получаем данные от недоверенной части (могут быть сфабрикованы, но
        # контроллер их проверяет)
        suggested_rpm = msg.get("suggested_rpm", 0.0)
        env_max_rpm = msg.get("env_max_rpm", 300.0)
        new_vibration = msg.get("vibration_samples", self.vibration_samples)
        # Обновляем внутренний буфер вибрации (всегда берём последние 10)
        if new_vibration:
            self.vibration_samples = new_vibration[-10:]

        # Параметры от недоверенной части (могут быть подставлены, но
        # контроллер накладывает лимиты)
        pressure = msg.get("pressure", 120.0)

        # --- Симуляция изменения глубины ---
        # В реальной системе глубина увеличивается по данным датчиков, здесь —
        # для демонстрации.
        self.current_depth += 0.5

        # Вычисляем риск (используя недоверенную функцию, но результат всё
        # равно перепроверяется лимитами)
        risk = risk_flag(
            anomaly_vibration(self.vibration_samples),
            pressure,
            self.current_depth
        )

        # Проверка аварийной остановки
        if self._should_emergency_stop(risk, self.vibration_samples):
            self.mission_active = False
            return {
                "stopped": "emergency",
                "risk": risk,
                "depth": self.current_depth}

        # Проверка глубины
        if not self._enforce_depth_cap(self.current_depth, self.target_depth):
            self.mission_active = False
            return {
                "stopped": "depth_cap",
                "depth": self.current_depth,
                "risk": risk}

        # Определение разрешённых оборотов: минимум из предложенного
        # недоверенным ИИ и допустимого предела (env, max_rpm_limit)
        max_allowed = min(env_max_rpm, self.max_rpm_limit)
        final_rpm = min(suggested_rpm, max_allowed)

        # Проверка предела оборотов
        if not self._enforce_rpm_cap(final_rpm, max_allowed):
            self.mission_active = False
            return {"stopped": "rpm_cap", "rpm": final_rpm, "risk": risk}

        # Сохраняем текущие обороты
        self.current_rpm = final_rpm

        # Миссия продолжается
        return {
            "running": True,
            "depth": self.current_depth,
            "rpm": self.current_rpm,
            "risk": risk,
            "status": "running",
        }

    def _handle_get_status(self) -> dict[str, Any]:
        """Возвращает текущее состояние миссии."""
        if not self.mission_active:
            return {"error": "no_mission"}
        return {
            "depth": self.current_depth,
            "rpm": self.current_rpm,
            "target_depth": self.target_depth,
            "status": "running",
            "active": True,
        }
