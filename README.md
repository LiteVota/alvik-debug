# Alvik Debug

**Monitor and test an Arduino Alvik over USB or Wi-Fi.**

Alvik Debug is a Windows desktop app for checking a physical Arduino Alvik. The dashboard shows live battery, distance, motion, touch, wheel speed and odometry readings. You can also test the wheels, onboard RGB LEDs and servo outputs, and see live readings from one or two optional Grove VL53L0X distance sensors in **Accessories**.

![Alvik Debug dashboard showing live distance, motion, and wheel readings](docs/images/alvik-debug.png)

Alvik Debug connected over USB during a wheel test. The dashboard shows live distance readings, motion plots, and measured wheel speeds.

## Requirements

- Windows with Python 3.10 or later and Tcl/Tk. The app uses the Python standard library.
- An Arduino Alvik with MicroPython firmware and the Arduino Alvik library installed on the board.
- A USB data cable for USB sessions and initial Wi-Fi setup.

## Start a session

1. Clone the repository or choose **Code > Download ZIP** on GitHub and extract the entire ZIP into one folder. Keep `Run-Alvik-Debug.cmd` beside the `app` folder.
2. Turn on the Alvik, connect it via USB and close Arduino Lab or any other serial monitor. Keep attached servo horns clear because the Alvik library centers both servo outputs during initialization.
3. Double-click `Run-Alvik-Debug.cmd`. The app automatically selects a single detected Arduino Nano ESP32. If needed, select or enter its COM port.
4. Choose **Connect USB** for a wired session, or **Wi-Fi…** to set up a wireless session.

Lift both wheels before enabling wheel tests. The wheels respond immediately, and each test run stops after 10 seconds by default. Select **Stop** or press **Esc** to stop the wheels during a test.

Connecting interrupts the running program and soft-resets the MicroPython interpreter. The diagnostics run in RAM and leave the board’s files and firmware in place. Power-cycle the Alvik to restart its normal startup program.

## Use Wi-Fi

1. Connect the PC to a private 2.4 GHz Wi-Fi network that the Alvik can join. You can also turn on **Settings → Network & internet → Mobile hotspot** in Windows, share over Wi-Fi and select the 2.4 GHz band. [Windows Mobile Hotspot](https://support.microsoft.com/en-gb/windows/experience/connectivity-networking/use-your-windows-device-as-a-mobile-hotspot) · [Arduino Nano ESP32 Wi-Fi specifications](https://docs.arduino.cc/tutorials/nano-esp32/cheat-sheet/#wi-fi)
2. With the Alvik still attached by USB, choose **Wi-Fi…**, enter the network name and password, and select **Connect Wi-Fi**. Select **Remember on this PC** to save the profile after a successful connection. Windows protects it under your user account. To delete the saved profile, disconnect, open **Wi-Fi…**, and select **Forget saved Wi-Fi**.
3. Wait until the status shows **Connected · Wi-Fi** and the Alvik’s IP address. Leave the Alvik switched on with a charged battery, unplug USB, and continue reading the dashboard or using the controls.

The PC connects directly to the Alvik on TCP port 19727. Your network must allow the PC to reach devices on that network. Commands and readings are authenticated using a fresh key sent over USB. The diagnostic traffic itself is readable to someone who can observe the network, so use a private network or hotspot.

The wheel test stops if the Alvik stops receiving connection checks for about 1.2 seconds. For a new session after disconnecting, losing Wi-Fi or restarting the Alvik, attach USB and choose **Wi-Fi…** again.

## Read external ToF sensors

- **One sensor**. With the Alvik switched off, connect one Grove VL53L0X to the rear Grove I²C port. In **Accessories**, enable **Read Grove VL53L0X sensors**. Its distance appears as **Sensor 1 (mm)**.
- **Two sensors**. Both Grove VL53L0X modules default to address `0x29`. With the Alvik switched off, connect a TCA9548A I²C multiplexer at address `0x70` to the rear Grove I²C port. Connect the first sensor to multiplexer channel **0** and the second sensor to channel **1**. The Seeed Grove 8-Channel I²C Hub is one option. After connecting in the app, select **Use TCA9548A channels 0 and 1**, then enable reading. Both sensor rows show their own readings or errors. [Seeed address table](https://wiki.seeedstudio.com/I2C_And_I2C_Address_of_Seeed_Product/) · [Seeed Grove multiplexer wiring guide](https://www.seeedstudio.com/blog/2021/03/15/how-to-connect-multiple-i2c-sensors-with-the-tca9548a-i2c-multiplexer/)

To check the two readings, move a target in front of one sensor at a time and watch its corresponding row. If a sensor reports a read error, select **Details**. After checking the wiring with power off, reconnect and enable the readings again.

## License

Alvik Debug is released under the [MIT License](LICENSE). The bundled [VL53L0X driver](app/board/vl53l0x.py) retains its original MIT copyright and license notice.
