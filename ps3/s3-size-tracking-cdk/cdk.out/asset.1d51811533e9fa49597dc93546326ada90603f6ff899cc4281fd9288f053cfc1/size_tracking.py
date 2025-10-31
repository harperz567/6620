import boto3
import os
from datetime import datetime, timezone
import json

s3 = boto3.client('s3')
ddb = boto3.client('dynamodb')

def lambda_handler(event, context):
    """
    Triggered by S3 events (create/update/delete).
    Calculates total bucket size and writes to DynamoDB.
    """
    print(f"Event: {json.dumps(event)}")
    
    bucket_name = event['Records'][0]['s3']['bucket']['name']
    
    # Calculate total size and object count
    response = s3.list_objects_v2(Bucket=bucket_name)
    total_size = 0
    object_count = 0
    
    if 'Contents' in response:
        for obj in response['Contents']:
            total_size += obj['Size']
            object_count += 1
    
    # ISO timestamp - 保留微秒精度
    ts = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    
    print(f"Bucket: {bucket_name}, Size: {total_size}, Count: {object_count}, Time: {ts}")
    
    # Write current snapshot
    try:
        print(f"Writing to table: {os.environ['TABLE_NAME']}")
        ddb.put_item(
            TableName=os.environ['TABLE_NAME'],
            Item={
                'bucket_name': {'S': bucket_name},
                'timestamp': {'S': ts},
                'total_size': {'N': str(total_size)},
                'object_count': {'N': str(object_count)}
            }
        )
        print("Put item succeeded")
    except Exception as e:
        print(f"Put item failed: {e}")
        import traceback
        traceback.print_exc()
    
    # Update MAX record (using special timestamp 'MAX')
    try:
        ddb.update_item(
            TableName=os.environ['TABLE_NAME'],
            Key={
                'bucket_name': {'S': bucket_name},
                'timestamp': {'S': 'MAX'}
            },
            UpdateExpression='SET total_size = :v, object_count = :c',
            ConditionExpression='attribute_not_exists(total_size) OR :v > total_size',
            ExpressionAttributeValues={
                ':v': {'N': str(total_size)},
                ':c': {'N': str(object_count)}
            }
        )
        print("Update MAX succeeded")
    except Exception as e:
        print(f"Could not update MAX: {e}")
    
    return {'statusCode': 200, 'body': 'Size tracked'}