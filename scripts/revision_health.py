"""Check an Azure Container Apps revision response using only local JSON."""

import argparse
import json
import sys


def candidate_is_ready(revision: dict, name: str, image: str, expected_traffic: int) -> bool:
    if not isinstance(revision, dict) or revision.get("name") != name:
        return False
    properties = revision.get("properties")
    if not isinstance(properties, dict):
        return False
    replicas = properties.get("replicas")
    traffic = properties.get("trafficWeight")
    if (
        properties.get("active") is not True
        or properties.get("provisioningState") != "Provisioned"
        or properties.get("runningState") != "Running"
        or properties.get("healthState") != "Healthy"
        or type(replicas) is not int
        or replicas < 1
        or type(traffic) is not int
        or traffic != expected_traffic
    ):
        return False
    template = properties.get("template") or {}
    if not isinstance(template, dict) or not isinstance(template.get("containers"), list):
        return False
    return any(
        isinstance(container, dict)
        and container.get("name") == "policy-assistant"
        and container.get("image") == image
        and any(
            isinstance(probe, dict)
            and probe.get("type") == "Readiness"
            and isinstance(probe.get("httpGet"), dict)
            and probe["httpGet"].get("path") == "/readyz"
            and probe["httpGet"].get("port") == 8080
            for probe in (container.get("probes") or [])
        )
        for container in template["containers"]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("image")
    parser.add_argument("traffic_weight", type=int, choices=(0, 100))
    args = parser.parse_args()
    try:
        valid = candidate_is_ready(json.load(sys.stdin), args.revision, args.image, args.traffic_weight)
    except (ValueError, TypeError):
        valid = False
    sys.exit(0 if valid else 1)
