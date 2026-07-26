"""Object-storage helpers for the data lake (MinIO / S3).

Phase 2 introduces the `ObjectStore` wrapper around boto3 so every component
puts/gets/lists objects the same way, with consistent error handling. The same
code works against AWS S3 unchanged because MinIO speaks the S3 API.
"""
