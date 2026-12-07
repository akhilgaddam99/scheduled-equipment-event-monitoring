
# Configured machines
MACHINES = [
    "ETCH-001",
    "ETCH-002"
]

# Event generation interval (seconds)
GENERATION_INTERVAL = 3

# Maximum records in one CSV snapshot
MAX_SNAPSHOT_ROWS = 500

# Possible machine event codes
EVENT_CODES = [
    "TEMP_HIGH",
    "MOTOR_FAILURE",
    "PRESSURE_LOW",
    "TEMP_NORMAL",
    "VIBRATION_HIGH",
    "POWER_FAILURE"
]

# Event generation probabilities
EVENT_DISTRIBUTION = [
    0.20,  # TEMP_HIGH
    0.10,  # MOTOR_FAILURE
    0.15,  # PRESSURE_LOW
    0.30,  # TEMP_NORMAL
    0.15,  # VIBRATION_HIGH
    0.10   # POWER_FAILURE
]
