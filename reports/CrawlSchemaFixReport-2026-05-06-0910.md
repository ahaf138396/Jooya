# CrawlSchemaFix Report

- Date: 2026-05-06
- Time (UTC): 09:10
- Job: Fix Tortoise ORM schema initialization crash in `CrawledPage` model.

## Problem
Application startup failed during `Tortoise.generate_schemas(safe=True)` with:

`tortoise.exceptions.ConfigurationError: 'CrawledPage.indexes' has no '('status_code', 'fetched_at')' field.`

## Root Cause
In `CrawledPage.Meta.indexes`, mixed index syntax was used:
- single-field indexes as strings, and
- one composite index as a tuple.

In this configuration, Tortoise interpreted the composite tuple as a field name entry and raised a configuration error.

## Fix Applied
Normalized all index definitions to tuple-of-tuples format:

- From: `( "url", "fetched_at", ("status_code", "fetched_at") )`
- To: `(("url",), ("fetched_at",), ("status_code", "fetched_at"))`

## Validation
- Syntax compilation check on modified file passed.
- Model now follows a consistent index declaration format compatible with Tortoise schema generation.

## Notes
No behavior changes beyond index metadata declaration; runtime crawling logic remains unchanged.
