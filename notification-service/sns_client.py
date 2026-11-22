import os
import boto3


def publish_notification(message):
    region = os.environ["AWS_REGION"]
    topic_arn = os.environ["SNS_TOPIC_ARN"]

    sns = boto3.client("sns", region_name=region)

    # Require at least one confirmed email subscriber.
    paginator = sns.get_paginator("list_subscriptions_by_topic")
    confirmed_email = False

    for page in paginator.paginate(TopicArn=topic_arn):
        for subscription in page.get("Subscriptions", []):
            if (subscription.get("Protocol") == "email"
                    and subscription.get("SubscriptionArn") not in
                    (None, "PendingConfirmation", "Deleted")):
                confirmed_email = True
                break
        if confirmed_email:
            break

    if not confirmed_email:
        raise RuntimeError("No confirmed SNS email subscription")

    response = sns.publish(
        TopicArn=topic_arn,
        Message=message
    )

    return response["MessageId"]
