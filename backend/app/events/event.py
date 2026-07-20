from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4


@dataclass(slots=True)
class Event:

    id: str

    name: str

    timestamp: datetime

    payload: dict


def create_event(
    name: str,
    payload: dict,
) -> Event:

    return Event(

        id=str(uuid4()),

        name=name,

        timestamp=datetime.now(),

        payload=payload,

    )