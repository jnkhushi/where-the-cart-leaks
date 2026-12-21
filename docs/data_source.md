# Data source

**REES46 Marketing Platform, "eCommerce behavior data from multi category store".** Collected by the Open CDP project.

- Files: https://data.rees46.com/datasets/marketplace/2019-Oct.csv.gz and `2019-Nov.csv.gz` (the publisher's server)
- Also listed at https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store
- Downloaded 21 December 2026. Both archives passed their built-in checksum (`gzip -t`)

| File | Compressed size | Rows | First event (UTC) | Last event (UTC) |
|---|---|---|---|---|
| 2019-Oct.csv.gz | 1,741,928,540 bytes | 42,448,764 | 1 Oct 2019 00:00:00 | 31 Oct 2019 23:59:59 |
| 2019-Nov.csv.gz | 2,890,421,023 bytes | 67,501,979 | 1 Nov 2019 00:00:00 | 30 Nov 2019 23:59:59 |

Check the publisher's current terms on the dataset page before reusing the data. The raw and converted files are not in this repository. Only aggregated tables without user IDs are.

| Column | Type used | Meaning |
|---|---|---|
| `event_time` | timestamp, UTC, whole seconds | When the event happened |
| `event_type` | text | `view`, `cart` or `purchase`. These are the only values in the two files |
| `product_id` | integer | Product |
| `category_id` | big integer | Category; always present |
| `category_code` | text, may be missing | Readable category path, such as `electronics.smartphone` |
| `brand` | text, may be missing | Lower-case brand name |
| `price` | decimal | Price of the product; currency not stated |
| `user_id` | integer | Permanent user ID |
| `user_session` | UUID, 12 missing | Session ID; changes when a user returns after a long pause |

**Transformations:** text to typed columns, empty text to missing, and an added `event_date`. No row was removed or changed in conversion.
