# Отчёт о решении АБУ

## Архитектура
- Доверенная часть (tcb): `mission_controller.py`, `security_monitor.py`
- Недоверенная часть (other): HTTP‑слой, псевдо‑ИИ, журнал, numpy
- IPC через `multiprocessing.Queue`, монитор безопасности с политиками (`sys/ipc_policies.json`)

## Цели безопасности
- SG_ADS_Authorized_critical_commands → монитор проверяет разрешённые маршруты
- SG_ADS_Controlled_operations → `MissionController` проверяет лимиты глубины, RPM, аварийный стоп

## Тесты безопасности
- `test_security_monitor.py` – проверка запрещённых/разрешённых IPC‑сообщений (маркер `security`)
- `test_mission_controller.py` – покрытие логики ДВБ (62%)

## Сертификация
- `certificate_id`: <5b62daaa75787aca500e945649d6e57dcd7d1cc81e177915e1499008d1eb0cde>

## Зависимости
- `requirements.txt` – пустой
- `requirements-other.txt` – fastapi, uvicorn, pydantic, httpx, numpy
- SBOM_TCB не содержит numpy, SBOM_OTHER – содержит
