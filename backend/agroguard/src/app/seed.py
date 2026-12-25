from sqlalchemy import select

import app.models  # noqa: F401
from app.core.database import Base, engine, session_factory
from app.models.region import Region

REGIONS_DATA = [
    ("MMR001", "Sagaing Region", "စစ်ကိုင်းတိုင်းဒေသကြီး"),
    ("MMR002", "Bago Region", "ပဲခူးတိုင်းဒေသကြီး"),
    ("MMR003", "Magway Region", "မကွေးတိုင်းဒေသကြီး"),
    ("MMR004", "Mandalay Region", "မန္တလေးတိုင်းဒေသကြီး"),
    ("MMR005", "Tanintharyi Region", "တနင်္သာရီတိုင်းဒေသကြီး"),
    ("MMR006", "Ayeyarwady Region", "ဧရာဝတီတိုင်းဒေသကြီး"),
    ("MMR007", "Kachin State", "ကချင်ပြည်နယ်"),
    ("MMR008", "Kayah State", "ကယားပြည်နယ်"),
    ("MMR009", "Kayin State", "ကရင်ပြည်နယ်"),
    ("MMR010", "Chin State", "ချင်းပြည်နယ်"),
    ("MMR011", "Mon State", "မွန်ပြည်နယ်"),
    ("MMR012", "Rakhine State", "ရခိုင်ပြည်နယ်"),
    ("MMR013", "Shan State (North)", "ရှမ်းပြည်နယ် (မြောက်ပိုင်း)"),
    ("MMR014", "Yangon Region", "ရန်ကုန်တိုင်းဒေသကြီး"),
    ("MMR015", "Nay Pyi Taw", "နေပြည်တော်"),
    ("MMR016", "Shan State (South)", "ရှမ်းပြည်နယ် (တောင်ပိုင်း)"),
    ("MMR017", "Shan State (East)", "ရှမ်းပြည်နယ် (အရှေ့ပိုင်း)"),
    ("MMR018", "Bago Region (East)", "ပဲခူးတိုင်းဒေသကြီး (အရှေ့ပိုင်း)"),
]


async def init_database() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as session:
        existing = await session.execute(select(Region).limit(1))
        if existing.scalar_one_or_none():
            return

        for pcode, name_en, name_my in REGIONS_DATA:
            session.add(Region(pcode=pcode, name_en=name_en, name_my=name_my))
        await session.commit()
