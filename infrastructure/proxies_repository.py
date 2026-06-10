from __future__ import annotations

from sqlmodel import Session, select

from core.data_guard import backup_database, write_proxy_snapshot
from core.db import ProxyModel, engine
from domain.proxies import ProxyCreateCommand, ProxyRecord


def _to_record(model: ProxyModel) -> ProxyRecord:
    return ProxyRecord(
        id=int(model.id or 0),
        url=model.url,
        region=model.region,
        success_count=model.success_count,
        fail_count=model.fail_count,
        is_active=bool(model.is_active),
        last_checked=model.last_checked,
    )


def _record_payload(record: ProxyRecord) -> dict:
    return {
        "id": int(record.id or 0),
        "url": str(record.url or ""),
        "region": str(record.region or ""),
        "success_count": int(record.success_count or 0),
        "fail_count": int(record.fail_count or 0),
        "is_active": bool(record.is_active),
        "last_checked": record.last_checked,
    }


class ProxiesRepository:
    def _snapshot_all(self, *, reason: str) -> None:
        write_proxy_snapshot([_record_payload(item) for item in self.list()], reason=reason)

    def list(self) -> list[ProxyRecord]:
        with Session(engine) as session:
            items = session.exec(select(ProxyModel)).all()
        return [_to_record(item) for item in items]

    def create(self, command: ProxyCreateCommand) -> ProxyRecord | None:
        with Session(engine) as session:
            existing = session.exec(select(ProxyModel).where(ProxyModel.url == command.url)).first()
            if existing:
                return None
            backup_database("proxy_create")
            model = ProxyModel(url=command.url, region=command.region)
            session.add(model)
            session.commit()
            session.refresh(model)
            record = _to_record(model)
        self._snapshot_all(reason="proxy_create")
        return record

    def bulk_create(self, urls: list[str], region: str = "") -> int:
        added = 0
        backup_done = False
        with Session(engine) as session:
            for raw in urls:
                url = raw.strip()
                if not url:
                    continue
                existing = session.exec(select(ProxyModel).where(ProxyModel.url == url)).first()
                if existing:
                    continue
                if not backup_done:
                    backup_database("proxy_bulk_create")
                    backup_done = True
                session.add(ProxyModel(url=url, region=region))
                added += 1
            session.commit()
        if added:
            self._snapshot_all(reason="proxy_bulk_create")
        return added

    def delete(self, proxy_id: int) -> bool:
        with Session(engine) as session:
            model = session.get(ProxyModel, proxy_id)
            if not model:
                return False
            backup_database("proxy_delete")
            session.delete(model)
            session.commit()
        self._snapshot_all(reason="proxy_delete")
        return True

    def toggle(self, proxy_id: int) -> bool | None:
        with Session(engine) as session:
            model = session.get(ProxyModel, proxy_id)
            if not model:
                return None
            backup_database("proxy_toggle")
            model.is_active = not model.is_active
            session.add(model)
            session.commit()
            session.refresh(model)
            is_active = bool(model.is_active)
        self._snapshot_all(reason="proxy_toggle")
        return is_active
