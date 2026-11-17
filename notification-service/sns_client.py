import os
import boto3


def publish_notification(message):
    region = os.environ["AWS_REGION"]
    topic_arn = os.environ["SNS_TOPIC_ARN"]

    sns = boto3.client("sns", region_name=region)

    response = sns.publish(
        TopicArn=topic_arn,
        Message=message
    )

    return response["MessageId"]
