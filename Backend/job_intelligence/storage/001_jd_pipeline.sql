ALTER TABLE jobs ADD COLUMN IF NOT EXISTS jd_pipeline_status VARCHAR(30) NOT NULL DEFAULT 'pending';
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS raw_html_path TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS parse_method VARCHAR(20);
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS parser_version VARCHAR(100);
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS source_site VARCHAR(255);
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS fetched_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS parsed_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS retry_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS failed_stage VARCHAR(20);
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS error_message TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS last_error TEXT;
CREATE INDEX IF NOT EXISTS ix_jobs_jd_pipeline_status ON jobs (jd_pipeline_status);
CREATE INDEX IF NOT EXISTS ix_jobs_source_site_parse_method ON jobs (source_site, parse_method);
UPDATE jobs SET parser_version = CASE WHEN parse_method = 'llm' THEN 'llm-fallback-1' ELSE 'builtin-1' END
WHERE jd_pipeline_status = 'completed' AND parser_version IS NULL;
UPDATE jobs SET parsed_at = fetched_at
WHERE jd_pipeline_status = 'completed' AND parsed_at IS NULL AND fetched_at IS NOT NULL;