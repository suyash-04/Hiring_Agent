from typing import List
import os
from pydantic import BaseModel, Field


from langchain_community.tools.gmail.create_draft import GmailCreateDraft
from langchain_community.tools.gmail.get_thread import GmailGetThread
from langchain_community.tools.gmail.search import GmailSearch
from langchain_community.tools.gmail.get_message import GmailGetMessage
from langchain_community.tools.gmail.send_message import GmailSendMessage
from langchain_core.tools import StructuredTool


# ---------------- Gmail Tool Wrappers ---------------- #

def create_fixed_send_email_tool(api_resource):
    """Send email tool with HTML support for proper formatting."""

    
    class SendEmailInput(BaseModel):
        message: str = Field(description="The message to send")
        to: List[str] = Field(description="List of recipient email addresses")
        subject: str = Field(description="The subject of the email")
        cc: List[str] = Field(default_factory=list, description="List of CC recipients")
        bcc: List[str] = Field(default_factory=list, description="List of BCC recipients")
    
    gmail_tool = GmailSendMessage(api_resource=api_resource)
    
    def send_email_wrapper(message: str, to: List[str], subject: str, 
                           cc: List[str] = None, bcc: List[str] = None) -> str:
        """Send an email via Gmail with professional HTML formatting."""
        # Convert plain text newlines to professional HTML spacing
        formatted_message = message.replace("\n\n", "</p><p style='margin-bottom: 1.5em;'>").replace("\n", "<br>")
        
        html_message = f"""
        <div style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
                    line-height: 1.6; color: #2c3e50; max-width: 600px; 
                    margin: 20px auto; padding: 30px; border: 1px solid #e1e8ed; 
                    border-radius: 8px; background-color: #ffffff;
                    box-shadow: 0 4px 6px rgba(0,0,0,0.05);">
            <div style="margin-bottom: 25px; border-bottom: 2px solid #D4AF37; padding-bottom: 10px;">
                <h2 style="color: #D4AF37; margin: 0; font-family: 'Georgia', serif;">Recruitment Services</h2>
            </div>
            <p style="margin-bottom: 1.5em;">{formatted_message}</p>
            <div style="margin-top: 30px; padding-top: 20px; border-top: 1px solid #eeeeee; 
                        font-size: 0.85em; color: #7f8c8d; text-align: center;">
                <p>This is an automated message from our Recruitment Management System.</p>
                <p>&copy; 2026 Recruitment AI Services</p>
            </div>
        </div>
        """

        print(f"📧 Attempting to send email to {to} with subject: {subject}")
        
        # We must NOT pass 'is_html' to the standard GmailSendMessage tool 
        # as it's not in its schema and will cause a ValidationError.
        # Instead, we send the HTML as the message. 
        # NOTE: Many Gmail tools will treat this as plain text unless specifically patched.
        input_dict = {
            "message": html_message,
            "to": to,
            "subject": subject
        }
        if cc:
            input_dict["cc"] = cc
        if bcc:
            input_dict["bcc"] = bcc
        
        try:
            result = gmail_tool.run(input_dict)
            print(f"✅ Email sent successfully to {to}")
            return result
        except Exception as e:
            print(f"❌ Failed to send email to {to}: {str(e)}")
            raise e
    
    return StructuredTool(
        name="send_gmail_message",
        description="Send an email message via Gmail with proper formatting",
        func=send_email_wrapper,
        args_schema=SendEmailInput
    )


def create_fixed_draft_tool(api_resource):

    
    class CreateDraftInput(BaseModel):
        message: str = Field(description="The message content")
        to: List[str] = Field(description="List of recipient email addresses")
        subject: str = Field(description="The subject of the email")
        cc: List[str] = Field(default_factory=list, description="List of CC recipients")
        bcc: List[str] = Field(default_factory=list, description="List of BCC recipients")
    
    gmail_tool = GmailCreateDraft(api_resource=api_resource)
    
    def create_draft_wrapper(message: str, to: List[str], subject: str,
                             cc: List[str] = None, bcc: List[str] = None) -> str:
        html_message = "<p>" + message.replace("\n\n", "</p><p>").replace("\n", "<br>") + "</p>"
        input_dict = {
            "message": html_message,
            "to": to,
            "subject": subject
        }
        if cc:
            input_dict["cc"] = cc
        if bcc:
            input_dict["bcc"] = bcc
        
        try:
            return gmail_tool.run(input_dict)
        except Exception as e:
            print(f"❌ Failed to create draft: {str(e)}")
            raise e
    
    return StructuredTool(
        name="create_gmail_draft",
        description="Create a draft email in Gmail",
        func=create_draft_wrapper,
        args_schema=CreateDraftInput
    )


def create_fixed_search_tool(api_resource):

    
    class SearchInput(BaseModel):
        query: str = Field(description="The Gmail search query")
        max_results: int = Field(default=10, description="Maximum number of results")
    
    gmail_tool = GmailSearch(api_resource=api_resource)
    
    def search_wrapper(query: str, max_results: int = 10) -> str:
        return gmail_tool.run({"query": query, "max_results": max_results})
    
    return StructuredTool(
        name="search_gmail",
        description="Search for email messages in Gmail",
        func=search_wrapper,
        args_schema=SearchInput
    )


def create_fixed_get_message_tool(api_resource):
    
    
    class GetMessageInput(BaseModel):
        message_id: str = Field(description="The ID of the message to retrieve")
    
    gmail_tool = GmailGetMessage(api_resource=api_resource)
    
    def get_message_wrapper(message_id: str) -> str:
        return gmail_tool.run(message_id)
    
    return StructuredTool(
        name="get_gmail_message",
        description="Get a specific Gmail message by ID",
        func=get_message_wrapper,
        args_schema=GetMessageInput
    )


def create_fixed_get_thread_tool(api_resource):
    
    
    class GetThreadInput(BaseModel):
        thread_id: str = Field(description="The ID of the thread to retrieve")
    
    gmail_tool = GmailGetThread(api_resource=api_resource)
    
    def get_thread_wrapper(thread_id: str) -> str:
        return gmail_tool.run(thread_id)
    
    return StructuredTool(
        name="get_gmail_thread",
        description="Get a specific Gmail thread by ID",
        func=get_thread_wrapper,
        args_schema=GetThreadInput
    )





#--------------------------------------------------------------------------#
def get_send_email_prompt(email:str , company_name: str , evaluation: str , name : str , hr_name :str ) -> str:
    with open(os.path.join("src", "prompts", "email","email.txt"), "r") as f:
        send_email_prompt = f.read()
    send_email_prompt = send_email_prompt.format(candidate_email = email , company_name = company_name , evaluation_result = evaluation , candidate_name = name , hr_name = hr_name)

    return send_email_prompt



def get_interview_email_prompt(email:str , company_name: str , title: str , start_time : str , timezone :str ,duration :str , meet_link : str , hr_name : str) -> str:
    with open(os.path.join("src", "prompts", "email","interview.txt"), "r") as f:
        send_interview_email_prompt = f.read()
    send_interview_email_prompt = send_interview_email_prompt.format(candidate_email = email , company_name = company_name , job_title = title,  hr_name = hr_name , interview_start_time = start_time , timezone = timezone , meeting_duration = duration ,meet_link = meet_link)

    return send_interview_email_prompt



