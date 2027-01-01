<p align="center"><img src="docs/media/cover.en.jpg" alt="Aeronautica: a drone simulator with the real ArduPilot" width="100%"></p>

<p align="center">
  <a href="https://github.com/ValentinBelyshkov/Aeronautica/releases/latest"><img src="https://img.shields.io/github/v/release/ValentinBelyshkov/Aeronautica?label=download&color=ff7f1f" alt="Latest version"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-2b2f36" alt="Windows 10 and 11">
  <img src="https://img.shields.io/badge/Godot-4.7-478cbf" alt="Godot 4.7">
  <img src="https://img.shields.io/badge/ArduPilot-SITL-2b2f36" alt="ArduPilot SITL">
  <a href="LICENSE.md"><img src="https://img.shields.io/badge/license-PolyForm%20NC-2b2f36" alt="PolyForm Noncommercial"></a>
</p>

<p align="center"><a href="README.md">Русский</a> · <b>English</b></p>

**Aeronautica** is a drone simulator that flies the real ArduPilot autopilot. Build your own aircraft, see whether it can take off, and fly it with your radio. Nothing to install.

<p align="center"><a href="https://github.com/ValentinBelyshkov/Aeronautica/raw/master/docs/media/aeronautica.mp4"><img src="docs/media/preview.webp" alt="Flying in the simulator" width="100%"></a><br><sub>Click to download the full video (33 s, 10 MB)</sub></p>

## Download

**[Latest version for Windows 10 and 11](https://github.com/ValentinBelyshkov/Aeronautica/releases/latest)**, about 50 MB. Unpack the whole archive, run `Aeronautica.exe` and press «Лететь» (Fly). The autopilot is included and needs about a minute to get ready.

The program is not code-signed, so Windows may show a warning. The interface is in Russian for now.

> The pictures and the video on this page show the new graphics. For now they and the datasets exist only [in the source code](docs/development.md), not in the ready-made 0.3.1 build.

## Features

<table>
<tr>
<td width="50%"><img src="docs/media/configurator.jpg" alt="Drone builder"><br><b>Build your own drone</b><br>From a 3″ FPV quad to a hexacopter that carries a person. See at once whether it flies, what burns out and what to change.</td>
<td width="50%"><img src="docs/media/fpv.jpg" alt="First-person view"><br><b>Fly in first person</b><br>USB radio, gamepad or joystick. There is a view for VR headsets.</td>
</tr>
<tr>
<td><img src="docs/media/radio.jpg" alt="Video link interference"><br><b>A link with interference</b><br>Analog gets noisy, digital breaks up. Hills and buildings cast a radio shadow; when control is lost, the autopilot flies home by itself.</td>
<td><img src="docs/media/flight.jpg" alt="Flying over the test range"><br><b>The real autopilot</b><br>Unmodified ArduPilot, 400 steps per second. Mission Planner and QGroundControl can connect.</td>
</tr>
<tr>
<td><img src="docs/media/dataset.jpg" alt="Dataset frames with boxes"><br><b>Labelled datasets</b><br>YOLO and COCO boxes, masks and depth for six classes. The program checks a finished set by itself.</td>
<td><img src="docs/media/people.jpg" alt="Drone with a person on board"><br><b>Realistic graphics</b><br>Ground, skies and people come from scans and photographs; drones and cars have PBR materials.</td>
</tr>
</table>

- **Two physics engines:** Standard is fast, Jolt has collisions.
- **Run passport:** a mission with an accuracy check that can be repeated under the same conditions with one button.
- **Tricks:** flip, orbit, car chase, motor failure.
- **Python API and MCP:** a script or an AI assistant can control the flight.

## Control from Python

```python
import sys; sys.path.insert(0, 'py')
import aeronautica

process, sim = aeronautica.launch()
sim('fly', kind='copter', physics='jolt', preset='fpv5')
sim('takeoff', id=0, alt=15)
sim('goto', id=0, east=30, north=10, alt=20)
```

All commands and the MCP setup: [docs/api.md](docs/api.md).

## Documentation

The documents are in Russian for now.

| | |
|---|---|
| [Guide](docs/guide.md) | keys, radio, builder, link, VR, common problems |
| [API and MCP](docs/api.md) | commands for Python and AI assistants |
| [Running from source](docs/development.md) | build and checks |
| [How it works](docs/architecture.md) | diagram and folder map |
| [Roadmap](docs/ROADMAP.md) | what is done and what comes next |
| [Changelog](CHANGELOG.md) | what changed |

## Not ready yet

- Only the **copter** is tested. Planes, rovers, hardware checks and multiplayer are drafts in the code.
- Flights are on the built-in **test range** only; the map module is not published yet.
- The **VR** view was checked without a headset, by the pictures for both eyes.
- **Datasets** have not been tested against real footage: how much they help a neural network is not measured yet.
- The build calculator is accurate to **about 20%**. That is not enough for a real drone, least of all one carrying a person.

Tried it with a real headset, a radio or on a slow computer? [Tell us how it went](https://github.com/ValentinBelyshkov/Aeronautica/issues/new/choose).

## License

The code is available for noncommercial use: [PolyForm Noncommercial 1.0.0](LICENSE.md). You may read, change and share it for free as long as the purpose is noncommercial.

**Commercial use needs a separate license.** Write to us in [Issues](https://github.com/ValentinBelyshkov/Aeronautica/issues).

ArduPilot, Godot, the scans and other third-party material have their own terms: [THIRD_PARTY.md](THIRD_PARTY.md).
