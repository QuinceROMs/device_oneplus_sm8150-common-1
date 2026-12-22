# SPDX-License-Identifier: Apache-2.0

import json
import sys

# The GMU owns rail and clock gating. The scheduler requires CAP_SYS_ADMIN
# for changes to sched_energy_aware, which the power HAL does not have.
unsupported = {"GPUForceClkOn", "GPUForceRailOn", "EnergyAware"}

with open(sys.argv[1], encoding="utf-8") as source:
    config = json.load(source)

config["Nodes"] = [node for node in config["Nodes"] if node["Name"] not in unsupported]
config["Actions"] = [action for action in config["Actions"] if action["Node"] not in unsupported]
json.dump(config, sys.stdout, indent=2)
print()
