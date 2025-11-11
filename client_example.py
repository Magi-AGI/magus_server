import json
import sys
import requests


def main(base_url: str = "http://localhost:8080") -> None:
    payload = {
        "agentId": "npc-42",
        "timestamp": 123456.0,
        "goals": [
            {"name": "explore", "priority": 0.8, "weight": 0.5},
            {"name": "survive", "priority": 0.9, "weight": 0.5},
        ],
        "modulators": [{"name": "arousal", "value": 0.3}],
        "candidates": [
            {"name": "move_to_cube", "expectedUtility": 0.62},
            {"name": "examine_cube", "expectedUtility": 0.74},
            {"name": "pick_up_cube", "expectedUtility": 0.68},
        ],
    }

    r = requests.post(f"{base_url}/api/v1/decision", json=payload, timeout=20)
    r.raise_for_status()
    print(json.dumps(r.json(), indent=2))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080")

