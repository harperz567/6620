from lib.s3_tracking_cdk_stack import S3SizeTrackingApp

if __name__ == "__main__":
    app = S3SizeTrackingApp()
    app.synth()