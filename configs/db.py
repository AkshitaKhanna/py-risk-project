import os
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()

def get_engine():
    u = os.environ["POSTGRES_USER"]
    p = os.environ["POSTGRES_PASSWORD"]
    h = os.environ["POSTGRES_HOST"]
    port = os.environ["POSTGRES_PORT"]
    d = os.environ["POSTGRES_DB"]
    return create_engine(f"postgresql+psycopg2://{u}:{p}@{h}:{port}/{d}")