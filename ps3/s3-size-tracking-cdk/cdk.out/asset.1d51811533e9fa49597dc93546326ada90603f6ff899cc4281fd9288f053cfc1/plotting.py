import boto3
import json
from datetime import datetime, timedelta, timezone
import io
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

s3 = boto3.client('s3')
ddb = boto3.client('dynamodb')

def lambda_handler(event, context):
    """
    Query recent bucket size data and global max, then generate plot.
    """
    bucket_name = os.environ['BUCKET_NAME']
    table_name = os.environ['TABLE_NAME']
    
    try:
        # Query data from last 10 seconds
        now = datetime.now(timezone.utc)
        start = now - timedelta(seconds=10)
        start_iso = start.replace(microsecond=0).isoformat().replace('+00:00', 'Z')
        end_iso = now.replace(microsecond=0).isoformat().replace('+00:00', 'Z')
        
        resp = ddb.query(
            TableName=table_name,
            KeyConditionExpression='bucket_name = :p AND #ts BETWEEN :s AND :e',
            ExpressionAttributeNames={'#ts': 'timestamp'},
            ExpressionAttributeValues={
                ':p': {'S': bucket_name},
                ':s': {'S': start_iso},
                ':e': {'S': end_iso}
            }
        )
        
        items = resp.get('Items', [])
        print(f"Found {len(items)} items in last 10 seconds")
        
        # Parse timestamps and sizes
        xs = []
        ys = []
        for item in items:
            ts_str = item['timestamp']['S']
            size = int(item['total_size']['N'])
            dt = datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
            xs.append(dt)
            ys.append(size)
        
        # Get MAX size
        max_resp = ddb.get_item(
            TableName=table_name,
            Key={
                'bucket_name': {'S': bucket_name},
                'timestamp': {'S': 'MAX'}
            }
        )
        max_size = 0
        if 'Item' in max_resp:
            max_size = int(max_resp['Item']['total_size']['N'])
        
        print(f"Max size: {max_size}")
        
        # Generate plot
        fig, ax = plt.subplots(figsize=(12, 6))
        
        if xs and ys:
            ax.plot(xs, ys, marker='o', linewidth=2, markersize=6, label='Bucket Size')
        
        ax.axhline(max_size, linestyle='--', color='red', linewidth=2, label=f'Global MAX={max_size} bytes')
        
        ax.set_xlabel('Time (UTC)', fontsize=12)
        ax.set_ylabel('Size (bytes)', fontsize=12)
        ax.set_title('S3 Bucket Size Change (Last 10 seconds)', fontsize=14, fontweight='bold')
        ax.legend(fontsize=10)
        ax.grid(True, alpha=0.3)
        
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M:%S'))
        plt.xticks(rotation=45)
        plt.tight_layout()
        
        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=100)
        buf.seek(0)
        plt.close()
        
        s3.put_object(
            Bucket=bucket_name,
            Key='plot',
            Body=buf.getvalue(),
            ContentType='image/png'
        )
        
        print("Plot generated and uploaded successfully")
        return {
            'statusCode': 200,
            'body': json.dumps('Plot generated successfully')
        }
        
    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            'statusCode': 500,
            'body': json.dumps(f'Error: {str(e)}')
        }