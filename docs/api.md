# API и MCP

Симулятор слушает TCP `127.0.0.1:8770`: одна строка JSON на команду, одна строка JSON в ответ. Снаружи компьютера порт не виден.

## Python

Нужна только стандартная библиотека, файл [`py/aeronautica.py`](../py/aeronautica.py).

```python
import sys; sys.path.insert(0, 'py')
import aeronautica

process, sim = aeronautica.launch()        # или sim = aeronautica.Sim(), если окно уже открыто
sim('fly', kind='copter', physics='jolt', preset='fpv5')
sim('takeoff', id=0, alt=15)               # ответит после отрыва от земли
sim('goto', id=0, east=30, north=10, alt=20)
print(sim.vehicle(0)['rel_alt'])
sim('quit')
```

Из командной строки:

```
python py/aeronautica.py status
python py/aeronautica.py takeoff id=0 alt=15
```

## Команды

В ответе всегда есть `ok`, при отказе `error` с причиной.

| Команда | Параметры | Что делает |
|---|---|---|
| `status` | | аппараты, погода, fps, миссия |
| `fly` | `kind`, `count`, `physics`, `preset` или `build` | поставить аппараты и запустить автопилоты |
| `add` | `kind`, `count`, `physics` | добавить аппараты к летящим |
| `stop` | | закончить полёт |
| `takeoff` | `id`, `alt` | взвести и взлететь |
| `goto` | `id`, `east`, `north`, `alt` | лететь в точку, метры от центра полигона |
| `mode` | `id`, `mode` | режим ArduPilot: `GUIDED`, `LOITER`, `RTL`, `LAND`… |
| `trick` | `id`, `name` | `flip`, `orbit`, `chase_car`, `chase_person`, `motor_fail` |
| `pilot` | `on`, `sticks` | стики: `[крен, тангаж, газ, рыскание]`, числа с точкой от -1 до 1 |
| `mission` | `mission`, `physics`, `seed`, `name` | слетать миссию и записать паспорт |
| `repeat` | `run` | повторить прогон по паспорту |
| `weather` | `wind`, `gust`, `wind_dir`, `sun_elev`, `sun_az`, `clouds`, `fog` | ветер и свет |
| `radio` | `video`, `mw`, `noise_db`, `control_loss` | связь, в ответе уровень сигнала и причина тени |
| `build` | `preset` или `parts` | расчёт сборки без полёта |
| `camera` | `mode`, `yaw`, `pitch`, `dist`, `hide_ui` | 0 вокруг дрона, 1 от первого лица, 2 с земли; углы в радианах |
| `screenshot` | `name` | снимок окна в `runs/shots` |
| `onboard` | `name` | снимок бортовой камеры и рамки объектов |
| `record` | `on`, `name` | запись полёта |
| `dataset` | `count`, `scenario`, `classes`, `width`, `height`, `seed`, `val`, `masks`, `depth`, `name` | начать датасет, отвечает сразу; ход виден в `status` |
| `dataset_stop` | | остановить генерацию, готовые кадры останутся |
| `graphics` | `preset` | `low`, `medium`, `high`, `ultra` |
| `quit` | | закрыть программу |

## MCP

Симулятором может управлять ИИ-помощник:

```
claude mcp add aeronautica -- python <путь>/py/mcp_server.py
```

Инструменты: `sim_start`, `sim_quit`, `sim_status`, `fly`, `takeoff`, `goto`, `set_mode`, `weather`, `screenshot`, `run_mission`, `repeat_run`, `list_runs`, `make_dataset`, `dataset_status`, `dataset_stop`. Они управляют только симуляцией, до настоящего аппарата не достают.
