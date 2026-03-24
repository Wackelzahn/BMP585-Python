# Node-RED function node – read Bosch BMP585 barometer over I²C
# Corrected register addresses from official Bosch bmp5_defs.h
# Address 0x46 (SDO pulled high to VDDIO)
# Returns msg.payload = { pressure_hPa: float, temperature_c: float, altitude_m: float }

import smbus
import time
import struct

ADDR = 0x47           # BMP5_I2C_ADDR_PRIM (SDO high)
BUS_ID = 1            # /dev/i2c-1

# ========== CORRECT BMP585 REGISTER ADDRESSES from bmp5_defs.h ==========

# Chip/revision ID
REG_CHIP_ID         = 0x01   # BMP5_REG_CHIP_ID
REG_REV_ID          = 0x02   # BMP5_REG_REV_ID

# Status registers
REG_CHIP_STATUS     = 0x11   # BMP5_REG_CHIP_STATUS
REG_DRIVE_CONFIG    = 0x13   # BMP5_REG_DRIVE_CONFIG
REG_INT_CONFIG      = 0x14   # BMP5_REG_INT_CONFIG
REG_INT_SOURCE      = 0x15   # BMP5_REG_INT_SOURCE
REG_FIFO_CONFIG     = 0x16   # BMP5_REG_FIFO_CONFIG
REG_FIFO_COUNT      = 0x17   # BMP5_REG_FIFO_COUNT
REG_FIFO_SEL        = 0x18   # BMP5_REG_FIFO_SEL

# Temperature data (3 bytes: XLSB, LSB, MSB)
REG_TEMP_DATA_XLSB  = 0x1D   # BMP5_REG_TEMP_DATA_XLSB
REG_TEMP_DATA_LSB   = 0x1E   # BMP5_REG_TEMP_DATA_LSB
REG_TEMP_DATA_MSB   = 0x1F   # BMP5_REG_TEMP_DATA_MSB

# Pressure data (3 bytes: XLSB, LSB, MSB)
REG_PRESS_DATA_XLSB = 0x20   # BMP5_REG_PRESS_DATA_XLSB
REG_PRESS_DATA_LSB  = 0x21   # BMP5_REG_PRESS_DATA_LSB
REG_PRESS_DATA_MSB  = 0x22   # BMP5_REG_PRESS_DATA_MSB

# Interrupt/status
REG_INT_STATUS      = 0x27   # BMP5_REG_INT_STATUS
REG_STATUS          = 0x28   # BMP5_REG_STATUS
REG_FIFO_DATA       = 0x29   # BMP5_REG_FIFO_DATA

# NVM registers
REG_NVM_ADDR        = 0x2B   # BMP5_REG_NVM_ADDR
REG_NVM_DATA_LSB    = 0x2C   # BMP5_REG_NVM_DATA_LSB
REG_NVM_DATA_MSB    = 0x2D   # BMP5_REG_NVM_DATA_MSB

# DSP/OSR/ODR configuration
REG_DSP_CONFIG      = 0x30   # BMP5_REG_DSP_CONFIG
REG_DSP_IIR         = 0x31   # BMP5_REG_DSP_IIR
REG_OOR_THR_P_LSB   = 0x32   # BMP5_REG_OOR_THR_P_LSB
REG_OOR_THR_P_MSB   = 0x33   # BMP5_REG_OOR_THR_P_MSB
REG_OOR_RANGE       = 0x34   # BMP5_REG_OOR_RANGE
REG_OOR_CONFIG      = 0x35   # BMP5_REG_OOR_CONFIG
REG_OSR_CONFIG      = 0x36   # BMP5_REG_OSR_CONFIG
REG_ODR_CONFIG      = 0x37   # BMP5_REG_ODR_CONFIG
REG_OSR_EFF         = 0x38   # BMP5_REG_OSR_EFF

# Command register
REG_CMD             = 0x7E   # BMP5_REG_CMD

# Constants from header
CHIP_ID_PRIM        = 0x50   # BMP5_CHIP_ID_PRIM
CHIP_ID_SEC         = 0x51   # BMP5_CHIP_ID_SEC
SOFT_RESET_CMD      = 0xB6   # BMP5_SOFT_RESET_CMD

# Bit masks from header
OSR_TEMP_MSK        = 0x07   # BMP5_TEMP_OS_MSK
OSR_PRESS_MSK       = 0x38   # BMP5_PRESS_OS_MSK
OSR_PRESS_POS       = 3      # BMP5_PRESS_OS_POS
PRESS_EN_MSK        = 0x40   # BMP5_PRESS_EN_MSK
PRESS_EN_POS        = 6      # BMP5_PRESS_EN_POS
ODR_MSK             = 0x7C   # BMP5_ODR_MSK
ODR_POS             = 2      # BMP5_ODR_POS
POWERMODE_MSK       = 0x03   # BMP5_POWERMODE_MSK
DEEP_DISABLE_MSK    = 0x80   # BMP5_DEEP_DISABLE_MSK
DEEP_DISABLE_POS    = 7      # BMP5_DEEP_DISABLE_POS

bus = smbus.SMBus(BUS_ID)

