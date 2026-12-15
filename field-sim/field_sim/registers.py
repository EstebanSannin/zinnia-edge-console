"""Modbus register map of the pump station.

The console service carries its own copy of this map, as a real client would
for a third-party device. Keep the two in sync.
"""

# Coils (read/write)
COIL_RUN = 0  # 1 = pump running
COIL_SURGE = 1  # write 1 to inject a pressure surge; clears itself

# Input registers (read-only, unsigned 16-bit, scaled)
REG_PRESSURE = 0  # bar x 100
REG_FLOW = 1  # m3/h x 10
REG_MOTOR_TEMP = 2  # degC x 10

PRESSURE_SCALE = 100
FLOW_SCALE = 10
MOTOR_TEMP_SCALE = 10
