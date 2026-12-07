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

# ACR data-plane role for this OIDC principal must be provisioned separately.
# Exchange the Azure session for a short-lived registry token with a temporary Docker config.
az acr login --name "$REGISTRY_NAME"
image="$server/$repo:git-$GITHUB_SHA"
docker build --pull -t "$image" ./sample-workload
trivy image --scanners vuln --severity HIGH,CRITICAL --exit-code 1 "$image"
docker push "$image"
digest=$(az acr manifest show-metadata --registry "$REGISTRY_NAME" --name "$repo:git-$GITHUB_SHA" --query digest -o tsv)
[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]
write_parameters "$digest"
az deployment group what-if --resource-group "$RESOURCE_GROUP" --template-file "$template" --parameters "@$parameters"

roll_back_on_error() {
  local status=$?
  trap - ERR
  if [[ -n "$stable" ]]; then
    az containerapp ingress traffic set -g "$RESOURCE_GROUP" -n "$app" --revision-weight "$stable=100" || true
  fi
  exit "$status"
}
trap roll_back_on_error ERR
az deployment group create --name "cloudbridge-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT" \
  --resource-group "$RESOURCE_GROUP" --template-file "$template" --parameters "@$parameters"

candidate="$app--$suffix"
healthy=''
for attempt in {1..20}; do
  if revision=$(az containerapp revision show -g "$RESOURCE_GROUP" -n "$app" --revision "$candidate" -o json) &&
     [[ "$(jq -r '.properties.healthState' <<< "$revision")" == 'Healthy' ]]; then
    host=$(jq -r '.properties.fqdn // empty' <<< "$revision")
    if [[ -n "$host" ]] && curl --fail --silent --show-error --max-time 8 "https://$host/readyz"; then
      healthy=true
      break
    fi
  fi
  sleep 12
done
test "$healthy" = true
az containerapp ingress traffic set -g "$RESOURCE_GROUP" -n "$app" --revision-weight "$candidate=100"
trap - ERR
