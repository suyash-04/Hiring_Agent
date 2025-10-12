from typing import TypedDict , Literal , Annotated
from pydantic import BaseModel , Field
from langgraph.graph.message import add_messages

class JDStatus(BaseModel):
    status : Literal['Accepted', 'Revision'] = Field(description="The status of the job description after evaluation")


class JDState(TypedDict):
    title : str
    requirements: dict
    company_name : str
    job_description: str
    evaluation: Literal['Accepted', 'Revision']
    feedback_history: Annotated[list[str], add_messages]
    jd_history: Annotated[list[str], add_messages]
