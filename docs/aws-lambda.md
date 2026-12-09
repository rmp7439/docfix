# AWS Lambda transport and deployment

DocFix supports IAM-authenticated synchronous invocation with a private temporary S3 bucket. Binary objects are staged separately to avoid synchronous invocation payload limits. No public Function URL is required.

## Protocol v1

1. Authorize the request and validate size and MIME. Generate a new cryptographically random 32-character lowercase hex job ID. Upload to input/JOB with matching ContentType, SSE-S3 and If-None-Match: *.
2. Invoke the configured function with exactly version (1), job_id, kind (selfie/document), mime_type, input_bytes and sha256 (lowercase hex).
3. Check SDK status, FunctionError and parsed handler status. Success returns version, status (200), job_id, mime_type, input_bytes, output_bytes, sha256, width and height.
4. Retrieve output/JOB, bound reads to 10 MiB, verify size, MIME, signature and digest, then parse or decode as appropriate.
5. In finally, attempt deletion of both objects using a separate cleanup deadline. A late output can remain after caller timeout. Lifecycle expiration is asynchronous backup. Never reuse job IDs.

Do not send employee identifiers, original filenames, secrets or arbitrary storage URLs in invocation events. Use a dedicated caller identity and server-side credentials. Prefer short-lived credentials where available. Neither role needs list access or administrator privileges.

## Build and deployment

Run `bash deploy/build-lambda.sh` on Linux/WSL with Docker and Python 3. The builder targets the Python 3.13 x86_64 Lambda base image and produces ignored .aws-build/function/ and .aws-build/function.zip. AWS supplies boto3 in the managed runtime; confirm conditional-write support live.

Review `deploy/template.yaml` with `sam validate --lint --template-file deploy/template.yaml`. Review the stack change set before execution. The template defaults to 1024 MiB, 30 seconds, unreserved concurrency, seven-day logs and private encrypted staging with one-day expiration. Set reserved concurrency only when account quotas permit; enforce caller concurrency independently. No public endpoint, provisioned concurrency, VPC or NAT is created. The template does not create or attach caller credentials.

Use the same region for the bucket and function. A packaging bucket may incur costs. Do not deploy over existing manually created resources without a migration or import plan. Review data handling, residency, authorization, billing and quotas before any live use.

## Verification and rollback

Test synthetic near-limit inputs, portraits, PDFs, malformed input, access failures, timeout behavior, retrieval and cleanup. Verify memory, duration, document readability and costs. Lambda allowances do not make all AWS services free.

Keep integration behind a disabled-by-default feature flag. Disable remote processing before rollback, verify pending staging objects, and revoke dedicated credentials or remove resources only with authorization. Never delete unrelated resources.
