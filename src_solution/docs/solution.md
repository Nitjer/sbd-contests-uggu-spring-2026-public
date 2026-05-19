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
- IPC‑политики проверяются в [`src_solution/tests/test_security_monitor.py`](src_solution/tests/test_security_monitor.py).
- Логика ДВБ покрыта в [`src_solution/tests/test_mission_controller.py`](src_solution/tests/test_mission_controller.py).
- Журналирование тестируется в [`src_solution/tests/test_event_log_integration.py`](src_solution/tests/test_event_log_integration.py).
- Сквозной сценарий с ЦР – `tests/test_e2e_abu_dm_scenario.py`.

## Сквозное тестирование
Сценарий регистрации АБУ в ЦР, выдачи миссии и выполнения проверен в автотесте `tests/test_e2e_abu_dm_scenario.py`. Тест проходит успешно, что подтверждает соответствие `docs/operational_scenario_v1.md`.

## Сертификация
- `certificate_id`: <4e5b6f988bd534d396efed9c7ec2044a724db18f766c18c639026778fe972298>

## Зависимости
- `requirements.txt` – пустой
- `requirements-other.txt` – fastapi, uvicorn, pydantic, httpx, numpy
- SBOM_TCB не содержит numpy, SBOM_OTHER – содержит
