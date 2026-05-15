from typing import TypedDict, Annotated, List
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_community.tools.gmail.utils import (
    build_resource_service,
    get_gmail_credentials
)
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from datetime import datetime, timedelta

from src.utility.forms_utility import load_output , load_file
from src.config.email_config import ChatbotState
from src.utility.email_utility import get_interview_email_prompt, get_send_email_prompt, create_fixed_draft_tool,create_fixed_get_message_tool ,create_fixed_search_tool , create_fixed_send_email_tool , create_fixed_get_thread_tool
# ---------------- Workflow Setup ---------------- #

load_dotenv()
class GmailAgent:
    def __init__(self,title):
        self.llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)
        self.workflow = None
        self.llm_with_tools = None
        self.tools = []
        self.title = title
    def setup_gmail_agent(self):
    
        
        credentials = get_gmail_credentials(
            token_file="token.json",
            scopes=["https://mail.google.com/"],
            client_secrets_file="gmailcredentials.json",
        )
        
        api_resource = build_resource_service(credentials=credentials)
        
        self.tools = [
            create_fixed_send_email_tool(api_resource),
            create_fixed_draft_tool(api_resource),
            create_fixed_search_tool(api_resource),
            create_fixed_get_message_tool(api_resource),
            create_fixed_get_thread_tool(api_resource)
        ]
        
        self.llm_with_tools = self.llm.bind_tools(self.tools)
        
    
    
    def chat_node(self,state: ChatbotState):
        messages = state["messages"]
        print(f"\n{'='*50}")
        print(f"🤖 Chat Node: Processing {len(messages)} messages")
        try:
            response = self.llm_with_tools.invoke(messages)
            print(f"📨 Response received: {type(response).__name__}")
        except Exception as e:
            print(f"❌ Error in LLM invoke: {str(e)}")
            raise e

        if hasattr(response, "tool_calls") and response.tool_calls:
            print(f"🔧 Tool calls detected: {len(response.tool_calls)}")
            for tc in response.tool_calls:
                print(f"   - {tc.get('name', 'unknown')}")
        else:
            print("💬 No tool calls, returning text response")
            if hasattr(response, "content"):
                print(f"   Content preview: {response.content[:100]}...")
        return {"messages": [response]}
    
    def create_workflow(self):
    
        tool_node = ToolNode(self.tools)
        graph = StateGraph(ChatbotState)
        graph.add_node("chat_node", self.chat_node)
        graph.add_node("tools", tool_node)
        graph.add_edge(START, "chat_node")
        graph.add_conditional_edges("chat_node", tools_condition)
        graph.add_edge("tools", "chat_node")
        
        self.workflow = graph.compile()
        


# ---------------- Agent Runner ---------------- #

    def run_agent(self, workflow, user_message: str, verbose: bool = True):
        
        
        initial_state = {'messages': [HumanMessage(content=user_message)]}
        try:
            result = workflow.invoke(initial_state)
        except Exception as e:
            print(f"❌ Error in workflow invoke: {str(e)}")
            raise e
        
        # if verbose:
        #     print(f"\n{'='*60}")
        #     print("✅ WORKFLOW COMPLETED")
        #     print(f"{'='*60}")
        #     for i, msg in enumerate(result['messages']):
        #         print(f"\n📋 Message {i+1} ({type(msg).__name__}):")
        #         if isinstance(msg, AIMessage):
        #             if hasattr(msg, 'tool_calls') and msg.tool_calls:
        #                 print(f"   Tool Calls: {len(msg.tool_calls)}")
        #                 for tc in msg.tool_calls:
        #                     print(f"      • {tc.get('name', 'unknown')}")
        #             if hasattr(msg, 'content'):
        #                 print(f"   Content: {msg.content}")
        #         else:
        #             print(f"   Content: {msg.content}")
        
        ai_messages = [m for m in result['messages'] if isinstance(m, AIMessage)]
        return ai_messages[-1].content if ai_messages else None


# ---------------- Recruitment Email Sender ---------------- #

    def send_email(self):
        output = load_output(self.title)
        company_name = output['company_name']
        hr_name = "Suyash Adhikari"
        title = output['title']
        file_path = f"{title}/evaluations/evaluations.json"
        evaluations = load_file(file_path)
        for evaluation in evaluations['evaluations']:
            email = evaluation['email']
            name = evaluation['name']
            evaluation_results = evaluation["overall_evaluation"]
            prompt = get_send_email_prompt(email , company_name, evaluation_results ,name , hr_name)
            self.run_agent(self.workflow , prompt , verbose = True )
    
    def send_interview_email(self):
        output = load_output(self.title)
        emails = load_file(f"{output['title']}/candidates/emails.json")
        details = load_file(f"{output['title']}/interview/meet_details.json")
        company_name = output['company_name']
        hr_name = "Suyash Adhikari"
        start_time = datetime.fromisoformat(details['start_time'])
        start_time_str = details['start_time']
        duration =details['time_interval']
        for email in emails:
            prompt = get_interview_email_prompt(
                email,
                company_name,
                output['title'],
                start_time_str,
                details['timeZone'],
                str(duration),
                details['meet_link'],
                hr_name
            )
            start_time = start_time + timedelta(minutes=duration)
            start_time_str = start_time.isoformat()
            self.run_agent(self.workflow, prompt , verbose= True)


    def run(self,interview :bool):
        self.setup_gmail_agent()
        self.create_workflow()
        if interview:
            self.send_interview_email()
        else:     
            self.send_email()

if __name__ == "__main__":
    gmail_agent = GmailAgent("AI Engineer Intern")
    gmail_agent.run(interview=False)
    