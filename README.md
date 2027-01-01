<p align="center"><img src="docs/media/cover.jpg" alt="Aeronautica: симулятор дронов с настоящим ArduPilot" width="100%"></p>

<p align="center">
  <a href="https://github.com/ValentinBelyshkov/Aeronautica/releases/latest"><img src="https://img.shields.io/github/v/release/ValentinBelyshkov/Aeronautica?label=%D1%81%D0%BA%D0%B0%D1%87%D0%B0%D1%82%D1%8C&color=ff7f1f" alt="Последняя версия"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-2b2f36" alt="Windows 10 и 11">
  <img src="https://img.shields.io/badge/Godot-4.7-478cbf" alt="Godot 4.7">
  <img src="https://img.shields.io/badge/ArduPilot-SITL-2b2f36" alt="ArduPilot SITL">
  <a href="LICENSE.md"><img src="https://img.shields.io/badge/%D0%BB%D0%B8%D1%86%D0%B5%D0%BD%D0%B7%D0%B8%D1%8F-PolyForm%20NC-2b2f36" alt="PolyForm Noncommercial"></a>
</p>

<p align="center"><b>Русский</b> · <a href="README.en.md">English</a></p>

**Aeronautica** — это симулятор дронов, в котором летает настоящий автопилот ArduPilot. Соберите свой аппарат, проверьте, взлетит ли он, и полетайте с пультом. Устанавливать ничего не нужно.

<p align="center"><a href="https://github.com/ValentinBelyshkov/Aeronautica/raw/master/docs/media/aeronautica.mp4"><img src="docs/media/preview.webp" alt="Полёт в симуляторе" width="100%"></a><br><sub>Нажмите, чтобы скачать видео целиком (33 с, 10 МБ)</sub></p>

## Скачать

**[Последняя версия для Windows 10 и 11](https://github.com/ValentinBelyshkov/Aeronautica/releases/latest)**, около 50 МБ. Распакуйте архив целиком, запустите `Aeronautica.exe` и нажмите «Лететь». Автопилот уже внутри, на подготовку ему нужно около минуты.

У программы нет цифровой подписи, поэтому Windows может показать предупреждение.

> Картинки и видео на этой странице сняты с новой графикой. Она и датасеты пока есть только [в исходниках](docs/development.md), в готовой сборке 0.3.1 их ещё нет.

## Что умеет

<table>
<tr>
<td width="50%"><img src="docs/media/configurator.jpg" alt="Конфигуратор дронов"><br><b>Собрать свой дрон</b><br>От FPV 3″ до гексакоптера с человеком. Сразу видно, взлетит ли он, что сгорит и что поменять.</td>
<td width="50%"><img src="docs/media/fpv.jpg" alt="Вид от первого лица"><br><b>Полёт от первого лица</b><br>Радиопульт, геймпад или джойстик по USB. Есть вид для VR-очков.</td>
</tr>
<tr>
<td><img src="docs/media/radio.jpg" alt="Помехи видеосвязи"><br><b>Связь с помехами</b><br>Аналог шумит, цифра рассыпается. Холмы и постройки дают радиотень, без пульта автопилот сам летит домой.</td>
<td><img src="docs/media/flight.jpg" alt="Полёт на полигоне"><br><b>Настоящий автопилот</b><br>Неизменённый ArduPilot, 400 шагов в секунду. Подключаются Mission Planner и QGroundControl.</td>
</tr>
<tr>
<td><img src="docs/media/dataset.jpg" alt="Кадры датасета с рамками"><br><b>Датасеты с разметкой</b><br>Рамки YOLO и COCO, маски и глубина для шести классов. Готовый набор программа проверяет сама.</td>
<td><img src="docs/media/people.jpg" alt="Дрон с человеком"><br><b>Реалистичная графика</b><br>Земля, небо и люди сделаны по сканам и фотографиям, дроны и машины с материалами PBR.</td>
</tr>
</table>

- **Две физики:** Standard быстрая, Jolt со столкновениями.
- **Паспорт прогона:** миссия с проверкой точности и повтор одной кнопкой в тех же условиях.
- **Трюки:** сальто, облёт, погоня за машиной, отказ мотора.
- **API на Python и MCP:** полётом может управлять скрипт или ИИ-помощник.

## Управление из Python

```python
import sys; sys.path.insert(0, 'py')
import aeronautica

process, sim = aeronautica.launch()
sim('fly', kind='copter', physics='jolt', preset='fpv5')
sim('takeoff', id=0, alt=15)
sim('goto', id=0, east=30, north=10, alt=20)
```

Все команды и подключение MCP: [docs/api.md](docs/api.md).

## Документация

| | |
|---|---|
| [Руководство](docs/guide.md) | клавиши, пульт, конфигуратор, связь, VR, частые проблемы |
| [API и MCP](docs/api.md) | команды для Python и ИИ-помощника |
| [Запуск из исходников](docs/development.md) | сборка и проверки |
| [Как устроено](docs/architecture.md) | схема и карта папок |
| [Роадмап](docs/ROADMAP.md) | что готово и что дальше |
| [История версий](CHANGELOG.md) | что менялось |

## Что пока не готово

- Проверен только **коптер**. Самолёт, ровер, проверка железа и мультиплеер лежат в коде черновиками.
- Полёты только на **полигоне**, модуль карты пока не опубликован.
- Вид в **VR** проверен без шлема, по картинке для двух глаз.
- **Датасеты** на реальных снимках не проверены: насколько они помогают нейросети, ещё не измерено.
- Расчёт сборки точен **примерно до 20%**. Для настоящего дрона, тем более с человеком, этого мало.

Попробовали с настоящим шлемом, пультом или на слабом компьютере? [Расскажите, как получилось](https://github.com/ValentinBelyshkov/Aeronautica/issues/new/choose).

## Лицензия

Код открыт для некоммерческого использования: [PolyForm Noncommercial 1.0.0](LICENSE.md). Смотреть, менять и распространять его можно бесплатно, если цель некоммерческая.

**Для коммерческого использования нужна отдельная лицензия.** Напишите через [Issues](https://github.com/ValentinBelyshkov/Aeronautica/issues).

У ArduPilot, Godot, сканов и других сторонних материалов свои условия: [THIRD_PARTY.md](THIRD_PARTY.md).
