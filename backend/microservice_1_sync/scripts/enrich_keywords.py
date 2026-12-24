import argparse
import time

from config.settings import Config
from database import catalog
from database.connection import new_db_connection
from services.keyword_enrichment import enrich_pending, fetch_pending_groups
from services.keyword_service import ProviderUnavailable, RateLimited, generate_keywords_batch


def dry_run(conn):
    with conn.cursor() as cur:
        api_key = catalog.groq_api_key(cur)
        groups = fetch_pending_groups(cur, Config.KEYWORDS_BATCH_SIZE)
    conn.rollback()
    if not api_key or not groups:
        print("Nothing to do (no API key or no pending products).")
        return
    result = generate_keywords_batch([group["prompt"] for group in groups], api_key)
    for index, group in enumerate(groups):
        print(f"- {group['prompt']['name']} ({len(group['variants'])} variant/s): {result.get(index, '(none)')}")


def retry_failed(conn):
    with conn.cursor() as cur:
        products = catalog.reset_failed_attempts(cur)
    conn.commit()
    print(f"{products} product(s) without keywords will be tried again.")


def enrich_all(conn, max_cycles):
    total = 0
    for _ in range(max_cycles):
        try:
            done = enrich_pending(conn)
        except RateLimited:
            print(f"Groq rate limit: waiting {Config.KEYWORDS_INTERVAL_SECONDS}s...")
            time.sleep(Config.KEYWORDS_INTERVAL_SECONDS)
            continue
        except ProviderUnavailable as error:
            print(f"Groq is not available, try again later: {error}")
            break
        if done == 0:
            break
        total += done
        print(f"{total} product group(s) enriched so far...")
    print(f"Finished: {total} product group(s) enriched.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate search keywords for pending products.")
    parser.add_argument("--dry-run", action="store_true", help="Print keywords for one batch without saving.")
    parser.add_argument("--retry-failed", action="store_true", help="Try again the products that used all attempts.")
    parser.add_argument("--max-cycles", type=int, default=200, help="Safety limit of enrichment cycles.")
    args = parser.parse_args(argv)

    conn = new_db_connection()
    try:
        if args.dry_run:
            dry_run(conn)
            return
        if args.retry_failed:
            retry_failed(conn)
        enrich_all(conn, args.max_cycles)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
