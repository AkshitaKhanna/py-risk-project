
import os
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from dotenv import load_dotenv

load_dotenv()

password = os.getenv("POSTGRES_PASSWORD")

if not password:
    raise RuntimeError("POSTGRES_PASSWORD was not found in .env")

url = URL.create(
    drivername="postgresql+psycopg2",
    username="pyrisk_user",
    password=password,
    host="127.0.0.1",
    port=5432,
    database="pyrisk_db",
)

engine = create_engine(url)

try:
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT PostGIS_Full_Version()")
        )
        print("Database connection successful!")
        print(result.scalar())
finally:
    engine.dispose()
