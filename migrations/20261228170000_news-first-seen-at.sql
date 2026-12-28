-- Up Migration
--
-- AF-20261228-06: when a news item first reached the platform. The writer leaves the column out of its insert and its
-- update, so the default fills it once; fetched_at is rewritten each time the item is seen again. Two statements on
-- purpose: rows already stored stay NULL, because their arrival time is not known.
ALTER TABLE news_sentiment_items ADD COLUMN IF NOT EXISTS first_seen_at TIMESTAMPTZ;
ALTER TABLE news_sentiment_items ALTER COLUMN first_seen_at SET DEFAULT now();

-- Down Migration
ALTER TABLE news_sentiment_items DROP COLUMN IF EXISTS first_seen_at;
