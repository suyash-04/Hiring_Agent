from typing import TypedDict , List , Annotated , Optional , Literal

class EvaluationSchema(TypedDict):
    name: Annotated[str, "Full name of the candidate"]
    email: Annotated[str, "Email address of the candidate"]
    overall_evaluation: Annotated[str, "Overall evaluation of the candidate providing the Evaluation Summary, Key match analysis , Final decision of Shortlisted or not , and Reason for the decision"]
