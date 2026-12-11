# import RPi.GPIO as GPIO

# # GPIO configuratie
# GPIO.setmode(GPIO.BCM)
# GPIO.setwarnings(False)

# # GPIO4
# def gpio4_high():
#     GPIO.setup(4, GPIO.OUT)
#     GPIO.output(4, GPIO.HIGH)

# def gpio4_low():
#     GPIO.setup(4, GPIO.OUT)
#     GPIO.output(4, GPIO.LOW)


import subprocess

# GPIO5
def gpio5_high():
    subprocess.run(
        [ "pinctrl", "set", "5", "op", "dh"],
        check=True
    )

def gpio5_low():
    subprocess.run(
        ["pinctrl", "set", "5", "op", "dl"],
        check=True
    )

# GPIO6
def gpio6_high():
    subprocess.run(
        [ "pinctrl", "set", "6", "op", "dh"],
        check=True
    )

def gpio6_low():
    subprocess.run(
        ["pinctrl", "set", "6", "op", "dl"],
        check=True
    )