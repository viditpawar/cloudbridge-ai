#!/usr/bin/env bash
# Invoked only by the authorized Azure workflow. Expects a provisioned foundation.
set -Eeuo pipefail
[[ "${GITHUB_ACTIONS:-}" == 'true' ]]
[[ "${RELEASE_AUTHORIZATION:-}" == 'AUTHORIZED-AZURE-DEPLOYMENT' ]]
case "${TARGET_ENVIRONMENT:?}" in development|staging|production) ;; *) exit 2 ;; esac
case "${OPERATION:?}" in what-if|release) ;; *) exit 2 ;; esac
[[ "${AUTHORIZED_ENVIRONMENT:-}" == "$TARGET_ENVIRONMENT" ]]
: "${RESOURCE_GROUP:?}" "${REGISTRY_NAME:?}" "${IDENTITY_NAME:?}" "${MANAGED_ENVIRONMENT:?}"
: "${GITHUB_SHA:?}" "${GITHUB_RUN_ID:?}" "${GITHUB_RUN_ATTEMPT:?}"
workdir=$(mktemp -d)
export DOCKER_CONFIG="$workdir/docker"
mkdir "$DOCKER_CONFIG"
trap 'rm -rf -- "$workdir"' EXIT

template="$workdir/application.json"
parameters="$workdir/parameters.json"
base="$workdir/base.json"
bicep build infrastructure/application.bicep --outfile "$template"
bicep build-params "infrastructure/environments/$TARGET_ENVIRONMENT.application.bicepparam" --outfile "$base"
app=$(jq -er '.parameters.appName.value' "$base")
repo=$(jq -er '.parameters.repository.value' "$base")
server=$(az acr show --name "$REGISTRY_NAME" --resource-group "$RESOURCE_GROUP" --query loginServer -o tsv)
[[ "$server" =~ ^[a-z0-9]+\.azurecr\.io$ ]]
suffix="r${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
stable=''
app_list=$(az containerapp list -g "$RESOURCE_GROUP" --query "[?name=='$app'].name" -o tsv)
if [[ "$app_list" == "$app" ]]; then
  current=$(az containerapp show -g "$RESOURCE_GROUP" -n "$app" -o json)
  stable=$(jq -er '
    .properties as $app |
    [$app.configuration.ingress.traffic[]? | select(.weight > 0)] |
    select(length == 1) | .[0] | select(.weight == 100) |
    .revisionName // (select(.latestRevision == true) | $app.latestRevisionName)
  ' <<< "$current") || { echo 'Release requires one unambiguous stable revision at 100% traffic.' >&2; exit 1; }
  [[ "$(az containerapp revision show -g "$RESOURCE_GROUP" -n "$app" --revision "$stable" --query properties.healthState -o tsv)" == 'Healthy' ]]
fi

write_parameters() {
  jq --arg registry "$REGISTRY_NAME" --arg identity "$IDENTITY_NAME" --arg managed "$MANAGED_ENVIRONMENT" \
    --arg ref "$1" --arg suffix "$suffix" --arg stable "$stable" \
    '.parameters.registryName.value=$registry | .parameters.identityName.value=$identity |
     .parameters.managedEnvironmentName.value=$managed | .parameters.imageReference.value=$ref |
     .parameters.revisionSuffix.value=$suffix | .parameters.stableRevision.value=$stable' "$base" > "$parameters"
  python3 -m scripts.validate_iac --parameters "$parameters"
}

if [[ "$OPERATION" == 'what-if' ]]; then
  write_parameters "$(jq -er '.parameters.imageReference.value' "$base")"
  az deployment group what-if --resource-group "$RESOURCE_GROUP" --template-file "$template" --parameters "@$parameters"
  exit 0
fi

jq -e '.parameters.minReplicas.value >= 1 and .parameters.ingress.value != "disabled"' "$base" >/dev/null || {
  echo 'A release requires at least one candidate replica and an enabled app ingress for traffic promotion.' >&2
  exit 1
}
if [[ -n "$stable" ]]; then
  expected_ingress=$(jq -r '.parameters.ingress.value == "external"' "$base")
  jq -e --argjson external "$expected_ingress" '
    .properties.configuration |
    .activeRevisionsMode == "Multiple" and .ingress.external == $external
  ' <<< "$current" >/dev/null || {
    echo 'Review shared ingress and revision-mode changes separately before releasing a candidate.' >&2
    exit 1
  }
fi

# ACR data-plane role for this OIDC principal must be provisioned separately.
# Exchange the Azure session for a short-lived registry token with a temporary Docker config.
az acr login --name "$REGISTRY_NAME"
tag="git-$GITHUB_SHA-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
image="$server/$repo:$tag"
docker build --pull -t "$image" ./sample-workload
trivy image --scanners vuln --severity HIGH,CRITICAL --exit-code 1 "$image"
docker push "$image"
digest=$(az acr manifest show-metadata --registry "$REGISTRY_NAME" --name "$repo:$tag" --query digest -o tsv)
[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]
write_parameters "$digest"
az deployment group what-if --resource-group "$RESOURCE_GROUP" --template-file "$template" --parameters "@$parameters"

roll_back_on_error() {
  local status=$?
  trap - ERR
  if [[ -n "$stable" ]]; then
    if ! az containerapp ingress traffic set -g "$RESOURCE_GROUP" -n "$app" --revision-weight "$stable=100"; then
      echo "Traffic rollback failed. An operator must inspect the app and restore $stable." >&2
    fi
  else
    echo 'There is no previous revision to restore for this first release.' >&2
  fi
  exit "$status"
}
trap roll_back_on_error ERR
az deployment group create --name "cloudbridge-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT" \
  --resource-group "$RESOURCE_GROUP" --template-file "$template" --parameters "@$parameters"

candidate="$app--$suffix"
candidate_image="$server/$repo@$digest"

# Container Apps executes the readiness probe from the workload runtime. The CI runner never curls
# an application-internal hostname, which is reachable only from the same Container Apps environment.
wait_for_candidate() {
  local traffic="$1"
  local revision
  local attempt
  for ((attempt = 0; attempt < 20; attempt++)); do
    if revision=$(az containerapp revision show -g "$RESOURCE_GROUP" -n "$app" --revision "$candidate" -o json) &&
       python3 -m scripts.revision_health "$candidate" "$candidate_image" "$traffic" <<< "$revision"; then
      return 0
    fi
    sleep 12
  done
  echo "Candidate $candidate did not reach the expected Azure probe, image, and traffic state ($traffic%)." >&2
  return 1
}
expected_traffic=100
if [[ -n "$stable" ]]; then expected_traffic=0; fi
wait_for_candidate "$expected_traffic"
az containerapp ingress traffic set -g "$RESOURCE_GROUP" -n "$app" --revision-weight "$candidate=100"
wait_for_candidate 100
trap - ERR
