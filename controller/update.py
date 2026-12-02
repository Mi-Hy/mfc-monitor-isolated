import time
from statistics import median
import board
from adafruit_ina219 import INA219, Gain

from lib.influxdb import *
# from lib.denkovi_relay import *
from lib.configuration import *

import RPi.GPIO as GPIO

from lib.ina226 import INA226

CELLS = 8

# INA219 I2C addresses
INA219_ADDRESSES = [
    0x40,
    0x41,
    0x42,
    0x43,
    0x44,
    0x45,
    0x46,
    0x47
]

INA226_ADDRESSES = [
    0x40,
    0x41,
    0x42,
    0x43,
    0x44,
    0x45,
    0x46,
    0x47
]

# -------------------------------------------------------------------------
# I2C initialiseren
# -------------------------------------------------------------------------

i2c = board.I2C()

# -------------------------------------------------------------------------
# Initialize INA-sensors
# -------------------------------------------------------------------------

def initialize_ina_devices(sensor_type, ina_addresses):
    ina_devices = []

    for cell in range(CELLS):
        addr = ina_addresses[cell]
        try:
            if sensor_type == "INA219":
                ina = INA219(i2c, addr=addr)
                ina.gain = Gain.DIV_1_40MV
                ina.shunt_resistance = 0.1

            elif sensor_type == "INA226":
                ina = INA226(
                    address=addr,
                    bus=1,
                    shunt_resistance=0.1,
                    max_expected_current=0.8192
                )

                # # #debug
                # print(ina.diagnostics())
                # raw = ina._read_register(0x01)
                # print(f"Raw shunt register: 0x{raw:04X}")
                # print(f"Raw shunt register: {raw:d}")
                # # print(f"Shunt voltage: {raw * 2.5e-6 * 1000:.3f} mV")

            else:
                raise ValueError(f"Unsupported sensor type: {sensor_type}")

            ina_devices.append(ina)
            print(f"{sensor_type} initialized at 0x{addr:02X}")

        except (OSError, ValueError) as e:
            # Negeer eigen ValueError van unsupported sensor_type
            if "Unsupported sensor type" in str(e):
                raise

            print(
                f"FOUT: Kan {sensor_type} niet bereiken op adres 0x{addr:02X} "
                f"(Cel {cell}). Reden: {e}"
            )
            ina_devices.append(None)  # Behoudt de juiste indexering per cel

    return ina_devices

# -------------------------------------------------------------------------
# Main
# -------------------------------------------------------------------------

if __name__ == "__main__":

    # Get config file
    config = retrieve_yaml_file()

    # Get activity status from config file
    while get_activity_status() == 1:
        time.sleep(1)
        print("[Voltage] ⏳ Waiting for other scripts to complete...")

    # Update config file to indicate voltage test is running
    update_yaml_flag("activity", "voltage", 1)

    voltage_buffer = []
    current_buffer = []

    # Get sensor type from config file
    sensor_type = config.get("fixed_configurations", {}).get("sensor_type", "INA219")

    ina_addresses = INA219_ADDRESSES if sensor_type == "INA219" else INA226_ADDRESSES

    ina_devices = initialize_ina_devices(sensor_type, ina_addresses)

    for i in range(CELLS):
        try:
            voltage_buffer.append(round(ina_devices[i].bus_voltage * 1000, 3))  # Convert V to mV
            current_buffer.append(round(ina_devices[i].current, 6))  # Current in mA for INA219, A for INA226

        except Exception as e:

            voltage_buffer.append(0)
            current_buffer.append(0)

            print(
                f"[Cell {i + 1}] "
                f"{sensor_type} read error: {e}"
            )

    print("CELLS:", CELLS)
    print("voltage_buffer:", voltage_buffer)
    print("current_buffer:", current_buffer)
    print("length:", len(voltage_buffer))


    # Update config file to indicate voltage test is finished
    update_yaml_flag("activity", "voltage", 0)

    exit()


    for i in range(CELLS):


        # -------------------------------------------------------------
        # Select cell using Denkovi relay
        # -------------------------------------------------------------

        time.sleep(0.1)

        # -------------------------------------------------------------
        # Read corresponding INA219
        #
        # Cell 1 -> 0x40
        # Cell 2 -> 0x41
        # ...
        # Cell 8 -> 0x47
        # -------------------------------------------------------------

        try:

            # Voltage in V -> mV
            voltage = ina_devices[i].bus_voltage
            voltage_mv = voltage * 1000

            # Current
            current = ina_devices[i].current

            if sensor_type == "INA219":
                # INA219 library returns mA
                current_ma = current

            elif sensor_type == "INA226":
                # INA226 driver returns A -> mA
                current_ma = current * 1e3 

            voltage_buffer.append(voltage_mv)
            current_buffer.append(current_ma)

        except Exception as e:

            voltage_buffer.append(0)
            current_buffer.append(0)
            print(f"[DEBUG] Buffer lengths -> V: {len(voltage_buffer)}, I: {len(current_buffer)}")

            print(
                f"[Cell {i + 1}] "
                f"{sensor_type} read error: {e}"
            )

        time.sleep(0.05)

    print(voltage_buffer)
    print(current_buffer)

    exit()


        # # -------------------------------------------------------------
        # # Median of the 5 voltage measurements
        # # -------------------------------------------------------------

        # if buffer_voltages:

        #     buffer_voltage_median = median(buffer_voltages)

        #     print(
        #         f"[Cell {i + 1}] "
        #         f"{sensor_type} 0x{ina_addresses[i]:02X} "
        #         f"Buffer Voltage: "
        #         f"{buffer_voltage_median:.1f} mV"
        #     )

        #     voltage_buffer.append(
        #         int(round(buffer_voltage_median))
        #     )

        # else:

        #     print(
        #         f"[Cell {i + 1}] "
        #         f"Could not read {sensor_type} voltage"
        #     )

        #     voltage_buffer.append(0)




# -------------------------------------------------------------------------
# Process voltage data
# -------------------------------------------------------------------------

# device_mode = config.get(
#     "measurement_mode",
#     {}
# ).get(
#     "device_mode",
#     "individual"
# )

print("CELLS:", CELLS)
print("voltage_buffer:", voltage_buffer)
print("length:", len(voltage_buffer))


try:

    # if device_mode == "series":

    #     voltage_data = {}
    #     current_data = {}

    #     previous = 0

    #     for i in range(CELLS):

    #         voltage_data[f"cell_{i}"] = (
    #             voltage_buffer[i] - previous
    #         )

    #         previous = voltage_buffer[i]

    # else:

    voltage_data = {
        f"cell_{i}": voltage_buffer[i]
        for i in range(cells)
    }

    current_data = {
        f"cell_{i}": current_buffer[i]
        for i in range(cells)
    }

except IndexError as e:

    print(f"Voltage buffer index error: {e}")

    voltage_data = {}
    current_data = {}


# -------------------------------------------------------------------------
# Send voltage information
# -------------------------------------------------------------------------


#TODO: Uncomment the following lines to send voltage and current data to InfluxDB
# if voltage_data:

#     send_power_sensors_info(
#         config,
#         "[Power Sensors]",
#         voltage_data,
#         current_data
#     )


update_yaml_flag("activity", "voltage", 0)
