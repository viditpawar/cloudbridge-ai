import pytest

from backend.app.adapters import default_request
from backend.app.exports import deployment_parameters
from scripts.validate_iac import validate_parameters


@pytest.fixture
def application():
    parameters = deployment_parameters(default_request())
    types = {str: "string", int: "int", dict: "object"}
    declared = {name: {"type": types[type(item["value"])]} for name, item in parameters["parameters"].items()}
    declared.update(
        {
            "keyVaultSecretUri": {"type": "string", "defaultValue": ""},
            "vaultIdentityId": {"type": "string", "defaultValue": ""},
        }
    )
    return parameters, {"parameters": declared}


def test_valid_release_parameters(application):
    validate_parameters("application", *application)


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("imageReference", "sha256:malformed", "image reference"),
        ("ingress", "external", "External ingress"),
        ("maxReplicas", 7, "Replica counts"),
        ("memory", "8Gi", "Consumption size"),
        ("tags", {"classification": "public"}, "governance tags"),
    ],
)
def test_invalid_release_parameters(application, key, value, message):
    parameters, template = application
    parameters["parameters"][key]["value"] = value
    with pytest.raises(ValueError, match=message):
        validate_parameters("application", parameters, template)


def test_optional_vault_requires_distinct_identity(application):
    document, template = application
    parameters = document["parameters"]
    parameters["keyVaultSecretUri"] = {"value": "https://demo-vault.vault.azure.net/secrets/policy-setting"}
    with pytest.raises(ValueError, match="both a secret URI and a separate identity"):
        validate_parameters("application", document, template)
    base = "/subscriptions/example/resourceGroups/example/providers/Microsoft.ManagedIdentity/userAssignedIdentities/"
    parameters["vaultIdentityId"] = {"value": base + "id-policy-dev"}
    with pytest.raises(ValueError, match="separate user-assigned identity"):
        validate_parameters("application", document, template)
    parameters["vaultIdentityId"] = {"value": base + "id-workload-runtime"}
    validate_parameters("application", document, template)
