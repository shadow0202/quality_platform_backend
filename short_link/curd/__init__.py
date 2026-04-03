from curd import Session

from short_link import model


def get_with_short(session: Session, short: str) -> model.ShortLink | None:
    return session.query(model.ShortLink).filter(model.ShortLink.short == short).first()


def remove_with_short(session: Session, short: str):
    session.query(model.ShortLink).filter(model.ShortLink.short == short).delete()
    session.commit()


def get_list(session: Session, short: str | None = None, page: int = 1, size: int = 10) -> list[model.ShortLink] | None:
    query = session.query(model.ShortLink).filter()
    if short is not None:
        query = query.filter(model.ShortLink.short == short)

    return query.offset((page - 1) * size).limit(size).all()


def save(session: Session, data: model.ShortLink):
    session.add(data)
    session.commit()
    session.refresh(data)
