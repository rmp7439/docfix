-- Read-only; export result as CSV. Contains private object paths.
SELECT name AS object_path,
       metadata->>'size' AS size_bytes,
       metadata->>'mimetype' AS mime_type,
       created_at,
       updated_at
FROM storage.objects
WHERE bucket_id = 'emp-docs'
ORDER BY name;
