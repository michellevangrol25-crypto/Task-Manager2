from fastapi import FastAPI, APIRouter, HTTPException, Depends, BackgroundTasks, WebSocket, WebSocketDisconnect
from fastapi.websockets import WebSocketState
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Set
import uuid
from datetime import datetime, timedelta
from enum import Enum
import json
import asyncio

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI(title="Task & Calendar Organizer", version="1.0.0")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# WebSocket connection manager for real-time updates
class ConnectionManager:
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)
        print(f"WebSocket connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)
        print(f"WebSocket disconnected. Total connections: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        if not self.active_connections:
            return
        
        message_str = json.dumps(message)
        disconnected = set()
        
        for connection in self.active_connections:
            try:
                if connection.client_state == WebSocketState.CONNECTED:
                    await connection.send_text(message_str)
                else:
                    disconnected.add(connection)
            except Exception as e:
                print(f"Error sending WebSocket message: {e}")
                disconnected.add(connection)
        
        # Remove disconnected connections
        for conn in disconnected:
            self.active_connections.discard(conn)

manager = ConnectionManager()

# Define Enums for categories
class DifficultyLevel(str, Enum):
    EASY = "easy"
    MIDDLE = "middle"
    HARD = "hard"

class Priority(str, Enum):
    A = "A"
    B = "B"
    C = "C"

class TimeEstimate(str, Enum):
    SHORT = "short_time"
    MEDIUM = "medium_time"
    LONG = "long_time"

class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

class DeadlineStatus(str, Enum):
    NO_DEADLINE = "no_deadline"
    SAFE = "safe"           # More than 2 days remaining
    DUE_SOON = "due_soon"   # 1-2 days remaining
    DUE_TODAY = "due_today" # Due today
    OVERDUE = "overdue"     # Past deadline

class RecurrenceType(str, Enum):
    NONE = "none"
    DAILY = "daily"
    EVERY_TWO_DAYS = "every_two_days"
    WEEKLY = "weekly"
    EVERY_TWO_WEEKS = "every_two_weeks"
    MONTHLY = "monthly"
    EVERY_THREE_MONTHS = "every_three_months"
    EVERY_SIX_MONTHS = "every_six_months"
    YEARLY = "yearly"

# Define Models
class TaskBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)
    difficulty: DifficultyLevel = Field(default=DifficultyLevel.MIDDLE)
    priority: Priority = Field(default=Priority.B)
    time_estimate: TimeEstimate = Field(default=TimeEstimate.MEDIUM)
    status: TaskStatus = Field(default=TaskStatus.PENDING)
    due_date: Optional[datetime] = None
    location: Optional[str] = Field(None, max_length=500)
    tags: Optional[str] = Field(None, max_length=500)  # comma-separated tags
    recurrence: RecurrenceType = Field(default=RecurrenceType.NONE)
    recurrence_end_date: Optional[datetime] = None

class Task(TaskBase):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    calendar_event_id: Optional[str] = None
    last_synced: Optional[datetime] = None
    parent_task_id: Optional[str] = None  # For recurring task instances
    is_recurring_instance: bool = Field(default=False)
    next_due_date: Optional[datetime] = None  # For the next occurrence

class TaskCreate(TaskBase):
    pass

class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)
    difficulty: Optional[DifficultyLevel] = None
    priority: Optional[Priority] = None
    time_estimate: Optional[TimeEstimate] = None
    status: Optional[TaskStatus] = None
    due_date: Optional[datetime] = None
    location: Optional[str] = Field(None, max_length=500)
    tags: Optional[str] = Field(None, max_length=500)
    recurrence: Optional[RecurrenceType] = None
    recurrence_end_date: Optional[datetime] = None

class GoogleAuthConfig(BaseModel):
    client_id: str
    client_secret: str
    redirect_uri: str = "http://localhost:8001/api/auth/callback"

# Google Calendar integration models
class CalendarSync(BaseModel):
    enabled: bool = False
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None

# Piggy Bank and Rewards models
class Reward(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=500)
    created_at: datetime = Field(default_factory=datetime.utcnow)

class RewardCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=500)

class PiggyBank(BaseModel):
    id: str = Field(default="main_piggy_bank")
    total_points: int = Field(default=0)
    current_milestone_points: int = Field(default=0)  # Points towards next reward (0-14)
    points_per_milestone: int = Field(default=15)
    total_rewards_earned: int = Field(default=0)
    last_updated: datetime = Field(default_factory=datetime.utcnow)

