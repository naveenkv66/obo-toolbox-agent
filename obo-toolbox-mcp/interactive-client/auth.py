from azure.identity import AzureCliCredential, InteractiveBrowserCredential, get_bearer_token_provider


def create_token_provider(auth_mode: str, tenant_id: str, client_id: str | None, scope: str):
    if auth_mode == "azure-cli":
        credential = AzureCliCredential(tenant_id=tenant_id) if tenant_id else AzureCliCredential()
    elif auth_mode == "interactive":
        if not tenant_id or not client_id:
            raise RuntimeError("Interactive authentication requires TENANT_ID and CLIENT_APP_ID")
        credential = InteractiveBrowserCredential(
            tenant_id=tenant_id,
            client_id=client_id,
        )
    else:
        raise RuntimeError("Supported --auth values are azure-cli and interactive")

    return credential, get_bearer_token_provider(credential, scope)
