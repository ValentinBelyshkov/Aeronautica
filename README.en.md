<p align="center"><img src="docs/media/cover.en.jpg" alt="Aeronautica: a drone simulator with the real ArduPilot" width="100%"></p>

<p align="center"><a href="README.md">Русский</a> · <b>English</b></p>

**Aeronautica** is a drone simulator that flies the real ArduPilot autopilot. Build your own aircraft, see whether it can take off, and fly it with your radio. Nothing to install.

<p align="center"><a href="https://github.com/ValentinBelyshkov/Aeronautica/raw/master/docs/media/aeronautica.mp4"><img src="docs/media/preview.webp" alt="Flying in the simulator" width="100%"></a><br><sub>Click to download the full video (29 s, 4 MB)</sub></p>

## Download

**[Latest version for Windows 10 and 11](https://github.com/ValentinBelyshkov/Aeronautica/releases/latest)**, about 50 MB. Unpack the whole archive, run `Aeronautica.exe` and press «Лететь» (Fly). The autopilot is included and needs about a minute to get ready.

The program is not code-signed, so Windows may show a warning. The interface and the detailed documentation are in Russian for now.

## Features

- **Drone builder:** from a 3″ FPV quad to a hexacopter that lifts a person. It shows whether the build flies, what burns out and what to change.
- **First-person flight** with a USB radio, gamepad or joystick, and a view for VR headsets (OpenXR).
- **Radio link:** analog noise, digital breakup, radio shadow from hills and buildings, return to home when control is lost.
- **Real autopilot:** unmodified ArduPilot SITL in lockstep at 400 Hz. Mission Planner and QGroundControl connect to TCP 5790.
- **Two physics engines:** Standard is fast, Jolt has collisions.
- **Repeatable missions:** every run gets a passport and can be flown again under the same conditions.
- **Python API and MCP:** see [docs/api.md](docs/api.md).

```python
import sys; sys.path.insert(0, 'py')
import aeronautica

process, sim = aeronautica.launch()
sim('fly', kind='copter', physics='jolt', preset='fpv5')
sim('takeoff', id=0, alt=15)
sim('goto', id=0, east=30, north=10, alt=20)
```

## Not ready yet

- Only the **copter** is tested. Planes, rovers, datasets, hardware checks and multiplayer are drafts in the code.
- Flights are on the built-in **test range**; the map module is not published yet.
- The **VR** view was checked without a headset, by the pictures for both eyes.
- The build calculator is accurate to **about 20%**. That is not enough for a real drone, least of all one carrying a person.

## License

Source-available for noncommercial use under [PolyForm Noncommercial 1.0.0](LICENSE.md). **Commercial use needs a separate license:** write in [Issues](https://github.com/ValentinBelyshkov/Aeronautica/issues).

ArduPilot, Godot and other third-party software have their own terms: [THIRD_PARTY.md](THIRD_PARTY.md).
