# S3 bucket setup (for the bucket owner)

The Multimodal RAG App stores uploaded files in an S3 bucket that someone else owns. The app's own credentials can **only upload** (`s3:PutObject` on one prefix). They cannot list, read configuration, change policies or delete objects. Two things therefore depend on whoever controls the bucket: **public read** and **7-day expiry**.

| Item | Value |
|---|---|
| Bucket | `alumnx-rag-demo-media` |
| Region | `ap-south-1` |
| Prefix used by this app | `rag-demo/rohith-rathan/` |
| Files are written with | `put_object` + `ContentType`, **no ACL** |
| Object URL format | `https://alumnx-rag-demo-media.s3.ap-south-1.amazonaws.com/rag-demo/rohith-rathan/<id>.<ext>` |

## 1. Lifecycle rule: expire objects after 7 days (required for expiry)

Apply to the bucket (Console: Management → Lifecycle rules → Create rule, or CLI):

```json
{
  "Rules": [
    {
      "ID": "expire-rag-demo-rohith-rathan-after-7-days",
      "Status": "Enabled",
      "Filter": { "Prefix": "rag-demo/rohith-rathan/" },
      "Expiration": { "Days": 7 },
      "AbortIncompleteMultipartUpload": { "DaysAfterInitiation": 1 }
    }
  ]
}
```

```bash
aws s3api put-bucket-lifecycle-configuration \
  --bucket alumnx-rag-demo-media --region ap-south-1 \
  --lifecycle-configuration file://lifecycle.json
```

Notes:
- If other people already have lifecycle rules on this bucket, **merge** this rule into the existing list. `put-bucket-lifecycle-configuration` replaces the whole configuration.
- S3 rounds the expiry time up to the next midnight UTC, so an object can live slightly longer than 7 days. The database record expires at exactly upload time + 7 days (MongoDB TTL), and the app hides it from then on.
- The rule runs inside S3. It needs no permission from the app's credentials.

**If the owner does not apply this rule, uploaded objects are never deleted and stay publicly readable.** The app cannot compensate for that, and the README must say so.

## 2. Public read for the prefix (required for previews)

The app stores a plain public URL for each file, so images, audio and video play directly in the browser. This needs a bucket policy (not object ACLs; the app never sends an ACL) and "Block public access → Block public bucket policies" turned off for this bucket:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PublicReadRagDemoRohithRathan",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::alumnx-rag-demo-media/rag-demo/rohith-rathan/*"
    }
  ]
}
```

Merge it into any existing policy rather than replacing it. Public read is limited to this prefix.

## 3. CORS (optional)

Plain `<img>`, `<audio>` and `<video>` tags load cross-origin media without CORS, and the app uses only those. Add a rule only if a future feature fetches objects with JavaScript:

```json
[{ "AllowedOrigins": ["https://<frontend-origin>"], "AllowedMethods": ["GET"], "AllowedHeaders": ["*"], "MaxAgeSeconds": 3000 }]
```

## 4. What the app's credentials need

Only `s3:PutObject` on `arn:aws:s3:::alumnx-rag-demo-media/rag-demo/rohith-rathan/*`. Nothing else is required, and nothing else should be granted.

## Status (fill in)

| Check | Result | Date |
|---|---|---|
| Public read works | **Observed working**: anonymous GET of an uploaded object succeeded in the live smoke test (`pytest -m live`) | 2026-12-03 |
| Lifecycle rule applied | **Unknown / not confirmed.** The app's credentials get `AccessDenied` when reading the lifecycle configuration, so the app cannot check it. Owner answer: _pending_ | |
| Owner contacted | _pending: send this document to the bucket owner and record the answer above_ | |

Until the owner confirms the lifecycle rule, treat S3 object expiry as **not guaranteed**. Database expiry works independently (verified by `backend/tests/live/test_live_ttl.py`).
