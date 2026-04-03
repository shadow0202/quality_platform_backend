from sqlalchemy import create_engine, Table, Column, Integer, String, MetaData

SQLALCHEMY_DATABASE_URL = "sqlite:///./sql_app.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})

metadata = MetaData()
Table("short_link", metadata, Column("id", Integer, primary_key=True, index=True), Column("short", String, unique=True, index=True), Column("url", String))

metadata.create_all(bind=engine)
