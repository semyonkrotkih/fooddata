# DEPLOY SCRIPT #

1. Run tge following PowerShell script to set environment variables:

.\.env.ps1

2. Run deploy script to build and deploy a new image:

python azuredeploycontainer.py

The script finds the highest vN tag of the fooddata image in Azure Container Registry, builds and pushes the next one (v1 -> v2), creates the container app revision fooddata-api--vN that runs it, and waits until that revision is healthy. Existing tags are not overwritten.

3. Verify the revision. The newest one should be active and have the new image tag:

az containerapp revision list -n fooddata-api -g $env:RESOURCE_GROUP --query "[].{Name:name,Active:properties.active,Health:properties.healthState,Image:properties.template.containers[0].image}" -o table

4. To roll back, create a revision from an earlier image, for example v1:

az containerapp update -n fooddata-api -g $env:RESOURCE_GROUP --image acr970f767e.azurecr.io/fooddata:v1 --revision-suffix "rollback-$(Get-Date -Format 'yyyyMMddHHmmss')"
