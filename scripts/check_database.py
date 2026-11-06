"""Small PostgreSQL connectivity and state check."""

from sqlalchemy import text

from coffee_shop.database import create_database_engine


def main() -> None:
    engine = create_database_engine()
    with engine.connect() as connection:
        database_name = connection.scalar(text("select current_database()"))
        transaction_count = connection.scalar(
            text("select count(*) from transactions")
        )
        daily_count = connection.scalar(
            text("select count(*) from daily_summaries")
        )

    print(f"Connected database: {database_name}")
    print(f"Transactions: {transaction_count}")
    print(f"Daily summaries: {daily_count}")


if __name__ == "__main__":
    main()

