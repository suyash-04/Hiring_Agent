def get_scopes():

    SCOPES = [
        'https://www.googleapis.com/auth/forms',
        "https://www.googleapis.com/auth/forms.body",
        "https://www.googleapis.com/auth/forms.responses.readonly",
        "https://www.googleapis.com/auth/drive",
        "https://www.googleapis.com/auth/drive.readonly",
        "https://www.googleapis.com/auth/spreadsheets.readonly"
    ]

    return SCOPES



def get_service_account():
    SERVICE_ACCOUNT_FILE = "service_account.json"

    return SERVICE_ACCOUNT_FILE