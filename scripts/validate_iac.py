"""Compile Bicep and validate example or release parameter files without Azure."""

import argparse
import json
import re
import subprocess
from pathlib import Path

from backend.app.models import Environment
from backend.app.policy import POLICIES, SIZES
from backend.app.registry import DIGEST, REPOSITORY, TAG

ROOT = Path(__file__).resolve().parents[1] / "infrastructure"
REGISTRY = re.compile(r"[a-z0-9]{5,50}")
APP_NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


def compile_json(bicep: str, command: str, path: Path) -> dict:
    process = subprocess.run(
        [bicep, command, str(path), "--stdout"], check=True, capture_output=True, text=True
    )
    if process.stderr.strip():
        raise ValueError(process.stderr.strip())
    result = json.loads(process.stdout)
    if command == "build-params" and "parametersJson" in result:
        return json.loads(result["parametersJson"])
    return result


def require(predicate: bool, message: str) -> None:
    if not predicate:
        raise ValueError(message)


def validate_parameters(kind: str, document: dict, template: dict) -> None:
    values = {name: item["value"] for name, item in document["parameters"].items()}
    declared = template["parameters"]
    require(values.keys() <= declared.keys(), "Parameter file includes undeclared parameters")
    require(
        all(key in values or "defaultValue" in spec for key, spec in declared.items()),
        "Required parameter is missing",
    )
    for key, value in values.items():
        spec = declared[key]
        expected = {"int": int, "string": str, "object": dict, "bool": bool}[spec["type"]]
        require(type(value) is expected, f"{key} must be of type {spec['type']}")
        require(
            "allowedValues" not in spec or value in spec["allowedValues"], f"{key} is outside allowed values"
        )
        if isinstance(value, (int, str)) and not isinstance(value, bool):
            size = len(value) if isinstance(value, str) else value
            require(
                spec.get("minLength", spec.get("minValue", size))
                <= size
                <= spec.get("maxLength", spec.get("maxValue", size)),
                f"{key} is outside its allowed bounds",
            )
    values = {key: spec.get("defaultValue") for key, spec in declared.items()} | values
    environment = Environment(values["environment"])
    require(bool(REGISTRY.fullmatch(values["registryName"])), "Invalid ACR registry name")
    require(bool(REPOSITORY.fullmatch(values["repository"])), "Invalid OCI repository")
    tags = values["tags"]
    require(
        all(
            isinstance(tags.get(name), str) and tags[name].strip()
            for name in ("classification", "owner", "team", "cost-center")
        ),
        "Required governance tags are missing",
    )
    require(tags["classification"] in {"public", "internal", "restricted"}, "Invalid data classification")
    require(
        tags.get("environment", environment) == environment,
        "Environment tag disagrees with the release target",
    )
    if kind == "foundation":
        require(
            environment == Environment.development
            or (values["privateRegistry"] is True and "/subnets/" in values["infrastructureSubnetId"]),
            "Staging and production require private registry access and a delegated subnet",
        )
        return

    policy = POLICIES[environment]
    require(bool(APP_NAME.fullmatch(values["appName"])), "Invalid Azure application name")
    ref = values["imageReference"]
    digest = DIGEST.fullmatch(ref)
    require(
        bool(digest or (not policy.immutable_image and TAG.fullmatch(ref))),
        "Use a valid image reference and pin staging or production to a SHA-256 digest",
    )
    require(
        policy.min_replicas <= values["minReplicas"] <= values["maxReplicas"] <= policy.max_replicas,
        "Replica counts exceed environment policy",
    )
    cpu = float(values["cpu"])
    require(
        cpu in SIZES and cpu <= policy.max_cpu and values["memory"] == f"{SIZES[cpu]:g}Gi",
        "Unsupported Azure Container Apps Consumption size",
    )
    require(
        values["ingress"] != "external" or tags["classification"] == "public",
        "External ingress requires public classification",
    )
    secret_uri = values.get("keyVaultSecretUri") or ""
    secret_identity = values.get("vaultIdentityId") or ""
    require(
        bool(secret_uri) == bool(secret_identity),
        "Key Vault requires both a secret URI and a separate identity",
    )
    if secret_uri:
        require(
            bool(
                re.fullmatch(
                    r"https://[a-z0-9-]+\.vault\.azure\.net/secrets/[a-zA-Z0-9-]+(?:/[a-f0-9]{32})?",
                    secret_uri,
                )
            ),
            "Key Vault URI must identify an Azure secret",
        )
        require(
            "/userassignedidentities/" in secret_identity.lower()
            and secret_identity.rsplit("/", 1)[-1].casefold() != values["identityName"].casefold(),
            "Use a separate user-assigned identity for Key Vault access",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bicep", default="bicep", help="Path to the standalone, pre-installed Bicep compiler"
    )
    parser.add_argument("--parameters", type=Path, help="Additional ARM JSON parameters to validate")
    parser.add_argument("--template", choices=["application", "foundation"], default="application")
    args = parser.parse_args()
    try:
        templates = {}
        for kind in ("application", "foundation"):
            templates[kind] = compile_json(args.bicep, "build", ROOT / f"{kind}.bicep")
            print(f"Compiled {kind}.bicep")
        for path in sorted((ROOT / "environments").glob("*.bicepparam")):
            kind = path.stem.split(".")[-1]
            validate_parameters(kind, compile_json(args.bicep, "build-params", path), templates[kind])
            print(f"Compiled and checked {path.name}")
        if args.parameters:
            validate_parameters(
                args.template,
                json.loads(args.parameters.read_text(encoding="utf-8")),
                templates[args.template],
            )
            print(f"Checked {args.parameters.name}")
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Offline infrastructure validation failed: {getattr(exc, 'stderr', None) or exc}\n")


if __name__ == "__main__":
    main()
