import boto3
import time
import json
import urllib.request
import os

s3 = boto3.client('s3')

def lambda_handler(event, context):
    """
    Simulates S3 operations and triggers plotting lambda.
    """
    bucket_name = os.environ['BUCKET_NAME']
    plotting_url = os.environ['PLOTTING_URL']
    
    try:
        print("=== Driver Lambda Started ===")
        
        # Step 1: Create assignment1.txt (19 bytes)
        print("Step 1: Creating assignment1.txt")
        s3.put_object(Bucket=bucket_name, Key='assignment1.txt', Body='Empty Assignment 1')
        time.sleep(1.5)
        
        # Step 2: Update assignment1.txt (28 bytes)
        print("Step 2: Updating assignment1.txt")
        s3.put_object(Bucket=bucket_name, Key='assignment1.txt', Body='Empty Assignment 2222222222')
        time.sleep(1.5)
        
        # Step 3: Delete assignment1.txt
        print("Step 3: Deleting assignment1.txt")
        s3.delete_object(Bucket=bucket_name, Key='assignment1.txt')
        time.sleep(1.5)
        
        # Step 4: Create assignment2.txt (2 bytes)
        print("Step 4: Creating assignment2.txt")
        s3.put_object(Bucket=bucket_name, Key='assignment2.txt', Body='33')
        time.sleep(1.5)
        
        # Step 5: Invoke plotting lambda via REST API
        print("Step 5: Invoking plotting lambda via REST API")
        req = urllib.request.Request(plotting_url, method='GET')
        with urllib.request.urlopen(req) as response:
            result = response.read()
            print(f"Plotting lambda response: {result}")
        
        return {
            'statusCode': 200,
            'body': json.dumps('Driver completed successfully')
        }
        
    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            'statusCode': 500,
            'body': json.dumps(f'Error: {str(e)}')
        }