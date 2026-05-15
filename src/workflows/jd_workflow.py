from langgraph.graph import StateGraph , START , END
from src.config.jd_config import JDState , JDStatus
from src.utility.jd_utility import get_llms , get_jd_generate_prompt , get_jd_evaluation_prompt , get_jd_feedback_prompt, parse_requirements_to_dict
import os
import json
from src.utility.forms_utility import store_data

llm , evaluator_llm = get_llms(JDStatus)

class JDWorkflow:
    def __init__(self):
        self.graph = StateGraph(JDState)
        self.llm = llm
        self.evaluator_llm = evaluator_llm
        self.build_graph()
    
    def create_jd(self,state : JDState) -> JDState:
        prompt = get_jd_generate_prompt(state['title'], state['requirements'], state['company_name'],state['jd_history'][-1] if state['jd_history'] else None, state['feedback_history'][-1] if state['feedback_history'] else None)
        jd = self.llm.invoke(prompt)
        state['job_description'] = jd
        state['jd_history'].append(jd)
        print(f"JD created\n")
        return state

    def evaluate_jd(self ,state : JDState) -> JDState:
        prompt = get_jd_evaluation_prompt(state['requirements'], state['job_description'])
        evaluation = self.evaluator_llm.invoke(prompt)
        evaluation_value = evaluation.status if hasattr(evaluation, "status") else evaluation
        print(f"Evaluation Result: {evaluation_value}")
        state['evaluation'] = evaluation_value
        return state
   

    def provide_feedback(self , state : JDState) -> JDState:
        prompt = get_jd_feedback_prompt(state['requirements'], state['job_description'])
        feedback = self.llm.invoke(prompt)
        state['feedback_history'].append(feedback)
        return state
    
    def condition_transition(self,state: JDState):
        print(f"Condition Transition Check: Evaluation = {state['evaluation']}")
        if state["evaluation"] == "Accepted":
            return END
        elif state["evaluation"] == "Revision":
            return "feedback_jd"
    
    def build_graph(self):
        self.graph.add_node("create_jd", self.create_jd)
        self.graph.add_node("evaluate_jd", self.evaluate_jd)
        self.graph.add_node("feedback_jd", self.provide_feedback)
        
        #add edges
        self.graph.add_edge(START, "create_jd")
        self.graph.add_edge("create_jd", "evaluate_jd")
        self.graph.add_conditional_edges("evaluate_jd", self.condition_transition)
        self.graph.add_edge("feedback_jd", "create_jd")

        self.workflow = self.graph.compile()
        return self.workflow
    
    def run(self, title: str, requirements: any, company_name : str) -> JDState:
        # If requirements is a string (paragraph), parse it to a dict using LLM
        structured_requirements = parse_requirements_to_dict(requirements)
        
        initial_state : JDState = {
            "title" : title,
            "requirements": structured_requirements,
            "company_name": company_name,
            "job_description" : "",
            "evaluation": "",
            "feedback_history": [],
            "jd_history": []
        }
        
        final_state = self.workflow.invoke(initial_state)
        output = {
        "title": title,
        "requirements": structured_requirements,
        "jd": final_state['job_description'].content,
        "company_name" :company_name
        }
        self.store_finalstate(output)

        return output
    
    def store_finalstate(self,output):
        os.makedirs(f"{output['title']}/outputs/", exist_ok=True)
        with open(f"{output['title']}/outputs/final_jd.json", "w") as f:
          json.dump(output, f, indent=4)


# if __name__ == "__main__":
#     workflow = JDWorkflow()
#     title = "AI engineer Trainee"
#     requirements = {
#         "Experience": "Fresher or 1 year experience",
#         "Skills": ["Python", "Machine Learning", "Deep Learning", "NLP", "Computer Vision"],
#         "Education": "B.Tech in Computer Science or related field",
#         "Location": "Remote",
#         "Job Type": "Full-time",
#         "Salary": "Competitive, based on experience and skills"
#     }
#     company_name = "ABC infotech"
#     output = workflow.run(title, requirements, company_name)
#     # print("Final Job Description:\n", final_state['job_description'].content)
#     # print("Evaluation Status:", final_state['evaluation'])
#     # print("Feedback History:", final_state['feedback_history'])
#     # print("JD History:", final_state['jd_history'])

   