import requests
import os
from dotenv import load_dotenv

load_dotenv()

def get_page_access_token(page_id, user_access_token):
    """
    Retrieves the Page Access Token using the user access token and page ID.
    """
    version = 'v20.0'
    api_url_token = f'https://graph.facebook.com/{version}/{page_id}?fields=access_token&access_token={user_access_token}'
    
    try:
        response = requests.get(api_url_token)
        response.raise_for_status()
        data = response.json()
        return data.get('access_token')
    except Exception as e:
        print(f"Error retrieving page access token: {e}")
        return None

def post_to_facebook(message):
    """
    Publishes a post to the Facebook Page.
    """
    user_access_token = os.getenv('PAGE_TOKEN')
    page_id = os.getenv('PAGE_ID')

    if not user_access_token or not page_id:
        print("Facebook credentials (PAGE_TOKEN or PAGE_ID) not found in environment variables.")
        return False

    page_access_token = get_page_access_token(page_id, user_access_token)
    
    if not page_access_token:
        print("Failed to obtain Page Access Token.")
        return False

    url = f'https://graph.facebook.com/v20.0/{page_id}/feed'
    payload = {
        'message': message,
        'access_token': page_access_token
    }
    
    try:
        response = requests.post(url, data=payload)
        if response.status_code == 200:
            print("Post successfully published to Facebook!")
            return True
        else:
            print(f"Failed to post to Facebook: {response.status_code}")
            print(response.json())
            return False
    except Exception as e:
        print(f"Error posting to Facebook: {e}")
        return False

if __name__ == "__main__":
    # Test with a simple message
    post_to_facebook("Test post from Hiring Agent workflow.")