def bmp585_init():
    """Initialize BMP585: soft reset, verify chip ID, configure for continuous mode"""
    
    # Soft reset
    bus.write_byte_data(ADDR, REG_CMD, SOFT_RESET_CMD)
    time.sleep(0.003)  # 2ms + margin
    
    # Verify chip ID
    chip_id = bus.read_byte_data(ADDR, REG_CHIP_ID)
    if chip_id not in (CHIP_ID_PRIM, CHIP_ID_SEC):
        return False, f"Wrong chip ID: 0x{chip_id:02X} (expected 0x{CHIP_ID_PRIM:02X} or 0x{CHIP_ID_SEC:02X})"
    
    # Wait for power-on reset / soft reset complete
    for _ in range(10):
        status = bus.read_byte_data(ADDR, REG_INT_STATUS)
        if status & 0x10:  # POR_SOFTRESET_COMPLETE
            break
        time.sleep(0.001)
    
    # Configure OSR: temperature 2x, pressure 8x
    # REG_OSR_CONFIG: [press_en:1][press_os:3][temp_os:3]
    # 0x4B = 0b01001011 = press_en=1, press_os=3 (8x), temp_os=3 (2x)
    osr_config = 0x4B  # (1 << PRESS_EN_POS) | (3 << OSR_PRESS_POS) | 3
    bus.write_byte_data(ADDR, REG_OSR_CONFIG, osr_config)
    
    # Configure ODR: 10 Hz continuous mode
    # REG_ODR_CONFIG: [deep_dis:1][odr:5][powermode:2]
    # Normal mode = 0x01 in powermode bits
    # 0x5D = 0b01011101 = deep_dis=0, odr=0x17 (10Hz), powermode=0x01 (normal)
    odr_config = 0x5D
    bus.write_byte_data(ADDR, REG_ODR_CONFIG, odr_config)
    
    return True, "OK"

def read_raw_data():
    """Read raw 24-bit temperature and pressure data"""
    
    # Read temperature (XLSB, LSB, MSB at 0x1D-0x1F)
    temp_xlsb = bus.read_byte_data(ADDR, REG_TEMP_DATA_XLSB)
    temp_lsb = bus.read_byte_data(ADDR, REG_TEMP_DATA_LSB)
    temp_msb = bus.read_byte_data(ADDR, REG_TEMP_DATA_MSB)
    temp_raw = (temp_msb << 16) | (temp_lsb << 8) | temp_xlsb
    
    # Sign extend 24-bit to 32-bit
    if temp_raw & 0x800000:
        temp_raw -= 0x1000000
    
    # Read pressure (XLSB, LSB, MSB at 0x20-0x22)
    press_xlsb = bus.read_byte_data(ADDR, REG_PRESS_DATA_XLSB)
    press_lsb = bus.read_byte_data(ADDR, REG_PRESS_DATA_LSB)
    press_msb = bus.read_byte_data(ADDR, REG_PRESS_DATA_MSB)
    press_raw = (press_msb << 16) | (press_lsb << 8) | press_xlsb
    
    # Sign extend 24-bit to 32-bit
    if press_raw & 0x800000:
        press_raw -= 0x1000000
    
    return press_raw, temp_raw

def compensate_data(press_raw, temp_raw):
    """
    Simplified compensation for BMP585
    Based on Bosch recommended scaling factors
    """
    # Temperature: 24-bit signed, 1 LSB = 1/65536 °C
    temp_c = temp_raw / 65536.0
    
    # Pressure: 24-bit signed, 1 LSB = 1/64 Pa = 1/6400 hPa
    # Full compensation requires NVM calibration data
    # This is a simplified linear approximation
    press_pa = press_raw / 64.0
    press_hPa = press_pa / 100.0
    
    # Barometric altitude formula
    # h = 44330 * (1 - (P/P0)^0.1903)
    altitude_m = 44330.0 * (1.0 - pow(press_hPa / 1013.25, 0.1903))
    
    return press_hPa, temp_c, altitude_m

def read_bmp585():
    """Main read function"""
    ok, msg = bmp585_init()
    if not ok:
        return {"error": msg, "chip_id": None}
    
    # Wait for first conversion (at 10Hz ODR, max 100ms)
    time.sleep(0.15)
    
    # Check status
    status = bus.read_byte_data(ADDR, REG_STATUS)
    # Bit 0 = temp_data_ready, Bit 1 = press_data_ready
    
    press_raw, temp_raw = read_raw_data()
    press_hPa, temp_c, altitude_m = compensate_data(press_raw, temp_raw)
    
    # Get effective OSR settings for info
    osr_eff = bus.read_byte_data(ADDR, REG_OSR_EFF)
    osr_t_eff = osr_eff & OSR_TEMP_MSK
    osr_p_eff = (osr_eff & OSR_PRESS_MSK) >> OSR_PRESS_POS
    
    return {
        "pressure_hPa": round(press_hPa, 2),
        "temperature_c": round(temp_c, 2),
        "altitude_m": round(altitude_m, 1),
        "raw_pressure": press_raw,
        "raw_temperature": temp_raw,
        "status": status,
        "osr_temp_eff": osr_t_eff,
        "osr_press_eff": osr_p_eff,
        "chip_id": bus.read_byte_data(ADDR, REG_CHIP_ID)
    }

# Node-RED entry point
msg = {"payload": read_bmp585()}
return msg
