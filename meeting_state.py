from typing import List, Optional
from pydantic import BaseModel, Field


class ActionItem(BaseModel):
    task: str = Field(description="Task to be completed")
    owner: Optional[str] = Field(description="Responsible person")
    deadline: Optional[str] = Field(description="Deadline if mentioned")


class Decision(BaseModel):
    decision: str = Field(description="Important decision")


class MeetingState(BaseModel):
    summary: str = Field(default="",description="This is place for summary,Please give good summary,always return something in this") 
    action_items: List[ActionItem] = []
    decisions: List[Decision] = []
    next_steps: List[str] = []
    open_questions: List[str] = []
    transcript: str = ""
