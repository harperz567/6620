#!/usr/bin/env python3
"""
CDK application for S3 bucket size tracking microservices (Pure Python)
Two stacks to avoid circular dependencies:
1. StorageStack: Only DynamoDB table
2. ComputeStack: S3, Lambdas, API
Lambda code is loaded from lambda/ directory
"""

from aws_cdk import (
    aws_s3 as s3,
    aws_dynamodb as dynamodb,
    aws_lambda as lambda_,
    aws_s3_notifications as s3_notifications,
    aws_iam as iam,
    Stack,
    Duration,
    RemovalPolicy,
    CfnOutput,
    App,
)
from constructs import Construct
import os


class StorageStack(Stack):
    """Storage Stack - Only DynamoDB table"""
    
    def __init__(self, scope: Construct, id: str, **kwargs):
        super().__init__(scope, id, **kwargs)
        
        # DynamoDB table only
        self.history_table = dynamodb.Table(
            self, "S3ObjectSizeHistory",
            partition_key=dynamodb.Attribute(
                name="bucket_name",
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="timestamp",
                type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY,
        )
        
        # Add global secondary index
        self.history_table.add_global_secondary_index(
            index_name="bucket_query_index",
            partition_key=dynamodb.Attribute(
                name="bucket_name",
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="total_size",
                type=dynamodb.AttributeType.NUMBER
            ),
            projection_type=dynamodb.ProjectionType.ALL,
        )
        
        CfnOutput(self, "TableName", value=self.history_table.table_name)


class ComputeStack(Stack):
    """Compute Stack - S3, Lambdas, API (no circular dependency with StorageStack)"""
    
    def __init__(self, scope: Construct, id: str, storage_stack: StorageStack, **kwargs):
        super().__init__(scope, id, **kwargs)
        
        history_table = storage_stack.history_table
        
        # ===== S3 BUCKET =====
        test_bucket = s3.Bucket(
            self, "TestBucket",
            versioned=True,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )
        
        # ===== IAM ROLE =====
        lambda_role = iam.Role(
            self, "LambdaExecutionRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaBasicExecutionRole"),
            ]
        )
        
        # Grant S3 and DynamoDB permissions
        test_bucket.grant_read_write(lambda_role)
        test_bucket.grant_delete(lambda_role)
        history_table.grant_read_write_data(lambda_role)
        
        # ===== SIZE-TRACKING LAMBDA =====
        size_tracking_lambda = lambda_.Function(
            self, "SizeTrackingLambda",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="size_tracking.lambda_handler",
            code=lambda_.Code.from_asset('lambda'),
            role=lambda_role,
            timeout=Duration.seconds(60),
            memory_size=256,
            environment={
                "TABLE_NAME": history_table.table_name,
            }
        )
        
        # S3 event notifications
        test_bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            s3_notifications.LambdaDestination(size_tracking_lambda)
        )
        test_bucket.add_event_notification(
            s3.EventType.OBJECT_REMOVED,
            s3_notifications.LambdaDestination(size_tracking_lambda)
        )
        
        # ===== PLOTTING LAMBDA =====
        plotting_lambda = lambda_.Function(
            self, "PlottingLambda",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="plotting.lambda_handler",
            code=lambda_.Code.from_asset('lambda'),
            role=lambda_role,
            timeout=Duration.seconds(60),
            memory_size=1024,
            environment={
                "BUCKET_NAME": test_bucket.bucket_name,
                "TABLE_NAME": history_table.table_name,
            },
            layers=[
                lambda_.LayerVersion.from_layer_version_arn(
                    self,
                    "MatplotlibLayer",
                    "arn:aws:lambda:us-west-1:039612878989:layer:matplotlib-python312:1"
                )
            ],
        )
        
        # Function URL for REST API
        fn_url = plotting_lambda.add_function_url(
            auth_type=lambda_.FunctionUrlAuthType.NONE,
            cors=lambda_.FunctionUrlCorsOptions(
                allowed_methods=[lambda_.HttpMethod.GET, lambda_.HttpMethod.POST],
                allowed_origins=["*"],
                max_age=Duration.days(1),
            )
        )
        
        # ===== DRIVER LAMBDA =====
        driver_lambda = lambda_.Function(
            self, "DriverLambda",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="driver.lambda_handler",
            code=lambda_.Code.from_asset('lambda'),
            role=lambda_role,
            timeout=Duration.seconds(120),
            memory_size=256,
            environment={
                "BUCKET_NAME": test_bucket.bucket_name,
                "PLOTTING_URL": fn_url.url,
            }
        )
        
        # ===== OUTPUTS =====
        CfnOutput(self, "BucketName", value=test_bucket.bucket_name)
        CfnOutput(self, "SizeTrackingLambdaName", value=size_tracking_lambda.function_name)
        CfnOutput(self, "PlottingLambdaName", value=plotting_lambda.function_name)
        CfnOutput(self, "PlottingLambdaURL", value=fn_url.url)
        CfnOutput(self, "DriverLambdaName", value=driver_lambda.function_name)


class S3SizeTrackingApp(App):
    """Main CDK Application"""
    
    def __init__(self):
        super().__init__()
        
        # Create stacks in order
        storage = StorageStack(self, "StorageStack")
        compute = ComputeStack(self, "ComputeStack", storage_stack=storage)


if __name__ == "__main__":
    app = S3SizeTrackingApp()
    app.synth()