class RewardHistory(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    reward_id: str
    reward_name: str
    reward_description: Optional[str] = None
    points_milestone: int  # Which 15-point milestone this was for
    earned_at: datetime = Field(default_factory=datetime.utcnow)

# Deadline helper functions
def calculate_deadline_status(due_date: Optional[datetime]) -> DeadlineStatus:
    """Calculate deadline status based on due date"""
    if not due_date:
        return DeadlineStatus.NO_DEADLINE
    
    now = datetime.utcnow()
    time_diff = due_date - now
    
    if time_diff.total_seconds() < 0:  # Past deadline
        return DeadlineStatus.OVERDUE
    elif time_diff.total_seconds() < 86400:  # Less than 24 hours (due today)
        return DeadlineStatus.DUE_TODAY
    elif time_diff.total_seconds() < 172800:  # Less than 48 hours (due soon)
        return DeadlineStatus.DUE_SOON
    else:
        return DeadlineStatus.SAFE

def get_deadline_priority_score(due_date: Optional[datetime]) -> int:
    """Get numerical priority score for sorting by deadline urgency"""
    if not due_date:
        return 1000  # Low priority for tasks without deadlines
    
    status = calculate_deadline_status(due_date)
    priority_map = {
        DeadlineStatus.OVERDUE: 1,
        DeadlineStatus.DUE_TODAY: 2,
        DeadlineStatus.DUE_SOON: 3,
        DeadlineStatus.SAFE: 4,
        DeadlineStatus.NO_DEADLINE: 5
    }
    return priority_map.get(status, 5)

def format_time_remaining(due_date: Optional[datetime]) -> str:
    """Format time remaining until deadline"""
    if not due_date:
        return "No deadline"
    
    now = datetime.utcnow()
    time_diff = due_date - now
    
    if time_diff.total_seconds() < 0:
        # Overdue
        overdue_time = abs(time_diff.total_seconds())
        if overdue_time < 3600:  # Less than 1 hour
            return f"Overdue by {int(overdue_time / 60)} minutes"
        elif overdue_time < 86400:  # Less than 1 day
            return f"Overdue by {int(overdue_time / 3600)} hours"
        else:
            return f"Overdue by {int(overdue_time / 86400)} days"
    else:
        # Future deadline
        remaining_time = time_diff.total_seconds()
        if remaining_time < 3600:  # Less than 1 hour
            return f"{int(remaining_time / 60)} minutes remaining"
        elif remaining_time < 86400:  # Less than 1 day
            return f"{int(remaining_time / 3600)} hours remaining"
        else:
            return f"{int(remaining_time / 86400)} days remaining"

# Points and rewards helper functions
def calculate_task_points(difficulty: DifficultyLevel) -> int:
    """Calculate points awarded based on task difficulty"""
    points_map = {
        DifficultyLevel.EASY: 1,
        DifficultyLevel.MIDDLE: 2,
        DifficultyLevel.HARD: 3
    }
    return points_map.get(difficulty, 1)

async def get_or_create_piggy_bank() -> PiggyBank:
    """Get existing piggy bank or create new one"""
    existing = await db.piggy_bank.find_one({"id": "main_piggy_bank"})
    if existing:
        return PiggyBank(**existing)
    
    # Create new piggy bank
    new_bank = PiggyBank()
    await db.piggy_bank.insert_one(new_bank.dict())
    return new_bank

async def award_points_for_task(difficulty: DifficultyLevel) -> dict:
    """Award points for completing a task and check for rewards"""
    points = calculate_task_points(difficulty)
    bank = await get_or_create_piggy_bank()
    
    # Update points
    old_milestone_points = bank.current_milestone_points
    bank.total_points += points
    bank.current_milestone_points += points
    bank.last_updated = datetime.utcnow()
    
    result = {
        "points_awarded": points,
        "total_points": bank.total_points,
        "current_milestone_points": bank.current_milestone_points,
        "reward_earned": False,
        "reward": None
    }
    
    # Check if milestone reached (15 points)
    if bank.current_milestone_points >= bank.points_per_milestone:
        # Get available rewards
        rewards = await db.rewards.find().to_list(100)
        
        if rewards:
            # Select random reward
            import random
            selected_reward = random.choice(rewards)
            
            # Create reward history entry
            reward_history = RewardHistory(
                reward_id=selected_reward["id"],
                reward_name=selected_reward["name"],
                reward_description=selected_reward.get("description"),
                points_milestone=bank.total_rewards_earned + 1
            )
            
            await db.reward_history.insert_one(reward_history.dict())
            
            # Update bank
            bank.current_milestone_points -= bank.points_per_milestone
            bank.total_rewards_earned += 1
            
            result.update({
                "reward_earned": True,
                "reward": {
                    "name": selected_reward["name"],
                    "description": selected_reward.get("description"),
                    "milestone": bank.total_rewards_earned
                },
                "current_milestone_points": bank.current_milestone_points
            })
        else:
            # No rewards configured, just reset milestone
            bank.current_milestone_points -= bank.points_per_milestone
            result.update({
                "reward_earned": True,
                "reward": {
                    "name": "Milestone Reached!",
                    "description": "You've earned 15 points! Add some custom rewards to get surprise awards.",
                    "milestone": bank.total_rewards_earned + 1
                },
                "current_milestone_points": bank.current_milestone_points
            })
            bank.total_rewards_earned += 1
    
    # Save updated bank
    await db.piggy_bank.replace_one({"id": "main_piggy_bank"}, bank.dict(), upsert=True)
    
    return result

# Recurring task helper functions
def calculate_next_due_date(current_date: datetime, recurrence: RecurrenceType) -> Optional[datetime]:
    """Calculate the next due date based on recurrence type"""
    if recurrence == RecurrenceType.NONE:
        return None
    
    recurrence_map = {
        RecurrenceType.DAILY: lambda d: d + timedelta(days=1),
        RecurrenceType.EVERY_TWO_DAYS: lambda d: d + timedelta(days=2),
        RecurrenceType.WEEKLY: lambda d: d + timedelta(weeks=1),
        RecurrenceType.EVERY_TWO_WEEKS: lambda d: d + timedelta(weeks=2),
        RecurrenceType.MONTHLY: lambda d: d + timedelta(days=30),  # Approximate
        RecurrenceType.EVERY_THREE_MONTHS: lambda d: d + timedelta(days=90),  # Approximate
        RecurrenceType.EVERY_SIX_MONTHS: lambda d: d + timedelta(days=180),  # Approximate
        RecurrenceType.YEARLY: lambda d: d + timedelta(days=365)  # Approximate
    }
    
    calculator = recurrence_map.get(recurrence)
    return calculator(current_date) if calculator else None

def get_recurrence_label(recurrence: RecurrenceType) -> str:
    """Get human-readable label for recurrence type"""
    labels = {
        RecurrenceType.NONE: "No recurrence",
        RecurrenceType.DAILY: "Every day",
        RecurrenceType.EVERY_TWO_DAYS: "Every 2 days",
        RecurrenceType.WEEKLY: "Every week",
        RecurrenceType.EVERY_TWO_WEEKS: "Every 2 weeks",
        RecurrenceType.MONTHLY: "Every month",
        RecurrenceType.EVERY_THREE_MONTHS: "Every 3 months",
        RecurrenceType.EVERY_SIX_MONTHS: "Every 6 months",
        RecurrenceType.YEARLY: "Every year"
    }
    return labels.get(recurrence, "Unknown")

async def create_next_recurring_task(original_task: Task) -> Optional[Task]:
    """Create the next instance of a recurring task"""
    if original_task.recurrence == RecurrenceType.NONE or not original_task.due_date:
        return None
    
    next_due = calculate_next_due_date(original_task.due_date, original_task.recurrence)
    if not next_due:
        return None
    
    # Check if we're past the recurrence end date
    if original_task.recurrence_end_date and next_due > original_task.recurrence_end_date:
        return None
    
    # Create new task instance
    next_task_data = original_task.dict()
    next_task_data.update({
        'id': str(uuid.uuid4()),
        'due_date': next_due,
        'status': TaskStatus.PENDING,
        'created_at': datetime.utcnow(),
        'updated_at': datetime.utcnow(),
        'calendar_event_id': None,
        'last_synced': None,
        'parent_task_id': original_task.parent_task_id or original_task.id,
        'is_recurring_instance': True,
        'next_due_date': calculate_next_due_date(next_due, original_task.recurrence)
    })
    
    next_task = Task(**next_task_data)
    return next_task

# WebSocket endpoint for real-time updates
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive and listen for client messages
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(websocket)

# Helper function to broadcast task updates
async def broadcast_task_update(action: str, task: Task, additional_data: dict = None):
    """Broadcast task updates to all connected clients"""
    message = {
        "type": "task_update",
        "action": action,  # "created", "updated", "deleted", "points_awarded"
        "task": task.dict() if task else None,
        "timestamp": datetime.utcnow().isoformat()
    }
    
    if additional_data:
        message.update(additional_data)
    
    await manager.broadcast(message)

# Task API endpoints
@api_router.post("/tasks", response_model=Task)
async def create_task(task_data: TaskCreate):
    """Create a new task"""
    task_dict = task_data.dict()
    task = Task(**task_dict)
    
    # Calculate next due date for recurring tasks
    if task.recurrence != RecurrenceType.NONE and task.due_date:
        task.next_due_date = calculate_next_due_date(task.due_date, task.recurrence)
    
    # Insert into database
    result = await db.tasks.insert_one(task.dict())
    if not result.inserted_id:
        raise HTTPException(status_code=500, detail="Failed to create task")
    
    # Broadcast task creation to all connected clients
    await broadcast_task_update("created", task)
    
    return task

@api_router.get("/tasks", response_model=List[Task])
async def get_tasks(
    skip: int = 0,
    limit: int = 100,
    difficulty: Optional[DifficultyLevel] = None,
    priority: Optional[Priority] = None,
    time_estimate: Optional[TimeEstimate] = None,
    status: Optional[TaskStatus] = None,
    search: Optional[str] = None,
    deadline_status: Optional[DeadlineStatus] = None,
    sort_by_deadline: bool = False
):
    """Get tasks with optional filtering"""
    # Build filter query
    filter_query = {}
    
    if difficulty:
        filter_query["difficulty"] = difficulty
    if priority:
        filter_query["priority"] = priority
    if time_estimate:
        filter_query["time_estimate"] = time_estimate
    if status:
        filter_query["status"] = status
    
    # Add search functionality
    if search:
        filter_query["$or"] = [
            {"title": {"$regex": search, "$options": "i"}},
            {"description": {"$regex": search, "$options": "i"}},
            {"tags": {"$regex": search, "$options": "i"}}
        ]
    
    # Execute query with sorting
    if sort_by_deadline:
        tasks = await db.tasks.find(filter_query).skip(skip).limit(limit).to_list(limit)
        # Sort by deadline urgency
        tasks.sort(key=lambda t: get_deadline_priority_score(t.get('due_date')))
    else:
        tasks = await db.tasks.find(filter_query).skip(skip).limit(limit).sort("created_at", -1).to_list(limit)
    
    task_objects = [Task(**task) for task in tasks]
    
    # Filter by deadline status if specified
    if deadline_status:
        filtered_tasks = []
        for task in task_objects:
            task_deadline_status = calculate_deadline_status(task.due_date)
            if task_deadline_status == deadline_status:
                filtered_tasks.append(task)
        return filtered_tasks
    
    return task_objects

# Recurring tasks endpoints (must be before generic {task_id} route)
@api_router.get("/tasks/recurring", response_model=List[Task])
async def get_recurring_tasks():
    """Get all recurring tasks (parent tasks, not instances)"""
    recurring_tasks = await db.tasks.find({
        "recurrence": {"$ne": "none"},
        "is_recurring_instance": {"$ne": True}
    }).to_list(100)
    
    return [Task(**task) for task in recurring_tasks]

@api_router.get("/tasks/recurring/{parent_id}/instances", response_model=List[Task])
async def get_recurring_task_instances(parent_id: str):
    """Get all instances of a recurring task"""
    instances = await db.tasks.find({
        "$or": [
            {"parent_task_id": parent_id},
            {"id": parent_id}
        ]
    }).sort("due_date", 1).to_list(100)
    
    return [Task(**task) for task in instances]

@api_router.get("/tasks/{task_id}", response_model=Task)
async def get_task(task_id: str):
    """Get a specific task"""
    task = await db.tasks.find_one({"id": task_id})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return Task(**task)

@api_router.put("/tasks/{task_id}", response_model=Task)
async def update_task(task_id: str, task_update: TaskUpdate):
    """Update a task"""
    # Get existing task
    existing_task = await db.tasks.find_one({"id": task_id})
    if not existing_task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    existing_task_obj = Task(**existing_task)
    
    # Update only provided fields
    update_data = task_update.dict(exclude_unset=True)
    update_data["updated_at"] = datetime.utcnow()
    
    # Award points if task is being completed
    points_result = None
    if (task_update.status == TaskStatus.COMPLETED and 
        existing_task_obj.status != TaskStatus.COMPLETED):
        
        points_result = await award_points_for_task(existing_task_obj.difficulty)
    
    # If task is being marked as completed and it's recurring, create next instance
    if (task_update.status == TaskStatus.COMPLETED and 
        existing_task_obj.recurrence != RecurrenceType.NONE and
        existing_task_obj.due_date and
        not existing_task_obj.is_recurring_instance):
        
        # Create next recurring task
        next_task = await create_next_recurring_task(existing_task_obj)
        if next_task:
            await db.tasks.insert_one(next_task.dict())
    
    # Recalculate next due date if recurrence settings changed
    if 'recurrence' in update_data or 'due_date' in update_data:
        current_task = Task(**existing_task)
        new_recurrence = update_data.get('recurrence', current_task.recurrence)
        new_due_date = update_data.get('due_date', current_task.due_date)
        
        if new_recurrence != RecurrenceType.NONE and new_due_date:
            update_data['next_due_date'] = calculate_next_due_date(new_due_date, new_recurrence)
        else:
            update_data['next_due_date'] = None
    
    # Update in database
    result = await db.tasks.update_one(
        {"id": task_id},
        {"$set": update_data}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Return updated task
    updated_task = await db.tasks.find_one({"id": task_id})
    updated_task_obj = Task(**updated_task)
    
    # Broadcast task update to all connected clients
    broadcast_data = {}
    if points_result:
        broadcast_data["points_awarded"] = points_result
    
    await broadcast_task_update("updated", updated_task_obj, broadcast_data)
    
    return updated_task_obj

@api_router.delete("/tasks/{task_id}")
async def delete_task(task_id: str):
    """Delete a task - handles recurring tasks intelligently"""
    # Get the task before deletion
    task_doc = await db.tasks.find_one({"id": task_id})
    if not task_doc:
        raise HTTPException(status_code=404, detail="Task not found")
    
    task = Task(**task_doc)
    
    # Check if this is a recurring task
    if task.recurrence != RecurrenceType.NONE and not task.is_recurring_instance:
        # This is a main recurring task - mark it as cancelled instead of deleting
        # This preserves the recurring pattern while stopping future instances
        await db.tasks.update_one(
            {"id": task_id},
            {"$set": {"status": TaskStatus.CANCELLED, "updated_at": datetime.utcnow()}}
        )
        
        # Also cancel all future instances of this recurring task
        await db.tasks.update_many(
            {"parent_task_id": task_id, "status": {"$in": ["pending", "in_progress"]}},
            {"$set": {"status": TaskStatus.CANCELLED, "updated_at": datetime.utcnow()}}
        )
        
        message = "Recurring task cancelled - no future instances will be created"
        action = "cancelled"
        
    elif task.is_recurring_instance:
        # This is an instance of a recurring task - delete this occurrence only
        # The next occurrence will still be generated when the parent task creates it
        result = await db.tasks.delete_one({"id": task_id})
        
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Task instance not found")
        
        message = "Task instance deleted - next occurrence will be generated as scheduled"
        action = "deleted"
        
    else:
        # This is a regular non-recurring task - delete normally
        result = await db.tasks.delete_one({"id": task_id})
        
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Task not found")
        
        message = "Task deleted successfully"
        action = "deleted"
    
    # Broadcast task deletion/cancellation to all connected clients
    await broadcast_task_update(action, task)
    
    return {"message": message, "action": action, "task_type": "recurring" if task.recurrence != RecurrenceType.NONE else "regular"}

# Stats endpoint for dashboard
@api_router.get("/tasks/stats/summary")
async def get_task_stats():
    """Get task statistics for dashboard"""
    pipeline = [
        {
            "$group": {
                "_id": None,
                "total_tasks": {"$sum": 1},
                "completed_tasks": {
                    "$sum": {"$cond": [{"$eq": ["$status", "completed"]}, 1, 0]}
                },
                "pending_tasks": {
                    "$sum": {"$cond": [{"$eq": ["$status", "pending"]}, 1, 0]}
                },
                "in_progress_tasks": {
                    "$sum": {"$cond": [{"$eq": ["$status", "in_progress"]}, 1, 0]}
                }
            }
        }
    ]
    
    result = await db.tasks.aggregate(pipeline).to_list(1)
    stats = result[0] if result else {
        "total_tasks": 0,
        "completed_tasks": 0,
        "pending_tasks": 0,
        "in_progress_tasks": 0
    }
    
    # Remove the _id field
    if "_id" in stats:
        del stats["_id"]
    
    return stats

# Category breakdown endpoint
@api_router.get("/tasks/stats/categories")
async def get_category_stats():
    """Get breakdown by categories"""
    difficulty_stats = await db.tasks.aggregate([
        {"$group": {"_id": "$difficulty", "count": {"$sum": 1}}}
    ]).to_list(10)
    
    priority_stats = await db.tasks.aggregate([
        {"$group": {"_id": "$priority", "count": {"$sum": 1}}}
    ]).to_list(10)
    
    time_stats = await db.tasks.aggregate([
        {"$group": {"_id": "$time_estimate", "count": {"$sum": 1}}}
    ]).to_list(10)
    
    recurrence_stats = await db.tasks.aggregate([
        {"$group": {"_id": "$recurrence", "count": {"$sum": 1}}}
    ]).to_list(15)
    
    return {
        "difficulty": {item["_id"]: item["count"] for item in difficulty_stats},
        "priority": {item["_id"]: item["count"] for item in priority_stats},
        "time_estimate": {item["_id"]: item["count"] for item in time_stats},
        "recurrence": {item["_id"]: item["count"] for item in recurrence_stats}
    }

# Recurring tasks endpoints
@api_router.get("/tasks/recurring", response_model=List[Task])
async def get_recurring_tasks():
    """Get all recurring tasks (parent tasks, not instances)"""
    recurring_tasks = await db.tasks.find({
        "recurrence": {"$ne": "none"},
        "is_recurring_instance": {"$ne": True}
    }).to_list(100)
    
    return [Task(**task) for task in recurring_tasks]

@api_router.get("/tasks/recurring/{parent_id}/instances", response_model=List[Task])
async def get_recurring_task_instances(parent_id: str):
    """Get all instances of a recurring task"""
    instances = await db.tasks.find({
        "$or": [
            {"parent_task_id": parent_id},
            {"id": parent_id}
        ]
    }).sort("due_date", 1).to_list(100)
    
    return [Task(**task) for task in instances]

async def check_and_generate_recurring_tasks():
    """Background task to automatically generate recurring task instances"""
    try:
        # Find all active recurring tasks (not cancelled, not instances)
        recurring_tasks = await db.tasks.find({
            "recurrence": {"$ne": "none"},
            "is_recurring_instance": {"$ne": True},
            "status": {"$ne": "cancelled"}
        }).to_list(100)
        
        for task_doc in recurring_tasks:
            task = Task(**task_doc)
            
            # Check if we need to generate the next instance
            if task.next_due_date and task.next_due_date <= datetime.utcnow():
                # Check if next instance already exists
                existing_instance = await db.tasks.find_one({
                    "parent_task_id": task.id,
                    "due_date": task.next_due_date
                })
                
                if not existing_instance:
                    # Generate next instance
                    next_task = await create_next_recurring_task(task)
                    if next_task:
                        await db.tasks.insert_one(next_task.dict())
                        
                        # Update the parent task with the new next_due_date
                        new_next_due = calculate_next_due_date(next_task.due_date, task.recurrence)
                        await db.tasks.update_one(
                            {"id": task.id},
                            {"$set": {"next_due_date": new_next_due, "updated_at": datetime.utcnow()}}
                        )
                        
                        # Broadcast new recurring task instance
                        await broadcast_task_update("recurring_generated", next_task)
                        
                        print(f"Generated recurring task instance: {next_task.title} due {next_task.due_date}")
    
    except Exception as e:
        print(f"Error in recurring task generation: {e}")

async def start_background_tasks():
    """Start background task scheduler"""
    while True:
        await check_and_generate_recurring_tasks()
        await asyncio.sleep(300)  # Check every 5 minutes

# Add startup event to start background tasks
@app.on_event("startup")
async def startup_event():
    """Start background processes on app startup"""
    asyncio.create_task(start_background_tasks())
    print("Started background task scheduler for recurring tasks")

@api_router.post("/tasks/recurring/{task_id}/generate-next")
async def manually_generate_next_recurring_task(task_id: str):
    """Manually generate the next instance of a recurring task"""
    task = await db.tasks.find_one({"id": task_id})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    task_obj = Task(**task)
    next_task = await create_next_recurring_task(task_obj)
    
    if not next_task:
        raise HTTPException(status_code=400, detail="Cannot generate next task (no recurrence or past end date)")
    
    result = await db.tasks.insert_one(next_task.dict())
    if not result.inserted_id:
        raise HTTPException(status_code=500, detail="Failed to create next task")
    
    return {
        "message": "Next recurring task created successfully",
        "next_task": next_task,
        "next_due_date": next_task.due_date.isoformat() if next_task.due_date else None
    }

# Google Calendar integration
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Google Calendar OAuth flow
@api_router.get("/auth/google")
async def initiate_google_auth():
    """Initiate Google OAuth2 flow for Calendar access"""
    # For demo purposes, return setup instructions
    return {
        "message": "Google Calendar Integration Setup",
        "instructions": [
            "1. Go to Google Cloud Console (https://console.cloud.google.com/)",
            "2. Create a new project or select existing one",
            "3. Enable Google Calendar API",
            "4. Create OAuth2 credentials (Web application)",
            "5. Add redirect URI: https://organizeplus-10.preview.emergentagent.com/api/auth/callback",
            "6. Use the setup endpoint to configure your credentials"
        ],
        "setup_endpoint": "/api/calendar/setup"
    }

@api_router.post("/calendar/setup")
async def setup_google_calendar(config: GoogleAuthConfig):
    """Setup Google Calendar with OAuth credentials"""
    try:
        # Validate credentials format
        if not config.client_id or not config.client_secret:
            raise HTTPException(status_code=400, detail="Client ID and Client Secret are required")
        
        # Store configuration
        calendar_config = CalendarSync(
            enabled=True,
            client_id=config.client_id,
            client_secret=config.client_secret
        )
        
        await db.calendar_config.replace_one(
            {},
            calendar_config.dict(),
            upsert=True
        )
        
        # Generate OAuth2 URL
        from urllib.parse import urlencode
        
        oauth_params = {
            'client_id': config.client_id,
            'redirect_uri': config.redirect_uri,
            'scope': 'https://www.googleapis.com/auth/calendar',
            'response_type': 'code',
            'access_type': 'offline',
            'prompt': 'consent'
        }
        
        auth_url = 'https://accounts.google.com/o/oauth2/auth?' + urlencode(oauth_params)
        
        return {
            "message": "Calendar configuration saved successfully",
            "auth_url": auth_url,
            "next_step": "Visit the auth_url to complete OAuth2 flow"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Setup failed: {str(e)}")

@api_router.get("/auth/callback")
async def google_auth_callback(code: str):
    """Handle Google OAuth2 callback"""
    try:
        # Get stored config
        config = await db.calendar_config.find_one({})
        if not config:
            raise HTTPException(status_code=400, detail="Calendar not configured")
        
        # Exchange code for tokens (simplified - in production use proper OAuth2 flow)
        return {
            "message": "OAuth callback received",
            "code": code[:10] + "..." if len(code) > 10 else code,
            "status": "Use this code to complete the integration manually",
            "instruction": "In a real implementation, this would exchange the code for access tokens"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Auth callback failed: {str(e)}")

@api_router.get("/calendar/status")
async def get_calendar_status():
    """Get Google Calendar integration status"""
    config = await db.calendar_config.find_one({})
    
    if not config:
        return {
            "enabled": False,
            "configured": False,
            "authenticated": False,
            "message": "Calendar integration not set up"
        }
    
    return {
        "enabled": config.get("enabled", False),
        "configured": bool(config.get("client_id") and config.get("client_secret")),
        "authenticated": bool(config.get("access_token")),
        "client_id_preview": config.get("client_id", "")[:20] + "..." if config.get("client_id") else None
    }

@api_router.post("/calendar/sync")
async def sync_with_calendar():
    """Manually trigger calendar synchronization"""
    try:
        config = await db.calendar_config.find_one({})
        if not config or not config.get("enabled"):
            raise HTTPException(status_code=400, detail="Calendar integration not configured")
        
        # Get tasks with due dates for calendar sync
        tasks_with_dates = await db.tasks.find({"due_date": {"$ne": None}}).to_list(100)
        
        # In a real implementation, this would sync with Google Calendar
        # For now, return simulation results
        return {
            "message": "Calendar sync simulation completed",
            "tasks_processed": len(tasks_with_dates),
            "simulated_actions": [
                f"Would create calendar event for task: {task['title']}" 
                for task in tasks_with_dates[:3]  # Show first 3 as examples
            ],
            "note": "This is a demo. Real implementation requires valid OAuth2 tokens and Google Calendar API integration."
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sync failed: {str(e)}")

@api_router.delete("/calendar/disconnect")
async def disconnect_calendar():
    """Disconnect Google Calendar integration"""
    try:
        await db.calendar_config.delete_many({})
        return {"message": "Calendar integration disconnected successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Disconnect failed: {str(e)}")

# Piggy Bank API endpoints
@api_router.get("/piggybank/status")
async def get_piggy_bank_status():
    """Get current piggy bank status"""
    bank = await get_or_create_piggy_bank()
    progress_percentage = (bank.current_milestone_points / bank.points_per_milestone) * 100
    
    return {
        "total_points": bank.total_points,
        "current_milestone_points": bank.current_milestone_points,
        "points_per_milestone": bank.points_per_milestone,
        "progress_percentage": progress_percentage,
        "total_rewards_earned": bank.total_rewards_earned,
        "points_to_next_reward": bank.points_per_milestone - bank.current_milestone_points,
        "last_updated": bank.last_updated
    }

@api_router.get("/piggybank/history")
async def get_reward_history():
    """Get reward history"""
    history = await db.reward_history.find().sort("earned_at", -1).to_list(50)
    return [RewardHistory(**item) for item in history]

# Rewards management endpoints
@api_router.get("/rewards", response_model=List[Reward])
async def get_rewards():
    """Get all available rewards"""
    rewards = await db.rewards.find().sort("created_at", -1).to_list(100)
    return [Reward(**reward) for reward in rewards]

@api_router.post("/rewards", response_model=Reward)
async def create_reward(reward_data: RewardCreate):
    """Create a new reward"""
    reward = Reward(**reward_data.dict())
    
    result = await db.rewards.insert_one(reward.dict())
    if not result.inserted_id:
        raise HTTPException(status_code=500, detail="Failed to create reward")
    
    return reward

@api_router.delete("/rewards/{reward_id}")
async def delete_reward(reward_id: str):
    """Delete a reward"""
    result = await db.rewards.delete_one({"id": reward_id})
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Reward not found")
    
    return {"message": "Reward deleted successfully"}

@api_router.get("/piggybank/simulate-completion")
async def simulate_task_completion(difficulty: str = "middle"):
    """Simulate task completion for testing (temporary endpoint)"""
    try:
        difficulty_enum = DifficultyLevel(difficulty)
        result = await award_points_for_task(difficulty_enum)
        return result
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid difficulty level")

# Enhanced stats endpoint to include points
@api_router.get("/tasks/deadlines/overdue", response_model=List[Task])
async def get_overdue_tasks():
    """Get all overdue tasks"""
    tasks = await db.tasks.find({
        "due_date": {"$ne": None},
        "status": {"$in": ["pending", "in_progress"]}
    }).to_list(100)
    
    overdue_tasks = []
    for task in tasks:
        task_obj = Task(**task)
        if calculate_deadline_status(task_obj.due_date) == DeadlineStatus.OVERDUE:
            overdue_tasks.append(task_obj)
    
    return overdue_tasks

@api_router.get("/tasks/deadlines/due-today", response_model=List[Task])
async def get_due_today_tasks():
    """Get tasks due today"""
    tasks = await db.tasks.find({
        "due_date": {"$ne": None},
        "status": {"$in": ["pending", "in_progress"]}
    }).to_list(100)
    
    due_today_tasks = []
    for task in tasks:
        task_obj = Task(**task)
        if calculate_deadline_status(task_obj.due_date) == DeadlineStatus.DUE_TODAY:
            due_today_tasks.append(task_obj)
    
    return due_today_tasks

@api_router.get("/tasks/deadlines/due-soon", response_model=List[Task])
async def get_due_soon_tasks():
    """Get tasks due within 48 hours"""
    tasks = await db.tasks.find({
        "due_date": {"$ne": None},
        "status": {"$in": ["pending", "in_progress"]}
    }).to_list(100)
    
    due_soon_tasks = []
    for task in tasks:
        task_obj = Task(**task)
        deadline_status = calculate_deadline_status(task_obj.due_date)
        if deadline_status in [DeadlineStatus.DUE_TODAY, DeadlineStatus.DUE_SOON]:
            due_soon_tasks.append(task_obj)
    
    return due_soon_tasks

@api_router.get("/tasks/deadlines/summary")
async def get_deadline_summary():
    """Get summary of tasks by deadline status"""
    tasks = await db.tasks.find({
        "status": {"$in": ["pending", "in_progress"]}
    }).to_list(1000)
    
    summary = {
        "overdue": 0,
        "due_today": 0,
        "due_soon": 0,
        "safe": 0,
        "no_deadline": 0,
        "total_with_deadlines": 0
    }
    
    for task in tasks:
        task_obj = Task(**task)
        status = calculate_deadline_status(task_obj.due_date)
        
        if status == DeadlineStatus.OVERDUE:
            summary["overdue"] += 1
        elif status == DeadlineStatus.DUE_TODAY:
            summary["due_today"] += 1
        elif status == DeadlineStatus.DUE_SOON:
            summary["due_soon"] += 1
        elif status == DeadlineStatus.SAFE:
            summary["safe"] += 1
        else:
            summary["no_deadline"] += 1
        
        if task_obj.due_date:
            summary["total_with_deadlines"] += 1
    
    return summary

@api_router.get("/stats/complete")
async def get_complete_stats():
    """Get comprehensive statistics including piggy bank"""
    # Get task stats
    task_stats = await get_task_stats()
    category_stats = await get_category_stats()
    
    # Get piggy bank status
    bank_status = await get_piggy_bank_status()
    
    # Get recent rewards
    recent_rewards = await db.reward_history.find().sort("earned_at", -1).limit(5).to_list(5)
    
    return {
        "tasks": task_stats,
        "categories": category_stats,
        "piggy_bank": bank_status,
        "recent_rewards": [RewardHistory(**item) for item in recent_rewards],
        "total_rewards_available": await db.rewards.count_documents({})
    }

# Health check
@api_router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow(),
        "service": "Task & Calendar Organizer API"
    }

@api_router.get("/realtime/status")
async def get_realtime_status():
    """Get real-time connection status"""
    return {
        "websocket_connections": len(manager.active_connections),
        "realtime_enabled": True,
        "features": [
            "Cross-device task synchronization",
            "Real-time task updates",
            "Automatic recurring task generation",
            "Live points and rewards notifications"
        ]
    }

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()