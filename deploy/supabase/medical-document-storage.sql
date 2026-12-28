-- Create or enforce the private bucket used by the API server.
-- The API's service-role key is server-only; never put it in Flutter or the web app.
insert into storage.buckets (
    id,
    name,
    public,
    file_size_limit,
    allowed_mime_types
)
values (
    'medical-record-documents',
    'medical-record-documents',
    false,
    52428800,
    array['application/pdf', 'image/jpeg', 'image/png', 'application/octet-stream', 'application/gzip']::text[]
)
on conflict (id) do update
set name = excluded.name,
    public = false,
    file_size_limit = excluded.file_size_limit,
    allowed_mime_types = excluded.allowed_mime_types;
