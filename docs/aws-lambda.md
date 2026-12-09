# AWS Lambda deployment candidate

This branch adds a transport adapter without changing the existing HTTP API or processors. It creates no AWS resources until a human deploys the template.

## Transport protocol (version 1)

Use the AWS SDK and IAM-authenticated synchronous Invoke (RequestResponse), not a public Function URL. Lambda's synchronous payload limit is avoided by staging bytes in S3. Use one cryptographically random 32-character lowercase hex job ID for each attempt. Never reuse IDs. No employee identifiers, original names, tokens or URLs in events.

1. Render validates authorization, file size (1–5 MiB) and MIME, computes SHA-256, uploads to input/JOB with matching ContentType, SSE-S3 and If-None-Match: *.
2. Invoke the configured function ARN with JSON containing exactly version (1), job_id, kind (selfie/document), mime_type, input_bytes, sha256 (lowercase hex).
3. Check SDK status AND FunctionError AND parsed handler status. A successful handler returns status 200, version, job_id, mime_type, input_bytes, output_bytes, sha256, width, height. It never returns binary data.
4. Read output/JOB from the configured bucket using the SDK. Enforce expected MIME/signature, size (1–10 MiB) and SHA-256, and validate output before using existing storage path and DB logic.
5. In finally, attempt deletion of both keys, even when upload/invoke/download failed. Cleanup failures must be observable without logging identifying data. A client timeout may precede Lambda completion, so late output can remain. The bucket lifecycle expires staged objects after one day (asynchronous, not a precise deletion deadline). Never retry a job ID. Bound retries and overall deadlines; do not bypass invalid-input errors.

The Lambda execution role can only read input objects and write output objects in this bucket. The caller policy can only stage input, invoke this function, retrieve output and delete staged objects. Neither identity needs list access, broad S3 access, Supabase/Neon credentials or administrator privileges. No credentials in GitHub, frontend, or event payloads. Prefer short-lived credentials where available; if a dedicated IAM access key is necessary on Render, store it only in server environment secrets and rotate it. Do not reuse root or administrator credentials.

## Build and deployment preparation

Run bash deploy/build-lambda.sh on Linux/WSL with Docker and Python 3. It uses the AWS Lambda Python 3.13 x86_64 base image and existing runtime constraints, producing ignored .aws-build/function/ and .aws-build/function.zip. CI also builds and validates the package with synthetic data. AWS managed Python runtime supplies boto3; its exact deployed version and conditional-write support must be checked live.

deploy/template.yaml is a SAM template. Review the stack, region, quota and costs before any deployment. Initial settings: 1024 MiB, 30 seconds, unreserved account concurrency by default (set parameter to 2 only when quota permits), seven-day logs, no provisioned concurrency, no Function URL, no API Gateway, no VPC/NAT. The live account currently reports eight unreserved concurrency units, which cannot support reserved concurrency. The Render caller must cap its own in-flight work; this is not a cloud spending cap. S3 staging is private, SSE-S3 encrypted and has no versioning. The template does not create credentials or automatically attach the caller policy.

When approved, validate with sam validate --lint --template-file deploy/template.yaml, then use SAM with the built directory and review the change set before execution. SAM packaging may create a separate artifact bucket for code only; it can incur storage costs. Keep deployment artifacts separate from employee staging. Use the same AWS region for function and staging bucket. Review data residency and organizational authorization before handling employee documents.

## Release gates

- Passing existing tests and new transport tests, package build and native import check.
- Review actual SAM change set, IAM scope, account quotas, billing notifications and region.
- Live synthetic smoke test including 5 MiB transport, successful output retrieval and cleanup, malformed input, permission denial, and timeout behavior.
- Verify actual Lambda duration, memory, S3 cleanup and costs. Lambda free usage does not make S3, networking, logging or SAM artifact storage free. Reserved concurrency and budgets are not absolute spending caps.
- Separate onboarding integration branch with feature flag default off, bounded retries, cleanup and rollback tests. Do not send employee data before explicit approval and representative quality validation.

Rollback before integration: no production change. After integration: disable the feature flag first, revoke the dedicated caller credentials if needed, verify staging is empty, and remove resources only with authorization. Do not delete unrelated buckets or objects.

## Manual deployment record (2026-12-09)

The operator deployed the verified ZIP via the console in ap-south-1, using 1024 MB and a 30-second timeout after correcting the initial 128 MB allocation. The dedicated staging bucket has operator-configured private access, encryption, HTTPS-only policy and one-day lifecycle cleanup. Two synthetic document invocations returned status 200. The larger 4,829,811-byte JPEG produced a 1,139,519-byte PDF, at 2000 x 1500, with 2263 ms execution, 3005 ms billed and 285 MB maximum memory. These are operator-reported results, not comprehensive production validation. The operator reports removing both test objects. Manual resources are not managed by this SAM stack; do not deploy the template over them without an import/migration plan. Verify log retention in the console (target seven days) and complete caller-side synthetic testing before production activation.
