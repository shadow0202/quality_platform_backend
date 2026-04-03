from sqlalchemy import Column, Integer, String

from short_link.database import Base


class ShortLink(Base):
    __tablename__ = "short_link"

    id = Column(Integer, primary_key=True, index=True)  # 数据库自增ID主键
    short = Column(String, unique=True, index=True)  # 短链接地址
    url = Column(String)  # 原始链接
