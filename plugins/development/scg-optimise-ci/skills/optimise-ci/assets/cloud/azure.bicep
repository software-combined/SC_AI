// Machines for CI on Azure, all in one resource group. Each container starts for one part of a run and is then deleted.
// az group create -n ci -l australiaeast
// az deployment group create -g ci -n ci --template-file azure.bicep --parameters subject=repo:ORG/REPO:pull_request
@description('How GitHub names your pull requests, such as repo:ORG/REPO:pull_request')
param subject string
@description('Raise it when you build a new image')
param imageTag string = '1'
param processors int = 4
@description('GB for the tests')
param memory int = 8
@description('The value of the tag Project, which shows the cost on the bill')
param project string = 'ci'
param location string = resourceGroup().location

var name = 'ci${uniqueString(resourceGroup().id)}'
var tags = { Project: project }
var roles = {
  fetchImages: '7f951dda-4ed3-4680-a7ca-43fe172d538d' // AcrPull
  runContainers: '5d977122-f97e-4b4d-a52f-6b43003ddb4d' // Azure Container Instances Contributor Role
  useIdentity: 'f1a07417-d97a-45cb-824c-7a7467783830' // Managed Identity Operator
  useStore: 'ba92f5b4-2d11-453d-a403-e96b0029c9fe' // Storage Blob Data Contributor
}

// The code and the results of each run, for one week
resource store 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: name
  location: location
  tags: tags
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: { allowBlobPublicAccess: false, allowSharedKeyAccess: false, minimumTlsVersion: 'TLS1_2' }

  resource blobs 'blobServices' = {
    name: 'default'
    resource container 'containers' = { name: 'runs' }
  }
  resource week 'managementPolicies' = {
    name: 'default'
    properties: {
      policy: {
        rules: [
          {
            name: 'week'
            type: 'Lifecycle'
            definition: {
              filters: { blobTypes: ['blockBlob'] }
              actions: { baseBlob: { delete: { daysAfterModificationGreaterThan: 7 } } }
            }
          }
        ]
      }
    }
  }
}

resource images 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: name
  location: location
  tags: tags
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
}

// Fetches the image. The tests can use this identity too, but it can do nothing else
resource puller 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'ci-images'
  location: location
  tags: tags
}

// GitHub signs in as this identity with a token that lasts minutes
resource github 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'ci-github'
  location: location
  tags: tags

  resource pullRequests 'federatedIdentityCredentials' = {
    name: 'pull-requests'
    properties: {
      issuer: 'https://token.actions.githubusercontent.com'
      subject: subject
      audiences: ['api://AzureADTokenExchange']
    }
  }
}

resource fetchImages 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(images.id, puller.id, roles.fetchImages)
  scope: images
  properties: {
    principalId: puller.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.fetchImages)
  }
}
resource runContainers 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(resourceGroup().id, github.id, roles.runContainers)
  properties: {
    principalId: github.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.runContainers)
  }
}
resource useStore 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(store.id, github.id, roles.useStore)
  scope: store
  properties: {
    principalId: github.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.useStore)
  }
}
resource useIdentity 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(puller.id, github.id, roles.useIdentity)
  scope: puller
  properties: {
    principalId: github.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.useIdentity)
  }
}

// ci_cloud.py reads the first five. The workflow needs the last three
output store string = store.name
output image string = '${images.properties.loginServer}/ci:${imageTag}'
output puller string = puller.id
output processors int = processors
output memory int = memory
output clientId string = github.properties.clientId
output tenantId string = tenant().tenantId
output subscriptionId string = subscription().subscriptionId
