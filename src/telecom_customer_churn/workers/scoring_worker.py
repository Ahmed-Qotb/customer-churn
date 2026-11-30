"""Keep scoring customers as live events arrive.

A long-running process, not a cron job: it polls the queue every few seconds and
exits only on Ctrl+C. The interval is short because the point is to make the
dashboard move while you watch it.
"""

import logging
import time

from telecom_customer_churn.services.scoring import score_pending

INTERVAL_SECONDS = 4

logger = logging.getLogger("telecom_churn.scoring_worker")


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    logger.info("live scoring worker started")

    while True:
        try:
            scored = score_pending()
            if scored:
                logger.info("scored %d customers", scored)
        except Exception:  # keep the loop alive whatever a cycle throws
            logger.exception("scoring cycle failed, retrying")
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
