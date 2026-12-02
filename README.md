# Alvik Debug

**Monitor and test an Arduino Alvik over USB.**

Alvik Debug is a Windows desktop app for checking a physical Arduino Alvik. The dashboard shows live battery, distance, motion, touch, wheel speed and odometry readings. It also lets you test the wheels, onboard RGB LEDs, servo outputs and an optional Grove VL53L0X distance sensor.

![Alvik Debug dashboard showing live distance, motion, and wheel readings](docs/images/alvik-debug.png)

Alvik Debug connected over USB during a wheel test. The dashboard shows live distance readings, motion plots, and measured wheel speeds.

## Requirements

- Windows with Python 3.10 or later and Tcl/Tk. The app uses the Python standard library.
- An Arduino Alvik with MicroPython firmware and the Arduino Alvik library installed on the board.
- A USB data cable.

## Quick start

1. Clone the repository or choose **Code > Download ZIP** on GitHub and extract it. Keep `Run-Alvik-Debug.cmd` beside the `app` folder.
2. Turn on the Alvik, connect it via USB and close Arduino Lab or any other serial monitor. Keep attached servo horns clear because the Alvik library centers both servo outputs during initialization.
3. Double-click `Run-Alvik-Debug.cmd` and select **Connect**. The app automatically selects a single detected Arduino Nano ESP32. If needed, select or enter its COM port.

Lift both wheels before enabling wheel tests. The wheels respond immediately, and each test run stops after 10 seconds by default. Select **Stop** or press **Esc** to stop the wheels during a test.

Connecting interrupts the running program and soft-resets the MicroPython interpreter. The diagnostics run in RAM and leave the board’s files and firmware in place. Power-cycle the Alvik to restart its normal startup program.

## License

Alvik Debug is released under the [MIT License](LICENSE). The bundled [VL53L0X driver](app/board/vl53l0x.py) retains its original MIT copyright and license notice.
