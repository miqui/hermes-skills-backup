#!/usr/bin/env python3
"""Review-only CDK custom-resource Lambda template for AgentCore Gateway.

Creates one MCP Gateway with one Lambda target, updates both in place, and
deletes them with the stack. Prefer native CDK L1/L2 support when available,
and check every request field against the current service model before use.

Environment variables:
- GATEWAY_NAME, GATEWAY_IAM_ROLE_ARN, TARGET_LAMBDA_ARN
- TOOL_SCHEMA_S3_URI: the Lambda *tool schema* JSON, not an OpenAPI document
- AUTHORIZER_TYPE: AWS_IAM (default) or CUSTOM_JWT
- JWT_DISCOVERY_URL and JWT_ALLOWED_AUDIENCE (comma-separated), for CUSTOM_JWT

The template refuses the service's unauthenticated NONE authorizer.

Set the Lambda timeout above the waits below, for example 15 minutes.
`cfnresponse` is not a general PyPI dependency. Bundle an approved response
helper with the Lambda artifact/layer, or replace it with a reviewed response
implementation before packaging this template.
"""

import logging
import os
import time

import boto3
import cfnresponse

logger = logging.getLogger()
logger.setLevel(logging.INFO)
client = boto3.client("bedrock-agentcore-control")


def handler(event, context):
    request_type = event["RequestType"]
    # Returning the same physical ID on Update tells CloudFormation that the
    # resource was not replaced, so it does not send a Delete for it.
    physical_id = event.get("PhysicalResourceId", f"failed-{context.aws_request_id}")
    try:
        if request_type == "Create":
            result = handle_create()
            physical_id = result["GatewayId"]
        elif request_type == "Update":
            result = handle_update(physical_id)
        elif request_type == "Delete":
            result = handle_delete(physical_id)
        else:
            raise ValueError(f"Unknown RequestType: {request_type}")
        cfnresponse.send(event, context, cfnresponse.SUCCESS, result, physical_id)
    except Exception:
        logger.exception("Custom resource %s failed", request_type)
        cfnresponse.send(event, context, cfnresponse.FAILED, {}, physical_id)


def gateway_settings():
    settings = {
        "name": os.environ["GATEWAY_NAME"],
        "roleArn": os.environ["GATEWAY_IAM_ROLE_ARN"],
        "protocolType": "MCP",
    }
    authorizer = os.environ.get("AUTHORIZER_TYPE", "AWS_IAM")
    if authorizer == "CUSTOM_JWT":
        settings["authorizerConfiguration"] = {
            "customJWTAuthorizer": {
                "discoveryUrl": os.environ["JWT_DISCOVERY_URL"],
                "allowedAudience": os.environ["JWT_ALLOWED_AUDIENCE"].split(","),
            }
        }
    elif authorizer != "AWS_IAM":
        raise ValueError("AUTHORIZER_TYPE must be AWS_IAM or CUSTOM_JWT")
    settings["authorizerType"] = authorizer
    return settings


def target_settings():
    return {
        "name": f"{os.environ['GATEWAY_NAME']}-target",
        "targetConfiguration": {
            "mcp": {
                "lambda": {
                    "lambdaArn": os.environ["TARGET_LAMBDA_ARN"],
                    "toolSchema": {"s3": {"uri": os.environ["TOOL_SCHEMA_S3_URI"]}},
                }
            }
        },
        # The gateway calls the function with its own execution role (roleArn).
        "credentialProviderConfigurations": [{"credentialProviderType": "GATEWAY_IAM_ROLE"}],
    }


def handle_create():
    gateway_id = client.create_gateway(**gateway_settings())["gatewayId"]
    logger.info("Created Gateway: %s", gateway_id)
    try:
        wait_for_gateway_ready(gateway_id)
        target_id = client.create_gateway_target(
            gatewayIdentifier=gateway_id, **target_settings()
        )["targetId"]
        wait_for_target_ready(gateway_id, target_id)
    except Exception:
        # CloudFormation does not know this gateway yet, so clean it up here.
        logger.exception("Gateway setup failed; attempting cleanup: %s", gateway_id)
        try:
            delete_gateway(gateway_id)
        except Exception:
            logger.exception("Cleanup failed; delete gateway %s manually", gateway_id)
        raise
    return {"GatewayId": gateway_id, "TargetId": target_id}


def handle_update(gateway_id):
    client.update_gateway(gatewayIdentifier=gateway_id, **gateway_settings())
    wait_for_gateway_ready(gateway_id)
    target_ids = list_target_ids(gateway_id)
    if len(target_ids) != 1:
        raise RuntimeError(f"Expected one target on {gateway_id}, found {len(target_ids)}")
    client.update_gateway_target(
        gatewayIdentifier=gateway_id, targetId=target_ids[0], **target_settings()
    )
    wait_for_target_ready(gateway_id, target_ids[0])
    return {"GatewayId": gateway_id, "TargetId": target_ids[0]}


def handle_delete(gateway_id):
    if gateway_id.startswith("failed-"):
        return {"Status": "Nothing to delete"}
    delete_gateway(gateway_id)
    return {"Status": "Deleted"}


def list_target_ids(gateway_id):
    pages = client.get_paginator("list_gateway_targets").paginate(gatewayIdentifier=gateway_id)
    return [target["targetId"] for page in pages for target in page["items"]]


def delete_gateway(gateway_id, timeout=300, interval=5):
    """Delete the targets, wait until they are gone, then delete the gateway."""
    try:
        for target_id in list_target_ids(gateway_id):
            try:
                client.delete_gateway_target(gatewayIdentifier=gateway_id, targetId=target_id)
            except client.exceptions.ResourceNotFoundException:
                pass
        deadline = time.monotonic() + timeout
        while list_target_ids(gateway_id):
            if time.monotonic() > deadline:
                raise TimeoutError(f"Targets of {gateway_id} were not deleted within {timeout}s")
            time.sleep(interval)
        client.delete_gateway(gatewayIdentifier=gateway_id)
        logger.info("Deleted Gateway: %s", gateway_id)
    except client.exceptions.ResourceNotFoundException:
        logger.info("Gateway already deleted: %s", gateway_id)


def wait_for_gateway_ready(gateway_id):
    _wait_ready(gateway_id, lambda: client.get_gateway(gatewayIdentifier=gateway_id))


def wait_for_target_ready(gateway_id, target_id):
    _wait_ready(
        target_id,
        lambda: client.get_gateway_target(gatewayIdentifier=gateway_id, targetId=target_id),
    )


def _wait_ready(resource_id, describe, timeout=300, interval=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = describe()
        status = response["status"]
        if status == "READY":
            return
        if status in ("FAILED", "UPDATE_UNSUCCESSFUL", "DELETING"):
            raise RuntimeError(f"{resource_id} is {status}: {response.get('statusReasons', [])}")
        logger.info("%s status: %s", resource_id, status)
        time.sleep(interval)
    raise TimeoutError(f"{resource_id} was not ready within {timeout}s")
