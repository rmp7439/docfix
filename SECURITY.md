# Security policy

## Reporting

Report suspected vulnerabilities privately to the repository maintainer through GitHub private vulnerability reporting if enabled, or via a private contact channel agreed with the maintainer. Do not open a public issue containing credentials, employee documents, exploit details or sensitive infrastructure identifiers. Include affected version/commit, a minimal synthetic reproduction, impact and suggested mitigation if available.

Do not test against any live deployment without explicit authorization. Do not send personal information or production files as reproductions.

## Security model

DocFix is intended for trusted callers, not an unauthenticated public upload service. Configure a strong secret and HTTPS for HTTP use; use least-privilege IAM, private staging, encryption, bounded invocation and cleanup for Lambda. Do not include identifiers or credentials in job metadata or logs.

Structural PDF validation is not malware detection. Exact-byte passthrough preserves potentially unsafe content and metadata. Native parsers process untrusted data and need resource isolation, patched dependencies and platform deadlines. A caller timeout does not necessarily terminate native work; lifecycle expiration is not immediate deletion.

No security guarantee or response-time SLA is implied.
