"""Require each fault to be detected by its designated acceptance case."""
import os
from pathlib import Path
import subprocess
import sys


WITNESSES = {
    "binding": "test_E01_03_identity_cannot_bind_two_bodies",
    "cycle": "test_E03_04_ancestor_cycle",
    "ancestors": "test_E03_07_capacity_bypass_through_child",
    "source": "test_E04_02_source_is_protected_from_edits",
    "emergency": "test_E04_05_emergency_lease_is_exclusive",
    "atomicity": "test_E03_10_fault_rolls_back_state_revision_history_receipt_outbox",
    "generation": "test_E08_01_old_generation_checked_before_replay",
    "cascade": "test_E07_03_delete_has_no_cognitive_cascade",
}


def main():
    directory = Path(__file__).resolve().parent
    clean_env = {**os.environ, "ENTITY_PROBE_FAULT": "", "PYTHONDONTWRITEBYTECODE": "1"}
    for fault, witness in WITNESSES.items():
        name = f"test_entity_reference.EntityCases.{witness}"
        command = [sys.executable, "-m", "unittest", name]
        subprocess.run(command, cwd=directory, env=clean_env, check=True, capture_output=True)
        result = subprocess.run(command, cwd=directory, env={**clean_env, "ENTITY_PROBE_FAULT": fault},
                                capture_output=True, text=True)
        if result.returncode != 1 or f"FAIL: {witness}" not in result.stderr:
            raise RuntimeError(f"{fault}: expected witness assertion failure\n{result.stderr}")
        print(f"DETECTED {fault}: {witness}")
    print(f"{len(WITNESSES)} injected faults detected")


if __name__ == "__main__":
    main()
