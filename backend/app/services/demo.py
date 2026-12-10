"""Starter content for brand-new guest workspaces.

Demo rows are ordinary tasks, records and rewards owned by the guest. They can be
edited or deleted like anything the guest created, and they migrate with the rest
of the guest workspace when the visitor creates an account.
"""
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import shutil
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import ProgressRecord, Reward, Task, TaskSchedule
from app.services import tracker

DEMO_ASSET_DIR = Path(__file__).resolve().parents[1] / "demo_assets"
DEMO_ASSETS = ("reward-movie.jpg", "reward-book.jpg", *(f"milestone-{step}.jpg" for step in (3, 7, 14, 30, 60, 100)))
DEMO_MOVIE_IMAGE = "/uploads/demo/reward-movie.jpg"
DEMO_BOOK_IMAGE = "/uploads/demo/reward-book.jpg"


def prepare_assets() -> None:
    """Copy bundled demo artwork into the upload directory served by the app."""
    target = settings.upload_dir / "demo"
    target.mkdir(parents=True, exist_ok=True)
    for name in DEMO_ASSETS:
        source = DEMO_ASSET_DIR / name
        if source.is_file():
            shutil.copyfile(source, target / name)



def _stamp(day: date, hour: int = 12) -> datetime:
    return datetime.combine(day, time(hour=hour), tzinfo=timezone.utc)


def _record(task: Task, day: date, amount: int, note: str = "") -> ProgressRecord:
    return ProgressRecord(task_id=task.id, amount=amount, note=note, date=day,
                          source="manual", request_id=uuid4())


async def seed_guest_demo(session: AsyncSession, owner_id: str) -> dict:
    if not owner_id.startswith("guest:"):
        raise HTTPException(403, "Demo data is only available to guest workspaces")
    async with tracker.owner_transaction(session, owner_id):
        existing = await session.scalar(select(Task.id).where(Task.owner_id == owner_id).limit(1))
        if existing is not None:
            return await tracker.snapshot(session, owner_id)

        day = tracker.today()
        created = _stamp(day - timedelta(days=10), 1)
        monday = day - timedelta(days=day.weekday())
        movie = Reward(id=uuid4(), name="周末看一场电影", image_url=DEMO_MOVIE_IMAGE, owner_id=owner_id, position=0)
        book = Reward(id=uuid4(), name="入手一本新书", image_url=DEMO_BOOK_IMAGE, owner_id=owner_id, position=1)
        session.add_all([movie, book])
        # The empty-workspace snapshot has usually created the milestone rewards first;
        # keep the two demo wishes at the front instead of interleaving on equal positions.
        milestones = (await session.scalars(select(Reward).where(
            Reward.owner_id == owner_id, Reward.streak_target.is_not(None)))).all()
        for index, step in enumerate(tracker.MILESTONES):
            row = next((reward for reward in milestones if reward.streak_target == step), None)
            if row is not None:
                row.position = index + 2

        words = Task(
            name="背 20 个单词", description="演示任务：每天 20 个，坚持 21 天。",
            unit="个", target=21, daily_quota=20, priority="high", position=0,
            owner_id=owner_id, created_at=created,
            schedules=[TaskSchedule(starts_on=day - timedelta(days=10), enabled=True,
                                    mode="daily", weekdays=[], weekly_target=None)],
        )
        reading = Task(
            name="读《原子习惯》25 页", description="演示任务：每天 25 页，周日休息。",
            unit="页", target=150, daily_plan=[25, 25, 25, 0, 25, 25, 25],
            plan_start_date=day - timedelta(days=2), priority="medium", position=1,
            reward_id=movie.id, owner_id=owner_id, created_at=created,
            schedules=[TaskSchedule(starts_on=day - timedelta(days=10), enabled=True,
                                    mode="daily", weekdays=[], weekly_target=None)],
        )
        water = Task(
            name="每天喝 8 杯水", description="演示任务：今天还差 3 杯。",
            unit="杯", target=8, daily_goal=8, priority="low", position=2,
            owner_id=owner_id, created_at=created,
            schedules=[TaskSchedule(starts_on=day - timedelta(days=10), enabled=False,
                                    mode="daily", weekdays=[], weekly_target=None)],
        )
        running = Task(
            name="本周跑步 3 次", description="演示任务：每周跑 3 次，灵活安排。",
            unit="次", target=12, daily_quota=1, priority="medium", position=3,
            owner_id=owner_id, created_at=created,
            schedules=[TaskSchedule(starts_on=day - timedelta(days=10), enabled=True,
                                    mode="weekly", weekdays=[], weekly_target=3)],
        )
        course = Task(
            name="TypeScript 进阶", description="演示任务：已学 3 节，共 8 节。",
            unit="节", target=8, priority="medium", position=4, reward_id=book.id,
            owner_id=owner_id, created_at=created,
            course_items=[
                {"name": "01 类型系统", "done": True, "done_date": (day - timedelta(days=3)).isoformat()},
                {"name": "02 泛型", "done": True, "done_date": (day - timedelta(days=2)).isoformat()},
                {"name": "03 联合类型", "done": True, "done_date": (day - timedelta(days=1)).isoformat()},
                {"name": "04 类型收窄", "done": False, "done_date": None},
                {"name": "05 工具类型", "done": False, "done_date": None},
                {"name": "06 模块解析", "done": False, "done_date": None},
                {"name": "07 声明文件", "done": False, "done_date": None},
                {"name": "08 工程实践", "done": False, "done_date": None},
            ],
            schedules=[TaskSchedule(starts_on=day - timedelta(days=10), enabled=False,
                                    mode="daily", weekdays=[], weekly_target=None)],
        )
        tidy = Task(
            name="整理书桌", description="演示任务：今天已完成。",
            unit="次", target=1, priority="low", position=5,
            owner_id=owner_id, created_at=created,
            schedules=[TaskSchedule(starts_on=day - timedelta(days=10), enabled=False,
                                    mode="daily", weekdays=[], weekly_target=None)],
        )
        session.add_all([words, reading, water, running, course, tidy])
        await session.flush()

        records = [
            _record(words, day, 8),
            *[_record(words, day - timedelta(days=offset), 20) for offset in range(1, 7)],
            _record(reading, day, 10),
            _record(reading, day - timedelta(days=1), 25),
            _record(reading, day - timedelta(days=2), 25),
            _record(water, day, 5),
            _record(tidy, day, 1),
        ]
        if monday < day:
            records.append(_record(running, monday, 1))
        session.add_all(records)
        await session.flush()
        return await tracker.snapshot(session, owner_id)
