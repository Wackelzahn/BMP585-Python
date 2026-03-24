# Node-RED function node – read TI TMP119 over I²C
# Returns  msg.payload = { temp_c: float, temp_f: float }

import smbus
ADDR   = 0x49          # TMP119 address (AD0 tied to VDD)
TEMP_REG = 0x00        # Temperature result register address
BUS_ID   = 1           # /dev/i2c-1  (Pi GPIO I²C bus)

bus = smbus.SMBus(BUS_ID)

def read_tmp119():
    # read two bytes (MSB first)
    msb, lsb = bus.read_i2c_block_data(ADDR, TEMP_REG, 2)
    raw = (msb << 8) | lsb
    # TMP119: 13-bit resolution, bit 15 = sign
    # Shift right by 3 to get 13-bit value
    raw = raw >> 3
    # 13-bit two's complement
    if raw & 0x1000:          # bit 12 set = negative
        raw -= 8192           # 2^13
    temp_c = raw * 0.0625     # 1 LSB = 0.0625 °C
    temp_f = temp_c * 9.0/5.0 + 32.0
    return {"temp_c": round(temp_c, 2),
            "temp_f": round(temp_f, 2)}


# Node-RED entry point
msg = {"payload": read_tmp119()}
return msg
