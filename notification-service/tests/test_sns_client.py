import pytest
from unittest.mock import MagicMock
import sns_client


def test_missing_aws_configuration(monkeypatch):
    monkeypatch.delenv("AWS_REGION", raising=False)
    monkeypatch.delenv("SNS_TOPIC_ARN", raising=False)

    with pytest.raises(KeyError):
        sns_client.publish_notification("Test message")


@pytest.mark.parametrize("subscriptions", [
    [],
    [{"Protocol": "email", "SubscriptionArn": "PendingConfirmation"}],
])
def test_no_confirmed_email_subscription(monkeypatch, subscriptions):
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv(
        "SNS_TOPIC_ARN",
        "arn:aws:sns:us-east-1:123456789012:test-topic"
    )

    client = MagicMock()
    paginator = client.get_paginator.return_value
    paginator.paginate.return_value = [
        {"Subscriptions": subscriptions}
    ]

    monkeypatch.setattr(
        sns_client.boto3, "client", lambda *args, **kwargs: client
    )

    with pytest.raises(
        RuntimeError, match="No confirmed SNS email subscription"
    ):
        sns_client.publish_notification("Test message")

    client.publish.assert_not_called()
