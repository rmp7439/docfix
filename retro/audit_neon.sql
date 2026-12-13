-- Read-only; export result as CSV. Contains private object paths.
-- No employee names, IDs, account details or document contents selected.
SELECT 'employee_selfie' AS reference_type,
       "selfieFilename" AS object_path,
       "selfieSize" AS recorded_size,
       "selfieMimeType" AS recorded_mime
FROM "Employee"
WHERE "selfieFilename" IS NOT NULL AND "selfieFilename" <> ''
UNION ALL
SELECT 'document', "storedFilename", "fileSize", "mimeType"
FROM "Document"
UNION ALL
SELECT 'update_document', "storedFilename", "fileSize", "mimeType"
FROM "UpdateDocument"
ORDER BY 2, 1;
