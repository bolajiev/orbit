-- Per-task client timezone (IANA name) for interpreting reminder times.
ALTER TABLE tasks ADD COLUMN timezone TEXT;
