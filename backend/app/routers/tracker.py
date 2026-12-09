from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_owner_id
from app.database import get_session
from app.schemas import CourseUpdate, DayPlanUpdate, HistoryResponse, MutationResponse, ProgressDecrement, ProgressRecordCreate, ProgressRecordDays, ProgressRecordList, ProgressRecordPatch, Reorder, RewardCreate, RewardPatch, TaskCreate, TaskPatch, UndoRequest
from app.services import tracker, categories, demo
from app.schemas import CategoryAssign, CategoryCreate, CategoryPatch


router = APIRouter(prefix='/api', tags=['tracking'])
Session = Annotated[AsyncSession, Depends(get_session)]
OwnerId = Annotated[str, Depends(get_owner_id)]


@router.get('/categories', response_model=MutationResponse)
async def category_state(session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.snapshot(session, owner_id)


@router.post('/categories', response_model=MutationResponse, status_code=201)
async def create_category(body: CategoryCreate, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await categories.create(session, owner_id, body)


@router.post('/categories/reorder', response_model=MutationResponse)
async def reorder_categories(body: Reorder, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await categories.reorder(session, owner_id, body.ids)


@router.patch('/categories/{category_id}', response_model=MutationResponse)
async def edit_category(category_id: UUID, body: CategoryPatch, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await categories.edit(session, owner_id, category_id, body)


@router.delete('/categories/{category_id}', response_model=MutationResponse)
async def remove_category(category_id: UUID, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await categories.remove(session, owner_id, category_id)


@router.put('/tasks/{task_id}/category', response_model=MutationResponse)
async def assign_category(task_id: UUID, body: CategoryAssign, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await categories.assign(session, owner_id, task_id, body.category_id)


@router.get('/state', response_model=MutationResponse)
@router.get('/tasks', response_model=MutationResponse)
@router.get('/rewards', response_model=MutationResponse)
@router.get('/day-plan', response_model=MutationResponse)
async def state(session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.snapshot(session, owner_id)


@router.post('/guest/demo', response_model=MutationResponse)
async def seed_guest_demo(session: Session, owner_id: OwnerId):
    """Fill a brand-new guest workspace with editable example tasks."""
    return await demo.seed_guest_demo(session, owner_id)


@router.put('/day-plan', response_model=MutationResponse)
async def set_day_plan(body: DayPlanUpdate, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.set_day_plan(session, owner_id, body)


@router.get('/history', response_model=HistoryResponse)
async def history(session: Session, owner_id: OwnerId,
                  month: str | None = Query(default=None, pattern=r'^\d{4}-\d{2}$'),
                  week_of: date | None = Query(default=None)):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.history(session, owner_id, month, week_of)


@router.post('/tasks', response_model=MutationResponse, status_code=201)
async def create_task(body: TaskCreate, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.create_task(session, owner_id, body)


@router.post('/tasks/reorder', response_model=MutationResponse)
async def reorder_tasks(body: Reorder, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.reorder_tasks(session, owner_id, body.ids)


@router.post('/tasks/undo', response_model=MutationResponse)
async def undo_task(body: UndoRequest, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.undo_task(session, owner_id, body.token)


@router.patch('/tasks/{task_id}', response_model=MutationResponse)
async def update_task(task_id: UUID, body: TaskPatch, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.update_task(session, owner_id, task_id, body)


@router.post('/tasks/{task_id}/archive', response_model=MutationResponse)
async def archive_task(task_id: UUID, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.archive_task(session, owner_id, task_id)


@router.post('/tasks/{task_id}/restore', response_model=MutationResponse)
async def restore_task(task_id: UUID, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.archive_task(session, owner_id, task_id, restore=True)


@router.post('/tasks/{task_id}/progress', response_model=MutationResponse)
@router.post('/tasks/{task_id}/daily', response_model=MutationResponse)
@router.post('/tasks/{task_id}/daily/undo', response_model=MutationResponse)
async def retired_progress(task_id: UUID, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.retired_progress_endpoint(session, owner_id, task_id)


@router.get('/tasks/{task_id}/records', response_model=ProgressRecordList)
async def records(task_id: UUID, session: Session, owner_id: OwnerId,
                  offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=100),
                  day: date | None = Query(default=None), undated: bool = Query(default=False)):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.list_records(session, owner_id, task_id, offset, limit, day, undated)


@router.get('/tasks/{task_id}/record-days', response_model=ProgressRecordDays)
async def record_days(task_id: UUID, session: Session, owner_id: OwnerId,
                      offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=100),
                      before: date | None = Query(default=None), day: date | None = Query(default=None)):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.list_record_days(session, owner_id, task_id, offset, limit, before, day)


@router.post('/tasks/{task_id}/records', response_model=MutationResponse, status_code=201)
async def create_record(task_id: UUID, body: ProgressRecordCreate, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.create_record(session, owner_id, task_id, body)


@router.patch('/tasks/{task_id}/records/{record_id}', response_model=MutationResponse)
async def update_record(task_id: UUID, record_id: UUID, body: ProgressRecordPatch, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.update_record(session, owner_id, task_id, record_id, body)


@router.post('/tasks/{task_id}/decrement', response_model=MutationResponse)
async def decrement_progress(task_id: UUID, body: ProgressDecrement, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.decrement_progress(session, owner_id, task_id, body.request_id)


@router.delete('/tasks/{task_id}/records/{record_id}', response_model=MutationResponse)
async def revoke_record(task_id: UUID, record_id: UUID, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.revoke_record(session, owner_id, task_id, record_id)


@router.post('/tasks/{task_id}/course', response_model=MutationResponse)
async def set_course(task_id: UUID, body: CourseUpdate, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.set_course(session, owner_id, task_id, body)


@router.delete('/tasks/{task_id}', response_model=MutationResponse)
async def delete_task(task_id: UUID, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.delete_task(session, owner_id, task_id)


@router.post('/rewards', response_model=MutationResponse, status_code=201)
async def create_reward(body: RewardCreate, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.create_reward(session, owner_id, body)


@router.post('/rewards/reorder', response_model=MutationResponse)
async def reorder_rewards(body: Reorder, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.reorder_rewards(session, owner_id, body.ids)


@router.patch('/rewards/{reward_id}', response_model=MutationResponse)
async def update_reward(reward_id: UUID, body: RewardPatch, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.update_reward(session, owner_id, reward_id, body)


@router.delete('/rewards/{reward_id}', response_model=MutationResponse)
async def delete_reward(reward_id: UUID, session: Session, owner_id: OwnerId):
    async with tracker.owner_transaction(session, owner_id):
        return await tracker.delete_reward(session, owner_id, reward_id)
